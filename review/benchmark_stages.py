#!/usr/bin/env python3
"""Misst die Kosten der Pipeline-Stufen einzeln auf der aktuellen Maschine.

    .venv/bin/python review/benchmark_stages.py

Reine Messung, keine Aenderung an Pipeline oder Modellen. Gemessen werden:

* Dekodieren **aller** Quellbilder (``FrameReader`` mit ``cadence=0``),
* Personendetektion (RT-DETRv2 R18, Eingang 640, Batch 1 und 8),
* ByteTrack-Aktualisierungen (gespeicherte Boxen eines Holdout-Segments),
* BIB-Localizer ``feasibility_v1`` auf Holdout-Crops bei 640/416/320,
  Batch 1 und 12 -- **nur Zeit**; ob kleinere Eingaenge genauso gut
  lokalisieren, ist damit nicht gemessen.

Ausgegeben wird Markdown fuer ``docs/BASELINE_MEASUREMENTS.md``. Die Zahlen
gelten fuer diese Maschine und diese Konfiguration; sie sind keine
Live-Zusage.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import platform
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
sys.path.insert(0, str(REPO_ROOT))

VIDEOS = {
    "Erdmannsdorf 1280x720 AV1 30 fps": (
        "holdout-videos/D6R9bwe3xZ0-41. Zschopautallauf Erdmannsdorf 2026 ｜ Zieleinläufe & Ergebnisse.mp4", 60.0),
    "Rollski 1920x1080 H.264 30 fps": (
        "holdout-videos/RMz9so-d4mM-Deutschlandpokal Skilanglauf - Zentrale Leistungskontrolle Rollski FT (U16 & U18).mp4",
        1400.0),
}
TRACK_REPLAY = "review/holdout_runs/holdout_v1/raw/holdout-erdmannsdorf-active1.jsonl"
BIB_CHECKPOINT = "review/bib_runs/feasibility_v1/best"
BIB_CROPS = "review/holdout_runs/holdout_v1/crops/*/*/*.jpg"


def cpu_name() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "?"


REPEATS = 3


def timed(fn, per: int) -> str:
    """Median und Spannweite ueber REPEATS Durchgaenge, je Einheit in ms."""
    values = []
    for _ in range(REPEATS):
        started = time.perf_counter()
        fn()
        values.append((time.perf_counter() - started) / per * 1000)
    values.sort()
    return f"{values[len(values) // 2]:.0f} ms ({values[0]:.0f}–{values[-1]:.0f})"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seconds", type=float, default=15.0, help="Videoabschnitt fuer Dekodierung")
    parser.add_argument("--frames", type=int, default=8, help="Bilder je Detektionsmessung")
    parser.add_argument("--crops", type=int, default=12, help="Crops je Localizer-Messung")
    args = parser.parse_args()

    import numpy as np
    import torch
    from PIL import Image
    from transformers import RTDetrImageProcessor, RTDetrV2ForObjectDetection

    from racevision.detection import PersonDetector
    from racevision.tracking import ByteTracker
    from racevision.video import FrameReader, probe_video

    out = [f"Maschine: {cpu_name()}, {os.cpu_count()} logische CPUs, keine GPU genutzt; "
           f"torch {torch.__version__}, {torch.get_num_threads()} Threads; "
           f"{time.strftime('%Y-%m-%d')}", ""]
    out += [f"Zeiten: Median (Spannweite) ueber {REPEATS} Durchgaenge nach einem Aufwaermlauf.", "",
            "| Stufe | Material | Messung |", "|---|---|---|"]

    samples: dict[str, list] = {}
    for name, (path, start) in VIDEOS.items():
        info = probe_video(str(REPO_ROOT / path))
        began = time.perf_counter()
        count = 0
        for frame in FrameReader(info, start=start, duration=args.seconds, cadence=0.0):
            count += 1
            if count % 45 == 0:
                samples.setdefault(name, []).append(frame.image.copy())
        elapsed = time.perf_counter() - began
        out.append(f"| Dekodieren, alle Bilder (RGB) | {name} | {count / elapsed:.0f} Bilder/s |")

    detector = PersonDetector()
    for name, images in samples.items():
        images = images[: args.frames]
        detector.detect_batch(images[:1])  # Aufwaermen
        single = timed(lambda: [detector.detect_batch([im]) for im in images], len(images))
        batch = timed(lambda: detector.detect_batch(images), len(images))
        out.append(f"| Personendetektion 640 | {name} | {single}/Bild (Batch 1), "
                   f"{batch}/Bild (Batch {len(images)}) |")

    frames: dict[float, list] = {}
    with open(REPO_ROOT / TRACK_REPLAY, encoding="utf-8") as handle:
        for line in handle:
            obs = json.loads(line)
            frames.setdefault(obs["timestamp"], []).append((obs["bbox"], obs["confidence"]))
    tracker = ByteTracker()
    began = time.perf_counter()
    for ts in sorted(frames):
        boxes = np.array([b for b, _ in frames[ts]], np.float32)
        scores = np.array([s for _, s in frames[ts]], np.float32)
        tracker.update(boxes, scores, ts)
    per_update = (time.perf_counter() - began) / len(frames)
    out.append(f"| ByteTrack-Aktualisierung | {len(frames)} gespeicherte Zeitpunkte (Erdmannsdorf) | "
               f"{per_update * 1000:.2f} ms/Aktualisierung |")

    processor = RTDetrImageProcessor.from_pretrained(REPO_ROOT / BIB_CHECKPOINT)
    model = RTDetrV2ForObjectDetection.from_pretrained(REPO_ROOT / BIB_CHECKPOINT).eval()
    crops = [Image.open(p).convert("RGB") for p in sorted(glob.glob(str(REPO_ROOT / BIB_CROPS)))[: args.crops]]
    with torch.no_grad():
        for size in (640, 416, 320):
            kw = {"size": {"height": size, "width": size}}
            model(**processor(images=crops[:1], return_tensors="pt", **kw))
            single = timed(lambda: [model(**processor(images=[c], return_tensors="pt", **kw)) for c in crops],
                           len(crops))
            batch = timed(lambda: model(**processor(images=crops, return_tensors="pt", **kw)), len(crops))
            out.append(f"| BIB-Localizer {size}x{size} (nur Zeit) | {len(crops)} Holdout-Crops | "
                       f"{single}/Crop (Batch 1), {batch}/Crop (Batch {len(crops)}) |")

    print("\n".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
