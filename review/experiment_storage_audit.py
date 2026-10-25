#!/usr/bin/env python3
"""Read-only Git/LFS audit with bounded fresh downloads and explicit proof levels."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import subprocess
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


def git(*args):
    return subprocess.check_output(["git", *args])


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def pointer(raw):
    if not raw.startswith(b"version https://git-lfs.github.com/spec/v1\n"):
        return None
    fields = dict(line.split(" ", 1) for line in raw.decode().splitlines()[1:])
    oid = fields["oid"].removeprefix("sha256:")
    if len(oid) != 64 or any(c not in "0123456789abcdef" for c in oid):
        raise ValueError("invalid SHA-256 in LFS pointer")
    return {"oid": oid, "size": int(fields["size"])}


def inventory(refs):
    objects, commits = {}, {}
    for ref in refs:
        commit = git("rev-parse", ref).decode().strip()
        commits[ref] = commit
        tree = git("ls-tree", "-r", "-l", "-z", commit)
        for entry in tree.split(b"\0"):
            if not entry:
                continue
            meta, name = entry.split(b"\t", 1)
            fields = meta.split()
            if fields[1] != b"blob" or int(fields[3]) > 256:
                continue
            row = pointer(git("cat-file", "blob", fields[2].decode()))
            if row is None:
                continue
            target = objects.setdefault(row["oid"], {**row, "references": []})
            if row["size"] != target["size"]:
                raise ValueError("same LFS identity with inconsistent size")
            target["references"].append({"ref": ref, "commit": commit, "path": name.decode()})
    return commits, sorted(objects.values(), key=lambda r: (r["size"], r["oid"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--ref", action="append", required=True)
    parser.add_argument("--path-prefix", action="append", help="Limit this pass to newly added payload paths")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--max-object-bytes", type=int, default=5*1024*1024)
    parser.add_argument("--max-total-bytes", type=int, default=20*1024*1024)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("output must be a new directory")
    args.out.mkdir(parents=True)
    commits, objects = inventory(args.ref)
    if args.path_prefix:
        objects = [r for r in objects if any(ref["path"].startswith(prefix)
            for ref in r["references"] for prefix in args.path_prefix)]
    common = Path(git("rev-parse", "--git-common-dir").decode().strip()).resolve()
    for row in objects:
        oid = row["oid"]
        local = common / "lfs" / "objects" / oid[:2] / oid[2:4] / oid
        row["local_object_present"] = local.is_file()
        row["local_sha256_matches"] = sha256(local) == oid if local.is_file() else None
        row["local_size_matches"] = local.stat().st_size == row["size"] if local.is_file() else None
    token = subprocess.check_output(["gh", "auth", "token", "--hostname", "github.com"], text=True).strip()
    auth = base64.b64encode(("x-access-token:"+token).encode()).decode()
    request = urllib.request.Request(f"https://github.com/{args.repo}.git/info/lfs/objects/batch",
        data=json.dumps({"operation": "download", "transfers": ["basic"],
                         "objects": [{"oid": r["oid"], "size": r["size"]} for r in objects]}).encode(),
        headers={"Accept": "application/vnd.git-lfs+json", "Content-Type": "application/vnd.git-lfs+json",
                 "Authorization": "Basic "+auth})
    with urllib.request.urlopen(request, timeout=60) as response:
        batch = json.load(response)
    actions = {r["oid"]: r for r in batch["objects"]}
    downloaded = 0
    for row in objects:
        remote = actions.get(row["oid"], {})
        if "error" in remote or "download" not in remote.get("actions", {}):
            row["remote"] = {"level": "not_available", "error_code": remote.get("error", {}).get("code")}
            continue
        action = remote["actions"]["download"]
        headers = dict(action.get("header", {}))
        full = row["size"] <= args.max_object_bytes and downloaded + row["size"] <= args.max_total_bytes
        if not full:
            headers["Range"] = f"bytes=0-{min(1023, row['size']-1)}"
        try:
            with urllib.request.urlopen(urllib.request.Request(action["href"], headers=headers), timeout=60) as response:
                code = response.status
                content_length = response.headers.get("Content-Length")
                content_range = response.headers.get("Content-Range")
                raw = response.read(row["size"]+1 if full else min(1024, row["size"]))
            downloaded += len(raw)
            proof = {"level": "fresh_full_download_sha256" if full else "range_probe_only",
                     "http_status": code, "bytes_read": len(raw), "content_length": content_length,
                     "content_range": content_range}
            if full:
                proof.update({"sha256": hashlib.sha256(raw).hexdigest(),
                              "sha256_matches": hashlib.sha256(raw).hexdigest() == row["oid"],
                              "size_matches": len(raw) == row["size"]})
                (args.out / row["oid"]).write_bytes(raw)
            row["remote"] = proof
        except (urllib.error.URLError, TimeoutError) as exc:
            # Never persist signed download URLs, credentials or response headers.
            row["remote"] = {"level": "download_failed", "error_type": type(exc).__name__,
                             "http_error_code": getattr(exc, "code", None)}
        print(row["oid"][:12], row["size"], row["remote"]["level"], flush=True)
    receipt = {"schema": "racevision.experiment_storage_audit/1",
        "checked_at_utc": datetime.now(timezone.utc).isoformat(), "repository": args.repo,
        "refs": commits, "audit_code_sha256": sha256(Path(__file__)),
        "path_prefix_scope": args.path_prefix,
        "limits": {"max_single_full_download_bytes": args.max_object_bytes,
                   "max_total_full_download_bytes": args.max_total_bytes,
                   "large_object_probe_bytes": 1024},
        "read_bytes_from_remote": downloaded, "objects": objects,
        "proof_semantics": "Full fresh downloads verify SHA-256. Range probes verify only current HTTP access, not entire payload integrity. Local cache hashes do not prove external backup. Historical receipts remain separate evidence."}
    (args.out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
