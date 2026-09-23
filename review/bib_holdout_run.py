#!/usr/bin/env python3
"""Erster unveraenderter BIB-Localization-Holdout-Test auf echten, bisher
unbenutzten Videos (feasibility_v1, Schwelle 0.10, kein Training, keine
Annotation, kein Threshold-Tuning).

    python3 review/bib_holdout_run.py --config review/holdout_intervals_v1.json \
        --run-name holdout_v1

Pro Segment aus der Config (Zeitintervalle vorab rein visuell ausgewaehlt,
siehe ``note`` in der Config-Datei):

1. ``python3 -m racevision`` -- Personenerkennung + Tracking (RT-DETRv2 R18,
   Standardparameter, unveraendert) auf dem Videoausschnitt.
2. ``racevision/m3a.py`` -- Standard-M3a-Kandidatenauswahl (unveraendert)
   schneidet Originalframes zu Personencrops zu.
3. Nach allen Segmenten: BIB-Lokalisierung mit dem trainierten
   ``feasibility_v1``-Checkpoint auf allen geharvesteten Crops, Schwelle 0.10.
   Keine Ground Truth vorhanden -- reine Inferenz, keine Metriken.

Schreibt nach ``review/holdout_runs/<run-name>/``:

* ``config.json`` -- Kopie der verwendeten Zeitintervalle
* ``raw/<scene>.jsonl`` / ``.tracks.jsonl`` -- M2.1-Rohlauf je Segment
* ``crops/<scene>/...`` -- M3a-Personencrops je Segment (Standardformat)
* ``predictions.json`` -- rohe BIB-Predictions je Crop (Score >= Schwelle)
* ``summary.json`` -- Frames/Laufzeit je Stufe, Score-Verteilung
* ``qualitative/`` -- deterministische Stichprobe visualisierter Treffer
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
DEFAULT_RUNS_DIR = HERE / "holdout_runs"
SCORE_BUCKETS = [0.10, 0.25, 0.50, 0.75, 1.01]


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", file=sys.stderr, flush=True)


def run_detection_tracking(video_path: str, start: float, duration: float,
                            obs_path: Path, summ_path: Path) -> float:
    t0 = time.time()
    cmd = [
        sys.executable, "-m", "racevision",
        "--input", video_path,
        "--start", str(start),
        "--duration", str(duration),
        "--observations", str(obs_path),
        "--summaries", str(summ_path),
        "--quiet",
    ]
    subprocess.run(cmd, cwd=REPO_ROOT, check=True)
    return time.time() - t0


def run_m3a_harvest(scene: str, video_path: str, obs_path: Path, summ_path: Path,
                     crops_dir: Path) -> float:
    t0 = time.time()
    cmd = [
        sys.executable, "-m", "racevision.m3a",
        "--scene", scene,
        "--observations", str(obs_path),
        "--summaries", str(summ_path),
        "--video", video_path,
        "--out", str(crops_dir),
        "--quiet",
    ]
    subprocess.run(cmd, cwd=REPO_ROOT, check=True)
    return time.time() - t0


def process_segments(config: dict, run_dir: Path) -> list[dict]:
    raw_dir = run_dir / "raw"
    crops_dir = run_dir / "crops"
    raw_dir.mkdir(parents=True, exist_ok=True)
    crops_dir.mkdir(parents=True, exist_ok=True)

    segment_stats = []
    for video in config["videos"]:
        for seg in video["segments"]:
            scene = f"holdout-{video['id']}-{seg['name']}"
            obs_path = raw_dir / f"{scene}.jsonl"
            summ_path = raw_dir / f"{scene}.tracks.jsonl"
            log(f"=== {scene} ({seg['label']}, {seg['kind']}, {seg['duration']}s) ===")

            log("  Stufe 1/2: Personenerkennung + Tracking (racevision)")
            t_detect = run_detection_tracking(
                video["path"], seg["start"], seg["duration"], obs_path, summ_path
            )
            log(f"    fertig in {t_detect:.1f}s")

            log("  Stufe 2/2: M3a-Kandidatenauswahl + Crop-Harvest")
            t_harvest = run_m3a_harvest(scene, video["path"], obs_path, summ_path, crops_dir)
            log(f"    fertig in {t_harvest:.1f}s")

            n_crops = sum(1 for _ in (crops_dir / scene).rglob("*.jpg")) if (crops_dir / scene).is_dir() else 0
            log(f"    {n_crops} Crops geschrieben")

            segment_stats.append({
                "video_id": video["id"],
                "scene": scene,
                "kind": seg["kind"],
                "label": seg["label"],
                "start": seg["start"],
                "duration": seg["duration"],
                "detection_tracking_seconds": t_detect,
                "m3a_harvest_seconds": t_harvest,
                "n_crops": n_crops,
            })
    return segment_stats


def run_bib_inference(run_dir: Path, checkpoint: Path, score_threshold: float,
                       max_qualitative: int = 24) -> dict:
    import torch
    from PIL import Image, ImageDraw
    from transformers import RTDetrImageProcessor, RTDetrV2ForObjectDetection

    device = torch.device("cpu")
    log(f"Lade BIB-Checkpoint: {checkpoint}")
    processor = RTDetrImageProcessor.from_pretrained(checkpoint)
    model = RTDetrV2ForObjectDetection.from_pretrained(checkpoint).to(device)
    model.eval()

    crops_dir = run_dir / "crops"
    crop_paths = sorted(crops_dir.rglob("*.jpg"))
    log(f"{len(crop_paths)} Crops fuer BIB-Inferenz gefunden.")

    predictions = []
    score_bucket_counts = [0] * (len(SCORE_BUCKETS) - 1)
    t0 = time.time()
    qualitative_candidates = []

    with torch.no_grad():
        for i, path in enumerate(crop_paths):
            pil = Image.open(path).convert("RGB")
            enc = processor(images=[pil], return_tensors="pt").to(device)
            out = model(**enc)
            target_sizes = torch.tensor([pil.size[::-1]])
            r = processor.post_process_object_detection(
                out, threshold=score_threshold, target_sizes=target_sizes
            )[0]
            preds = sorted(
                ({"box": [round(v, 1) for v in b.tolist()], "score": round(float(s), 4)}
                 for b, s in zip(r["boxes"], r["scores"])),
                key=lambda p: -p["score"],
            )
            for p in preds:
                for bi in range(len(SCORE_BUCKETS) - 1):
                    if SCORE_BUCKETS[bi] <= p["score"] < SCORE_BUCKETS[bi + 1]:
                        score_bucket_counts[bi] += 1
                        break
            rel = path.relative_to(crops_dir).as_posix()
            predictions.append({"crop": rel, "n_preds": len(preds), "preds": preds})
            if preds:
                qualitative_candidates.append((path, rel, preds))
            if (i + 1) % 50 == 0:
                log(f"  Inferenz {i + 1}/{len(crop_paths)}")

    inference_seconds = time.time() - t0
    log(f"BIB-Inferenz fertig in {inference_seconds:.1f}s ueber {len(crop_paths)} Crops.")

    (run_dir / "predictions.json").write_text(
        json.dumps(predictions, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    qual_dir = run_dir / "qualitative"
    qual_dir.mkdir(parents=True, exist_ok=True)
    sample = qualitative_candidates[:max_qualitative]
    for path, rel, preds in sample:
        im = Image.open(path).convert("RGB")
        draw = ImageDraw.Draw(im)
        for p in preds:
            draw.rectangle(p["box"], outline=(230, 30, 30), width=1)
            draw.text((p["box"][0], max(0, p["box"][1] - 10)), f"{p['score']:.2f}", fill=(230, 30, 30))
        out_name = rel.replace("/", "__")
        im.save(qual_dir / out_name)
    log(f"{len(sample)} annotierte Beispielbilder gespeichert unter {qual_dir}")

    return {
        "n_crops_total": len(crop_paths),
        "n_crops_with_prediction": len(qualitative_candidates),
        "inference_seconds": inference_seconds,
        "score_threshold": score_threshold,
        "score_bucket_counts": {
            f"[{SCORE_BUCKETS[i]:.2f},{SCORE_BUCKETS[i+1]:.2f})": score_bucket_counts[i]
            for i in range(len(SCORE_BUCKETS) - 1)
        },
        "qualitative_sample_n": len(sample),
    }


def run(args: argparse.Namespace) -> int:
    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    run_dir = DEFAULT_RUNS_DIR / args.run_name
    run_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(args.config, run_dir / "config.json")

    t_start = time.time()
    log(f"Holdout-Lauf '{args.run_name}' gestartet. Config: {args.config}")
    log(f"Ausgabeverzeichnis: {run_dir}")

    segment_stats = process_segments(config, run_dir)

    checkpoint = Path(config["checkpoint"])
    score_threshold = config["score_threshold"]
    inference_summary = run_bib_inference(run_dir, checkpoint, score_threshold)

    total_seconds = time.time() - t_start
    summary = {
        "run_name": args.run_name,
        "config_path": args.config,
        "checkpoint": str(checkpoint),
        "score_threshold": score_threshold,
        "total_seconds": total_seconds,
        "segments": segment_stats,
        "inference": inference_summary,
    }
    (run_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    log(f"Fertig in {total_seconds / 60:.1f} min. Zusammenfassung: {run_dir / 'summary.json'}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", required=True)
    p.add_argument("--run-name", required=True)
    return p


if __name__ == "__main__":
    raise SystemExit(run(build_parser().parse_args()))
