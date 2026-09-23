#!/usr/bin/env python3
"""Run the BIB localizer on many observations of the reviewed holdout tracks.

    .venv/bin/python review/temporal_bib_run.py

Temporal BIB study v1 (docs/TEMPORAL_BIB_V1.md, issue #5). Reads, never
writes: the frozen holdout review manifest (track population), the holdout_v1
run (raw observations, M3 configuration) and the source videos. Human
judgements are *not* read here; frame selection is label independent.

Layers per track:

* A: every observation that passes the unchanged M3 frame rule of the run,
* B: observations at 10-18 % frame height (same rule without the pixel
  floor), at most ``--cap-low`` per track, evenly spread in time.

Crops use ``racevision.bib.crop_box`` with the run's margin (identical to M3
crops), are written unscaled as JPEG and scored with the feasibility_v1
localizer at the holdout threshold. Output under ``--out``: manifest.json,
frames.jsonl (one record per crop with predictions), crops/.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO_ROOT))

from holdout_review_sample import (  # noqa: E402
    code_state, load_observations, load_scene, rel, run_config, sha256, tool_versions, usable,
)
from racevision.bib import crop_box  # noqa: E402
from racevision.bib_pixels import TIME_TOLERANCE  # noqa: E402
from racevision.video import FrameReader, probe_video  # noqa: E402
from racevision.visual import sharpness  # noqa: E402

LOW_BAND = (0.10, 0.18)


STUDY_FILES = ["review/temporal_bib_run.py", "review/temporal_bib_report.py", "docs/TEMPORAL_BIB_V1.md"]


def study_code_uncommitted() -> list[str] | None:
    """Study files with uncommitted changes; the run should start from a clean state."""
    import subprocess

    try:
        status = subprocess.run(["git", "status", "--porcelain", "--", *STUDY_FILES], cwd=REPO_ROOT,
                                capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return sorted(line[3:] for line in status.splitlines() if line.strip())


def spread(items: list[dict], count: int) -> list[dict]:
    """Evenly spread ``count`` items over a time-sorted list (deterministic)."""
    if len(items) <= count:
        return list(items)
    if count == 1:
        return [items[0]]
    return [items[round(i * (len(items) - 1) / (count - 1))] for i in range(count)]


def select_frames(observations: list[dict], width: int, height: int, cfg, cap_low: int) -> list[dict]:
    """Layer A (M3 rule) and capped layer B (10-18 %), label independent."""
    low_cfg = replace(cfg, min_height_ratio=LOW_BAND[0], min_height_px=0.0)
    layer_a, layer_b = [], []
    for obs in sorted(observations, key=lambda o: o["timestamp"]):
        ratio = (obs["bbox"][3] - obs["bbox"][1]) / height
        if usable(obs, width, height, cfg):
            layer_a.append({**obs, "layer": "A"})
        elif ratio < LOW_BAND[1] and usable(obs, width, height, low_cfg):
            layer_b.append({**obs, "layer": "B"})
    return layer_a + [{**o} for o in spread(layer_b, cap_low)]


def extract(video: str, wanted: dict[float, list[dict]], cfg, out: Path) -> int:
    """Decode the needed window once and write every requested crop."""
    if not wanted:
        return 0
    times = np.array(sorted(wanted), dtype=np.float64)
    info = probe_video(video)
    start = max(0.0, float(times[0]) - 1.0)
    frames = iter(FrameReader(info, start=start, duration=float(times[-1]) - start + 1.0, cadence=0.0))
    seen: set[float] = set()
    written = 0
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
                    box = crop_box(entry["bbox"], width, height, cfg)
                    if box is None:
                        continue
                    x1, y1, x2, y2 = box
                    pixels = frame.image[y1:y2, x1:x2]
                    target = out / entry["crop"]
                    target.parent.mkdir(parents=True, exist_ok=True)
                    # Same encoding as M3 crops: quality 95, no chroma subsampling.
                    Image.fromarray(pixels).save(target, quality=95, subsampling=0)
                    entry["crop_bbox"] = [x1, y1, x2, y2]
                    entry["sharpness"] = round(float(sharpness(pixels)), 1)
                    written += 1
            if len(seen) == times.size:
                break
    finally:
        close = getattr(frames, "close", None)
        if close is not None:
            close()
    return written


def localize(records: list[dict], out: Path, checkpoint: Path, threshold: float) -> float:
    """Score every written crop; same loading and post-processing as the holdout run."""
    import torch
    from transformers import RTDetrImageProcessor, RTDetrV2ForObjectDetection

    processor = RTDetrImageProcessor.from_pretrained(checkpoint)
    model = RTDetrV2ForObjectDetection.from_pretrained(checkpoint).eval()
    started = time.time()
    with torch.no_grad():
        for number, record in enumerate(records, start=1):
            image = Image.open(out / record["crop"]).convert("RGB")
            outputs = model(**processor(images=[image], return_tensors="pt"))
            result = processor.post_process_object_detection(
                outputs, threshold=threshold, target_sizes=torch.tensor([image.size[::-1]]))[0]
            record["preds"] = sorted(
                ({"box": [round(v, 1) for v in b.tolist()], "score": round(float(s), 4)}
                 for b, s in zip(result["boxes"], result["scores"])),
                key=lambda p: -p["score"])
            if number % 250 == 0:
                print(f"  localizer {number}/{len(records)}", file=sys.stderr, flush=True)
    return time.time() - started


def run(args: argparse.Namespace) -> int:
    out = Path(args.out)
    if (out / "manifest.json").exists():
        raise SystemExit(f"{out} already contains a run; runs are never overwritten.")
    review_manifest = Path(args.review_dir) / "manifest.json"
    review = json.loads(review_manifest.read_text(encoding="utf-8"))
    run_dir = REPO_ROOT / review["run_dir"]
    checkpoint = REPO_ROOT / args.checkpoint
    out.mkdir(parents=True, exist_ok=True)
    started = time.time()

    scenes: dict[str, tuple] = {}
    records: list[dict] = []
    wanted: dict[str, dict[float, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for item in sorted(review["items"], key=lambda i: i["item_id"]):
        scene = item["scene"]
        if scene not in scenes:
            meta, _ = load_scene(run_dir, scene)
            scenes[scene] = (meta, load_observations(run_dir / "raw" / f"{scene}.jsonl"), run_config(meta))
        meta, observations, cfg = scenes[scene]
        for obs in select_frames(observations[item["track_id"]], meta["width"], meta["height"], cfg, args.cap_low):
            x1, y1, x2, y2 = obs["bbox"]
            record = {
                "item_id": item["item_id"], "source": item["source"], "scene": scene,
                "stratum": item["stratum"], "track_id": item["track_id"], "layer": obs["layer"],
                "timestamp": round(obs["timestamp"], 3), "bbox": [round(v, 1) for v in obs["bbox"]],
                "height_px": round(y2 - y1, 1), "height_ratio": round((y2 - y1) / meta["height"], 4),
                "detection_confidence": round(obs["confidence"], 4),
                "crop": f"crops/{scene}/track-{item['track_id']:04d}/t{obs['timestamp']:010.3f}.jpg",
            }
            records.append(record)
            wanted[scene][obs["timestamp"]].append(record)
    print(f"{len(records)} crops requested for {len(review['items'])} tracks", file=sys.stderr)

    for scene, per_time in sorted(wanted.items()):
        meta, _, cfg = scenes[scene]
        written = extract(meta["video"], per_time, cfg, out)
        print(f"{scene}: {written}/{sum(len(v) for v in per_time.values())} crops", file=sys.stderr, flush=True)
    missing = [r for r in records if "crop_bbox" not in r]
    records = [r for r in records if "crop_bbox" in r]
    for record in records:
        record["crop_sha256"] = sha256(out / record["crop"])

    seconds = localize(records, out, checkpoint, args.threshold)
    with (out / "frames.jsonl").open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    frames_digest = hashlib.sha256((out / "frames.jsonl").read_bytes()).hexdigest()
    manifest = {
        "study": "temporal_bib_v1",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "review_manifest": rel(review_manifest),
        "review_manifest_sha256": sha256(review_manifest),
        "run_dir": review["run_dir"],
        "run_provenance_sha256": review["provenance_sha256"],
        "checkpoint": args.checkpoint,
        "checkpoint_sha256": sha256(checkpoint / "model.safetensors"),
        "code": code_state(),
        "study_code_uncommitted": study_code_uncommitted(),
        "tools": tool_versions(),
        "config": {"threshold": args.threshold, "input_size": 640, "cap_low": args.cap_low,
                   "low_band": list(LOW_BAND)},
        "counts": {"tracks": len(review["items"]), "crops": len(records), "missing": len(missing),
                   "layer_a": sum(r["layer"] == "A" for r in records),
                   "layer_b": sum(r["layer"] == "B" for r in records)},
        "localizer_seconds": round(seconds, 1),
        "total_seconds": round(time.time() - started, 1),
        "frames_jsonl_sha256": frames_digest,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(manifest["counts"]), f"{manifest['total_seconds']:.0f}s", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--review-dir", default=str(HERE / "holdout_reviews" / "holdout_v1_review"))
    parser.add_argument("--checkpoint", default="review/bib_runs/feasibility_v1/best")
    parser.add_argument("--out", default=str(HERE / "temporal_runs" / "temporal_v1"))
    parser.add_argument("--threshold", type=float, default=0.10)
    parser.add_argument("--cap-low", type=int, default=30)
    return parser


if __name__ == "__main__":
    raise SystemExit(run(build_parser().parse_args()))
