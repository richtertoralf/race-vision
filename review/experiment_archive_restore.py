#!/usr/bin/env python3
"""Restore freshly downloaded audit archives and verify their declared members."""

import argparse
import json
import subprocess
import tarfile
from pathlib import Path

from experiment_storage_audit import sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("restore directory must be new")
    args.out.mkdir(parents=True)
    receipt = json.loads((args.download_dir / "receipt.json").read_text())
    results = []
    for item in receipt["objects"]:
        if item["remote"]["level"] != "fresh_full_download_sha256":
            continue
        refs = [r for r in item["references"] if r["path"].endswith((".tar.zst", ".tar.gz"))]
        if not refs:
            continue
        ref = refs[0]
        manifest_name = ref["path"].removesuffix(".tar.zst").removesuffix(".tar.gz") + ".manifest.json"
        raw_manifest = subprocess.check_output(["git", "show", ref["commit"]+":"+manifest_name])
        manifest = json.loads(raw_manifest)
        archive = args.download_dir / item["oid"]
        if sha256(archive) != item["oid"]:
            raise ValueError("download changed after verification")
        target = args.out / Path(ref["path"]).name.removesuffix(".tar.zst").removesuffix(".tar.gz")
        target.mkdir()
        if ref["path"].endswith(".tar.zst"):
            proc = subprocess.Popen(["zstd", "-dc", str(archive)], stdout=subprocess.PIPE)
            with tarfile.open(fileobj=proc.stdout, mode="r|") as tar:
                tar.extractall(target, filter="data")
            proc.stdout.close()
            if proc.wait() != 0:
                raise ValueError("archive decompression failed")
        else:
            with tarfile.open(archive) as tar:
                tar.extractall(target, filter="data")
        declarations = manifest.get("files", manifest.get("images", []))
        errors, count = [], 0
        for row in declarations:
            path = target / row["path"]
            if not path.is_file():
                # The historical Field-V7 bundle wraps its relative file list.
                children = [p for p in target.iterdir() if p.is_dir()]
                if len(children) == 1:
                    path = children[0] / row["path"]
            if not path.is_file() or sha256(path) != row["sha256"]:
                errors.append(row["path"])
            else:
                count += 1
        results.append({"archive": ref["path"], "commit": ref["commit"],
                        "archive_sha256_matches": True, "declared_files": len(declarations),
                        "verified_files": count, "errors": errors,
                        "scope": "Declared images only" if "images" in manifest else "All declared archive files"})
        print(Path(ref["path"]).name, count, "/", len(declarations), "errors", len(errors), flush=True)
    (args.out / "restore-checks.json").write_text(json.dumps({"code_sha256": sha256(Path(__file__)),
        "input_receipt_sha256": sha256(args.download_dir / "receipt.json"), "archives": results}, indent=2) + "\n")
    if any(r["errors"] for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
