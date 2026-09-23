#!/usr/bin/env python3
"""Unveraenderliche Archive fuer Experimentdaten, die nicht ins normale Git gehoeren.

    python3 review/archive_artifacts.py create --name holdout-v1-run \\
        --description "..." review/holdout_runs/holdout_v1 review/holdout_runs_holdout_v1.log
    python3 review/archive_artifacts.py check artifacts/holdout-v1-run.manifest.json

``create`` packt die angegebenen Dateien/Verzeichnisse mit repo-relativen
Pfaden in ``artifacts/<name>.tar.zst`` (ueber ``.gitattributes`` in Git LFS)
und schreibt daneben ``artifacts/<name>.manifest.json`` mit SHA-256 und
Groesse des Archivs **und jeder einzelnen Datei**. Das Tar ist deterministisch
(sortiert, feste Zeitstempel/Eigentuemer); massgeblich fuer spaetere Nachweise
sind aber die Hashes der Einzeldateien, nicht die Bytes des Archivs.

``check`` prueft entweder das Archiv selbst (Hash) oder, mit ``--tree``, ob
die entpackten Dateien im Arbeitsbaum bytegleich zum Manifest sind.

Wiederherstellen (im Repository-Wurzelverzeichnis)::

    git lfs pull --include artifacts/<name>.tar.zst
    zstd -dc artifacts/<name>.tar.zst | tar -x
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS = REPO_ROOT / "artifacts"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def collect(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for raw in paths:
        path = (REPO_ROOT / raw).resolve()
        path.relative_to(REPO_ROOT)  # nichts ausserhalb des Repositorys
        if path.is_dir():
            files += [p for p in path.rglob("*") if p.is_file()]
        elif path.is_file():
            files.append(path)
        else:
            raise SystemExit(f"nicht gefunden: {raw}")
    return sorted(set(files), key=lambda p: p.relative_to(REPO_ROOT).as_posix())


def cmd_create(args: argparse.Namespace) -> int:
    archive = ARTIFACTS / f"{args.name}.tar.zst"
    manifest_path = ARTIFACTS / f"{args.name}.manifest.json"
    if archive.exists() or manifest_path.exists():
        raise SystemExit(f"{archive.name} existiert bereits -- Archive werden nie ueberschrieben.")
    files = collect(args.paths)
    entries = []
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.GNU_FORMAT) as tar:
        for path in files:
            rel = path.relative_to(REPO_ROOT).as_posix()
            data = path.read_bytes()
            info = tarfile.TarInfo(rel)
            info.size = len(data)
            info.mtime = 0
            info.mode = 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            tar.addfile(info, io.BytesIO(data))
            entries.append({"path": rel, "size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    ARTIFACTS.mkdir(exist_ok=True)
    subprocess.run(["zstd", "-q", "-19", "--long=27", "-T0", "-o", str(archive)],
                   input=buffer.getvalue(), check=True)
    manifest = {
        "archive_name": archive.name,
        "archive_sha256": sha256_file(archive),
        "archive_size_bytes": archive.stat().st_size,
        "uncompressed_size_bytes": sum(e["size_bytes"] for e in entries),
        "num_files": len(entries),
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "description": args.description,
        "restore": f"git lfs pull --include artifacts/{archive.name} && zstd -dc artifacts/{archive.name} | tar -x",
        "files": entries,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{archive.relative_to(REPO_ROOT)}: {len(entries)} Dateien, "
          f"{manifest['uncompressed_size_bytes'] / 1e6:.1f} MB -> {manifest['archive_size_bytes'] / 1e6:.1f} MB, "
          f"sha256 {manifest['archive_sha256']}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    problems = []
    archive = ARTIFACTS / manifest["archive_name"]
    if not archive.is_file():
        problems.append(f"Archiv fehlt: {archive.relative_to(REPO_ROOT)}")
    elif sha256_file(archive) != manifest["archive_sha256"]:
        problems.append("Archiv-Hash weicht ab (oder nur LFS-Zeiger vorhanden: git lfs pull)")
    if args.tree:
        for entry in manifest["files"]:
            path = REPO_ROOT / entry["path"]
            if not path.is_file():
                problems.append(f"fehlt: {entry['path']}")
            elif sha256_file(path) != entry["sha256"]:
                problems.append(f"weicht ab: {entry['path']}")
    for problem in problems:
        print("  " + problem)
    print(f"{manifest['archive_name']}: " + ("OK" if not problems else f"{len(problems)} Abweichung(en)")
          + (f", {manifest['num_files']} Dateien im Arbeitsbaum geprueft" if args.tree else ""))
    return 0 if not problems else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create", help="Archiv und Manifest anlegen (nie ueberschreiben)")
    create.add_argument("--name", required=True)
    create.add_argument("--description", required=True)
    create.add_argument("paths", nargs="+", help="repo-relative Dateien oder Verzeichnisse")
    create.set_defaults(func=cmd_create)
    check = sub.add_parser("check", help="Archiv und optional entpackte Dateien pruefen")
    check.add_argument("manifest")
    check.add_argument("--tree", action="store_true", help="auch die Dateien im Arbeitsbaum pruefen")
    check.set_defaults(func=cmd_check)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
