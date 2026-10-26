#!/usr/bin/env python3
"""Hash documented local experiment sources; no downloads or file mutations."""

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from experiment_storage_audit import sha256


def git_json(ref, path):
    return json.loads(subprocess.check_output(["git", "show", ref+":"+path]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home-root", type=Path, required=True)
    parser.add_argument("--legacy-repo-root", type=Path, required=True)
    parser.add_argument("--biathlon-ref", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("output must be new")
    groups = []
    for name, source, base in (
        ("holdout", "artifacts/holdout-v1-sources.json", args.legacy_repo_root),
        ("e0-e1", "artifacts/experiments-e0-e1-sources.json", args.home_root),
        ("ski", "artifacts/ski-start-20261006-sources.json", args.home_root),
    ):
        data = git_json("origin/main", source)
        rows = data.get("videos", data.get("segments", []))
        groups.append((name, source, base, rows))
    source = "artifacts/biathlon-p2-final-20261007.sources.json"
    data = git_json(args.biathlon_ref, source)
    groups.append(("biathlon", source, Path(data["source_root"]), data["files"]))
    source = args.home_root / "race-vision-live-v2/final_20261006/external_sources.manifest.json"
    groups.append(("live-v2", str(source), args.home_root, json.loads(source.read_text())["files"]))
    source = args.home_root / "linda-auswertung/vertiefung/video-integritaet.json"
    data = json.loads(source.read_text())
    groups.append(("linda", str(source), Path("/var/lib/mediamtx/recordings/course-live"),
                   [{"path": r["name"], "size_bytes": r["bytes"], "sha256": r["sha256"]} for r in data]))
    native = git_json(args.biathlon_ref, "artifacts/historical-native-cases-20261007.selection.json")
    verified_native_hashes = {r["sha256"] for r in native["cases"]}
    results, cached = [], {}
    for name, source, base, rows in groups:
        checked = []
        for row in rows:
            path = Path(row["path"])
            path = path if path.is_absolute() else base / path
            expected_size = row.get("size_bytes", row.get("size"))
            item = {"path": str(path), "expected_size_bytes": expected_size, "expected_sha256": row["sha256"],
                    "exists": path.is_file(),
                    "in_historical_verified_native_bundle": row["sha256"] in verified_native_hashes}
            if path.is_file():
                before = path.stat()
                key = (str(path.resolve()), before.st_size, before.st_mtime_ns)
                actual = cached.setdefault(key, None)
                if actual is None:
                    actual = sha256(path); cached[key] = actual
                after = path.stat()
                item.update({"size_bytes": before.st_size, "size_matches": before.st_size == expected_size,
                             "actual_sha256": actual, "sha256_matches": actual == row["sha256"],
                             "stable_during_hash": (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns)})
            checked.append(item)
        results.append({"group": name, "source_manifest": str(source), "files": checked,
            "summary": {"count": len(checked), "expected_bytes": sum(r["expected_size_bytes"] for r in checked),
                        "missing": sum(not r["exists"] for r in checked),
                        "hash_mismatch": sum(r.get("sha256_matches") is False for r in checked)}})
        print(name, results[-1]["summary"], flush=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"schema": "racevision.local_source_inventory/1",
        "checked_at_utc": datetime.now(timezone.utc).isoformat(), "code_sha256": sha256(Path(__file__)),
        "groups": results,
        "scope": "Documented paths checked. Missing here does not prove global loss. Matching local hashes are not independent backups; only six native source identities have the separately recorded historical external bundle proof."}, indent=2) + "\n")


if __name__ == "__main__":
    main()
