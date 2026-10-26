#!/usr/bin/env python3
"""Isolated detector workers on identical frozen crops; no live application imports."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import resource
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2
import numpy as np
from PIL import Image


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def letterbox(pixels, size=640):
    """Runner's fixed square padding and floor-sized resize, with RGB input."""
    h, w = pixels.shape[:2]
    scale = min(size / w, size / h)
    nw, nh = int(w * scale), int(h * scale)
    x, y = (size - nw) // 2, (size - nh) // 2
    canvas = np.full((size, size, 3), 114, np.uint8)
    canvas[y:y+nh, x:x+nw] = cv2.resize(pixels, (nw, nh))
    return np.ascontiguousarray(canvas.transpose(2, 0, 1)[None], dtype=np.float32) / 255, scale, (x, y)


def decode_yolo(output, scale, pad, width, height, min_score=.01):
    if output.shape != (1, 5, 8400):
        raise ValueError(f"unexpected single-class YOLO output: {output.shape}")
    rows = output[0].T
    rows = rows[np.isfinite(rows).all(axis=1) & (rows[:, 4] >= min_score)]
    if not len(rows):
        return []
    boxes = np.empty((len(rows), 4), dtype=np.float32)
    boxes[:, 0] = (rows[:, 0] - rows[:, 2] / 2 - pad[0]) / scale
    boxes[:, 1] = (rows[:, 1] - rows[:, 3] / 2 - pad[1]) / scale
    boxes[:, 2] = (rows[:, 0] + rows[:, 2] / 2 - pad[0]) / scale
    boxes[:, 3] = (rows[:, 1] + rows[:, 3] / 2 - pad[1]) / scale
    boxes[:, [0, 2]] = boxes[:, [0, 2]].clip(0, width)
    boxes[:, [1, 3]] = boxes[:, [1, 3]].clip(0, height)
    valid = (boxes[:, 2] > boxes[:, 0]) & (boxes[:, 3] > boxes[:, 1])
    boxes, scores = boxes[valid], rows[valid, 4]
    if not len(boxes):
        return []
    xywh = boxes.copy()
    xywh[:, 2:] -= xywh[:, :2]
    keep = cv2.dnn.NMSBoxes(xywh.tolist(), scores.tolist(), min_score - 1e-8, .5, top_k=0)
    indices = np.asarray(keep).reshape(-1)[:300]
    return [{"box": boxes[i].tolist(), "score": float(scores[i]), "claim": "bib"} for i in indices]


class RunnerOnnx:
    def __init__(self, path, bgr=False):
        self.net = cv2.dnn.readNetFromONNX(str(path))
        self.net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
        self.net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
        self.bgr = bgr

    def predict(self, pixels):
        if self.bgr:
            pixels = pixels[:, :, ::-1]
        blob, scale, pad = letterbox(pixels)
        self.net.setInput(blob)
        return decode_yolo(self.net.forward(), scale, pad, pixels.shape[1], pixels.shape[0])


class RtdetrReference:
    def __init__(self, path):
        from racevision.bib_localizer import RtDetrBibLocalizer
        self.reader = RtDetrBibLocalizer(path, min_score=.01, device="cpu")

    def predict(self, pixels):
        from racevision.bib_evidence import BibQuery
        h, w = pixels.shape[:2]
        query = BibQuery(None, 1, (0, 0, w, h), (0, 0, w, h), pixels)
        attempt, = self.reader.extract([query])
        return [{"box": list(e.region), "score": e.region_score, "claim": e.claim} for e in attempt.evidence]


class FaraphelNano:
    def __init__(self, path, threads):
        from ultralytics import YOLO
        self.model = YOLO(str(path), task="detect")
        self.threads = threads

    def predict(self, pixels):
        import torch
        torch.set_num_threads(self.threads)
        # Ultralytics's numpy interface expects BGR and converts to RGB itself.
        result = self.model.predict(np.ascontiguousarray(pixels[:, :, ::-1]), device="cpu", imgsz=640,
            rect=False, conf=.01, iou=.5, max_det=300, verbose=False, save=False)[0]
        torch.set_num_threads(self.threads)
        return [{"box": b, "score": float(s), "claim": "bib"}
                for b, s in zip(result.boxes.xyxy.tolist(), result.boxes.conf.tolist())]


def rss_mb():
    import psutil
    return psutil.Process().memory_info().rss / 1024**2


def versions():
    found = {}
    for name in ("numpy", "pillow", "opencv-python", "torch", "torchvision", "transformers", "ultralytics", "psutil"):
        try:
            found[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            pass
    return found


def worker(args):
    if args.out.exists():
        raise ValueError("worker output must be new")
    worklist = json.loads(args.worklist.read_text())
    items = worklist["images"]
    cv2.setNumThreads(args.threads)
    common_rss = rss_mb()
    started = time.perf_counter()
    if args.model in ("runner_rgb", "runner_bgr_compat"):
        backend_rss = common_rss
        backend_s = time.perf_counter() - started
        started = time.perf_counter()
        model = RunnerOnnx(args.weights, bgr=args.model == "runner_bgr_compat")
    else:
        import torch
        torch.set_num_threads(args.threads)
        if args.model == "faraphel_nano":
            import ultralytics
        else:
            from racevision.bib_localizer import RtDetrBibLocalizer
        backend_rss = rss_mb()
        backend_s = time.perf_counter() - started
        started = time.perf_counter()
        model = FaraphelNano(args.weights, args.threads) if args.model == "faraphel_nano" else RtdetrReference(args.weights)
    model_s = time.perf_counter() - started
    loaded_rss = rss_mb()
    first = np.array(Image.open(args.images / items[0]["file"]).convert("RGB"))
    started = time.perf_counter()
    for _ in range(3):
        model.predict(first)
    warmup_s = time.perf_counter() - started
    steady_rss = rss_mb()
    results = []
    for n, item in enumerate(items):
        path = args.images / item["file"]
        if sha256(path) != item["file_sha256"]:
            raise ValueError(f"crop hash differs: {item['image_id']}")
        pixels = np.array(Image.open(path).convert("RGB"))
        if hashlib.sha256(pixels.tobytes()).hexdigest() != item["pixel_sha256"]:
            raise ValueError("decoded input pixels differ")
        runs = []
        prediction = None
        max_score_difference = 0.0
        for _ in range(args.repeats):
            wall, cpu = time.perf_counter(), time.process_time()
            current = model.predict(pixels)
            runs.append({"wall_s": time.perf_counter()-wall, "cpu_s": time.process_time()-cpu})
            if prediction is not None:
                if len(current) != len(prediction):
                    raise ValueError("repeated inference changed proposal count")
                max_score_difference = max(max_score_difference,
                    max((abs(a["score"]-b["score"]) for a, b in zip(current, prediction)), default=0.0))
            prediction = current
        results.append({"image_id": item["image_id"], "predictions": prediction, "timings": runs,
                        "repeat_max_score_difference": max_score_difference, "rss_mb_after": rss_mb()})
        if n % 20 == 0:
            print(f"{args.model}: {n+1}/{len(items)}", flush=True)
    manifest = {"schema": "racevision.linda_detector_comparison/1", "model": args.model,
        "worklist_sha256": sha256(args.worklist), "weights_sha256": sha256(args.weights / "model.safetensors")
            if args.weights.is_dir() else sha256(args.weights),
        "code_sha256": sha256(Path(__file__)), "versions": versions(), "python": platform.python_version(),
        "threads": args.threads, "repeats": args.repeats, "warmups": 3,
        "torch_threads_after_inference": torch.get_num_threads() if args.model not in ("runner_rgb", "runner_bgr_compat") else None,
        "opencv_threads": cv2.getNumThreads(), "logical_cpu_count": os.cpu_count(),
        "system_load_average_end": os.getloadavg(),
        "checkpoint_files_sha256": {p.name: sha256(p) for p in args.weights.iterdir() if p.is_file()}
            if args.weights.is_dir() else {args.weights.name: sha256(args.weights)},
        "backend_import_wall_s": backend_s, "model_load_wall_s": model_s, "warmup_wall_s": warmup_s,
        "memory_mb": {"common_baseline_rss": common_rss, "backend_imported_rss": backend_rss,
                      "model_loaded_rss": loaded_rss, "after_warmup_rss": steady_rss,
                      "peak_process_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024},
        "cpu_percent_semantics": "process CPU / wall * 100; 100 percent is one logical CPU",
        "input_processing": "RT-DETR unchanged processor; Runner fixed 640 letterbox; Faraphel rect=False fixed 640 letterbox",
        "min_score": .01, "max_detections": 300, "yolo_nms_iou": .5,
        "scope": "Offline crops only. Pixel I/O and image decoding excluded from timings; model pre/postprocessing included. No OCR, owner proof, tracking or live scheduler evaluation."}
    args.out.mkdir(parents=True)
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (args.out / "predictions.json").write_text(json.dumps(results, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("runner_rgb", "runner_bgr_compat", "faraphel_nano", "rtdetr_reference"), required=True)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--worklist", type=Path, required=True)
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.threads < 1 or args.repeats < 1:
        parser.error("threads and repeats must be positive")
    worker(args)


if __name__ == "__main__":
    main()
