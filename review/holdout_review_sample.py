#!/usr/bin/env python3
"""Zieht die geschichtete Track-Stichprobe fuer den Holdout-Review.

    .venv/bin/python review/holdout_review_sample.py \\
        --run review/holdout_runs/holdout_v1 \\
        --out review/holdout_reviews/holdout_v1_review

Liest aus dem Lauf **nur**: ``config.json``, ``crops/<szene>/tracks.jsonl``
(alle Tracks inklusive ``unknown`` und ``provisional``), ``raw/<szene>.jsonl``
und ``raw/<szene>.tracks.jsonl``. Am Lauf wird nichts geschrieben; keine
Detektion, kein Tracking, keine BIB-Inferenz.

Geometrische Eignung
--------------------

Fuer jeden Track wird die unveraenderte M3-Bildregel (``frame_verdict`` mit der
Konfiguration aus ``meta.config`` des Laufs) noch einmal angewandt -- aber
**ohne** Rollen- und Lifecycle-Filter (``roles=()``, ``confirmed_only=False``).
Ein Track ist geometrisch geeignet, wenn mindestens ein Bild die Regel
erfuellt. Fuer bestaetigte ``athlete``-Tracks ergibt das exakt ``bib_eligible``
des Laufs; das wird beim Ziehen geprueft.

Schreibt nach ``--out``:

* ``frames/<szene>/track-NNNN/tSSSSS.SSS.jpg`` -- unskalierte Ausschnitte mit
  Umgebung: bis zu ``--frames`` geeignete Bilder je Track (zeitlich verteilt,
  das groesste immer dabei) plus je ein Bild pro Groessenleiter-Band,
* ``manifest.json`` -- Schichtgroessen, Stichprobe, Herkunft (Pruefsummen).

Ein vorhandenes Manifest wird nur mit ``--force`` ersetzt; liegen bereits
Urteile vor, nie.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import shutil
import subprocess
import sys
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO_ROOT))

import holdout_review as hr  # noqa: E402
from racevision.bib import frame_verdict, geometry  # noqa: E402
from racevision.bib_offline import OfflineBibConfig  # noqa: E402
from racevision.bib_pixels import TIME_TOLERANCE  # noqa: E402
from racevision.video import FrameReader, probe_video  # noqa: E402

# Umgebung um die Personenbox, als Anteil der Boxhoehe. Seitlich mehr als
# M3 (8 %), damit Nachbarn, Einblendungen und Blickrichtung beurteilbar sind.
CONTEXT_X = 0.30
CONTEXT_Y = 0.08


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path.resolve())


def code_state() -> dict:
    """Commit und ob Arbeitsbaum-Aenderungen an den beteiligten Dateien vorliegen."""
    files = ["review/holdout_review.py", "review/holdout_review_sample.py", "racevision/bib.py",
             "racevision/bib_offline.py", "racevision/bib_pixels.py", "racevision/video.py"]
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True,
                                text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", *files], cwd=REPO_ROOT,
                               capture_output=True, text=True, check=True).stdout.split("\n")
    except (OSError, subprocess.CalledProcessError):
        return {"commit": None, "uncommitted": None}
    return {"commit": commit, "uncommitted": sorted(line[3:] for line in dirty if line.strip())}


def tool_versions() -> dict:
    """Versionen, von denen Dekodierung und JPEG-Kodierung der Ausschnitte abhaengen."""
    import PIL

    try:
        ffmpeg = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True,
                                check=True).stdout.splitlines()[0]
    except (OSError, subprocess.CalledProcessError, IndexError):
        ffmpeg = None
    return {"python": sys.version.split()[0], "numpy": np.__version__, "pillow": PIL.__version__,
            "ffmpeg": ffmpeg}


def load_scene(run: Path, scene: str) -> tuple[dict, list[dict]]:
    lines = (run / "crops" / scene / "tracks.jsonl").read_text(encoding="utf-8").splitlines()
    meta = json.loads(lines[0])["meta"]
    return meta, [json.loads(line) for line in lines[1:] if line.strip()]


def load_observations(path: Path) -> dict[int, list[dict]]:
    by_track: dict[int, list[dict]] = defaultdict(list)
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            ctx = record.get("frame_context") or {}
            by_track[int(record["track_id"])].append({
                "timestamp": float(ctx.get("timestamp", record["timestamp"])),
                "bbox": record["bbox"],
                "confidence": float(record.get("confidence", 0.0)),
            })
    return by_track


def run_config(meta: dict) -> OfflineBibConfig:
    """Die Bildregel des Laufs, ohne Rollen- und Lifecycle-Filter."""
    cfg = meta["config"]
    return OfflineBibConfig(
        min_height_ratio=cfg["min_height_ratio"], min_height_px=cfg["min_height_px"],
        min_confidence=cfg["min_confidence"], reject_side_edge=cfg["reject_side_edge"],
        margin=cfg["margin"], roles=(), confirmed_only=False,
    )


def usable(obs: dict, width: int, height: int, config: OfflineBibConfig) -> bool:
    return frame_verdict(geometry(obs["bbox"], width, height, config), obs["confidence"], config)[0]


def crop_region(bbox, width: int, height: int) -> tuple[int, int, int, int]:
    x1, y1, x2, y2 = bbox
    h = y2 - y1
    return (max(0, int(x1 - CONTEXT_X * h)), max(0, int(y1 - CONTEXT_Y * h)),
            min(width, int(round(x2 + CONTEXT_X * h))), min(height, int(round(y2 + CONTEXT_Y * h))))


def extract_frames(video: str, wanted: dict[float, list[dict]], out_dir: Path) -> int:
    """Dekodiert das Fenster einmal und schneidet alle angefragten Zeitpunkte aus."""
    if not wanted:
        return 0
    times = np.array(sorted(wanted), dtype=np.float64)
    info = probe_video(video)
    start = max(0.0, float(times[0]) - 1.0)
    duration = float(times[-1]) - start + 1.0
    matched = 0
    seen: set[float] = set()
    frames = iter(FrameReader(info, start=start, duration=duration, cadence=0.0))
    try:
        for frame in frames:
            index = int(np.searchsorted(times, frame.timestamp))
            for probe in (index - 1, index):
                if not 0 <= probe < times.size:
                    continue
                key = float(times[probe])
                if abs(key - frame.timestamp) > TIME_TOLERANCE or key in seen:
                    continue
                seen.add(key)
                height, width = frame.image.shape[:2]
                for entry in wanted[key]:
                    x1, y1, x2, y2 = crop_region(entry["bbox"], width, height)
                    target = out_dir / entry["file"]
                    target.parent.mkdir(parents=True, exist_ok=True)
                    # Unskaliert und ohne Farbunterabtastung, wie die M3-Crops.
                    Image.fromarray(frame.image[y1:y2, x1:x2]).save(target, quality=95, subsampling=0)
                    entry["crop_bbox"] = [x1, y1, x2, y2]
                    matched += 1
            if len(seen) == times.size:
                break
    finally:
        close = getattr(frames, "close", None)
        if close is not None:
            close()
    return matched


def parse_sizes(values: list[str]) -> dict[str, int]:
    sizes = dict(hr.DEFAULT_SAMPLE_SIZES)
    for value in values:
        name, _, count = value.partition("=")
        if name not in hr.STRATA or not count.isdigit():
            raise SystemExit(f"--size erwartet <schicht>=<anzahl>, bekannt: {', '.join(hr.STRATA)}")
        sizes[name] = int(count)
    return sizes


def frame_entry(scene: str, track_id: int, obs: dict, frame_height: int) -> dict:
    x1, y1, x2, y2 = obs["bbox"]
    return {
        "id": f"t{obs['timestamp']:010.3f}",
        "file": f"frames/{scene}/track-{track_id:04d}/t{obs['timestamp']:010.3f}.jpg",
        "timestamp": round(obs["timestamp"], 3),
        "bbox": [round(v, 1) for v in obs["bbox"]],
        "height_px": round(y2 - y1, 1),
        "height_ratio": round((y2 - y1) / frame_height, 4),
        "confidence": round(obs["confidence"], 4),
    }


def run(args: argparse.Namespace) -> int:
    run_dir = Path(args.run)
    out = Path(args.out)
    manifest_path = out / "manifest.json"
    judgements = out / "judgements.json"
    if judgements.exists() and json.loads(judgements.read_text(encoding="utf-8")).get("items"):
        raise SystemExit(f"{judgements} enthaelt bereits Urteile -- Stichprobe wird nicht neu gezogen.")
    if manifest_path.exists() and not args.force:
        raise SystemExit(f"{manifest_path} existiert bereits (--force zum Ersetzen).")
    for sub in ("frames", "m3a"):
        if (out / sub).exists():
            shutil.rmtree(out / sub)
    out.mkdir(parents=True, exist_ok=True)

    config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    sizes = parse_sizes(args.size or [])

    scenes: dict[str, dict] = {}
    observations: dict[str, dict[int, list[dict]]] = {}
    population: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    provenance = {"config.json": sha256(run_dir / "config.json")}
    for video in config["videos"]:
        for seg in video["segments"]:
            scene = f"holdout-{video['id']}-{seg['name']}"
            meta, tracks = load_scene(run_dir, scene)
            for name in (f"crops/{scene}/tracks.jsonl", f"raw/{scene}.jsonl", f"raw/{scene}.tracks.jsonl"):
                provenance[name] = sha256(run_dir / name)
            cfg = run_config(meta)
            ladder_cfg = replace(cfg, min_height_ratio=0.0, min_height_px=0.0, min_width_px=0.0)
            width, height = meta["width"], meta["height"]
            scenes[scene] = {"source": video["id"], "segment": seg["name"], "segment_kind": seg["kind"],
                             "video": meta["video"], "width": width, "height": height}
            observations[scene] = load_observations(run_dir / "raw" / f"{scene}.jsonl")
            for track in tracks:
                track_id = int(track["track_id"])
                obs = observations[scene].get(track_id, [])
                good = [o for o in obs if usable(o, width, height, cfg)]
                # Leiterbilder: dieselbe Regel ohne Groessengrenzen, damit
                # Seitenrand, Seitenverhaeltnis und Konfidenz weiter gelten.
                small = [o for o in obs if usable(o, width, height, ladder_cfg)]
                geo = bool(good)
                if track.get("state") == "confirmed" and track.get("role") == "athlete" \
                        and geo != bool(track.get("bib_eligible")):
                    raise SystemExit(f"{scene} Track {track_id}: Neuberechnung weicht von bib_eligible ab")
                population[video["id"]][hr.assign_stratum(track, geo)].append({
                    "scene": scene, "track_id": track_id, "track": track, "good": good, "small": small})

    sample: dict[str, dict[str, list[dict]]] = {}
    for source in sorted(population):
        for stratum in population[source]:
            population[source][stratum].sort(key=lambda r: (r["scene"], r["track_id"]))
        sample[source] = hr.draw_sample(population[source], sizes, args.seed)

    items: list[dict] = []
    wanted: dict[str, dict[float, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for source, per_stratum in sample.items():
        for stratum, rows in per_stratum.items():
            for row in rows:
                scene, track, track_id = row["scene"], row["track"], row["track_id"]
                info = scenes[scene]
                frames = [frame_entry(scene, track_id, o, info["height"])
                          for o in hr.spread(row["good"], args.frames)]
                ladder = []
                for band, obs in hr.ladder_frames(row["small"], info["height"]):
                    entry = frame_entry(scene, track_id, obs, info["height"])
                    entry["band"] = band
                    ladder.append(entry)
                for entry in frames + ladder:
                    wanted[scene][entry["timestamp"]].append(entry)
                items.append({
                    "item_id": f"{scene}/track-{track_id:04d}", "source": source, "scene": scene,
                    "segment": info["segment"], "segment_kind": info["segment_kind"],
                    "video": rel(Path(info["video"])),
                    "width": info["width"], "height": info["height"],
                    "track_id": track_id, "stratum": stratum,
                    "state": track.get("state"), "role": track.get("role"),
                    "role_score": track.get("role_score"), "bib_eligible": bool(track.get("bib_eligible")),
                    "bib_reason": track.get("bib_reason"),
                    "max_height_ratio": track.get("max_person_height_ratio"),
                    "max_height_px": track.get("max_person_height_px"),
                    "frames": frames, "ladder": ladder,
                })

    for scene, per_time in wanted.items():
        # Zeitstempel als Schluessel: gerundet wie im Manifest, damit Haupt-
        # und Leiterbild desselben Zeitpunkts dieselbe Datei teilen.
        n = extract_frames(scenes[scene]["video"], per_time, out)
        requested = sum(len(entries) for entries in per_time.values())
        print(f"{scene}: {n}/{requested} Bilder ausgeschnitten", file=sys.stderr)
    for item in items:
        for key in ("frames", "ladder"):
            missing = [f for f in item[key] if "crop_bbox" not in f]
            if missing:
                print(f"  {item['item_id']}: {len(missing)} Bild(er) nicht gefunden", file=sys.stderr)
            item[key] = [f for f in item[key] if "crop_bbox" in f]
            for f in item[key]:
                # Genau diese Bytes sieht der Mensch -- ihr Hash bindet jedes
                # Urteil an das gezeigte Bild.
                f["sha256"] = sha256(out / f["file"])
                cx1, cy1 = f["crop_bbox"][:2]
                x1, y1, x2, y2 = f["bbox"]
                f["person_in_crop"] = [round(x1 - cx1, 1), round(y1 - cy1, 1),
                                       round(x2 - cx1, 1), round(y2 - cy1, 1)]

    # Reihenfolge der Sichtung: gemischt ueber alle Schichten, damit die
    # Position in der Liste nichts ueber die automatische Einstufung verraet.
    order = list(range(len(items)))
    random.Random(f"{args.seed}:order").shuffle(order)
    items.sort(key=lambda i: i["item_id"])
    for position, item in zip(order, items):
        item["order"] = position

    videos = {info["video"] for info in scenes.values()}
    manifest = {
        "version": 2,
        "review_id": out.name,
        "created_at": hr.now_iso(),
        "run_dir": rel(run_dir),
        "provenance_sha256": provenance,
        "video_sha256": {rel(Path(v)): sha256(Path(v)) for v in sorted(videos)},
        "code": code_state(),
        "tools": tool_versions(),
        "seed": args.seed,
        "requested_sample_sizes": sizes,
        "frames_per_item": args.frames,
        "context_margin": {"x": CONTEXT_X, "y": CONTEXT_Y},
        "strata": hr.STRATA,
        "ladder_bands": [list(b) for b in hr.LADDER_BANDS],
        "scenes": {s: {k: (rel(Path(v)) if k == "video" else v) for k, v in info.items()}
                   for s, info in scenes.items()},
        "population": {src: {st: len(rows) for st, rows in per.items()} for src, per in population.items()},
        "sample_sizes": {src: {st: len(rows) for st, rows in per.items()} for src, per in sample.items()},
        "items": items,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(items)} Tracks in {manifest_path}", file=sys.stderr)
    for src in sorted(manifest["population"]):
        print(f"  {src}", file=sys.stderr)
        for st in hr.STRATA:
            print(f"    {st:20s} N={manifest['population'][src].get(st, 0):4d}  "
                  f"n={manifest['sample_sizes'][src].get(st, 0):3d}", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run", default=str(HERE / "holdout_runs" / "holdout_v1"))
    p.add_argument("--out", default=str(hr.DEFAULT_REVIEW_DIR))
    p.add_argument("--seed", type=int, default=20260923)
    p.add_argument("--frames", type=int, default=4, help="geeignete Bilder je Track (Standard: 4)")
    p.add_argument("--size", action="append", metavar="SCHICHT=N",
                   help="Stichprobengroesse je Quelle und Schicht ueberschreiben (mehrfach)")
    p.add_argument("--force", action="store_true", help="vorhandenes Manifest ohne Urteile ersetzen")
    return p


if __name__ == "__main__":
    raise SystemExit(run(build_parser().parse_args()))
