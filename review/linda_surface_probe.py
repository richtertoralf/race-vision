#!/usr/bin/env python3
"""Probe existing bib surfaces and contour proposals on frozen visual references."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
from PIL import Image

from racevision.bib_evidence import BibQuery
from review.bib_eval import iou_xyxy


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def coverage(inner, outer):
    """Fraction of a text region inside an object proposal, not identity proof."""
    x1, y1 = max(inner[0], outer[0]), max(inner[1], outer[1])
    x2, y2 = min(inner[2], outer[2]), min(inner[3], outer[3])
    area = (inner[2] - inner[0]) * (inner[3] - inner[1])
    return max(0, x2 - x1) * max(0, y2 - y1) / area if area > 0 else 0.0


def contour_proposals(pixels):
    """Preset generic quadrilaterals; no claim that rectangles are bibs."""
    import cv2
    gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(gray, 50, 150)
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    proposals = []
    for contour in contours:
        area = cv2.contourArea(contour)
        perimeter = cv2.arcLength(contour, True)
        polygon = cv2.approxPolyDP(contour, .03 * perimeter, True)
        if area < 16 or len(polygon) != 4 or not cv2.isContourConvex(polygon):
            continue
        x, y, w, h = cv2.boundingRect(polygon)
        if h < 4 or not .5 <= w / h <= 6 or area / (w * h) < .65:
            continue
        proposals.append({"box": [x, y, x + w, y + h], "score": float(area / (w * h)),
                          "claim": "geometric_proposal"})
    return proposals


def validate_reference(reference, images):
    ids = [r["case_id"] for r in reference["cases"]]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate reference case")
    for row in reference["cases"]:
        if row["review_status"] != "visually_reviewed_before_detector_predictions":
            raise ValueError("surface reference must precede detector inspection")
        for name, key in (("image", "image_sha256"), ("frame_image", "frame_sha256")):
            if sha256(images / row[name]) != row[key]:
                raise ValueError(f"image hash differs: {row['case_id']}")
        w, h = Image.open(images / row["image"]).size
        if (w, h) != (row["width"], row["height"]):
            raise ValueError("reference image dimensions differ")
        if row["state"] not in ("target_bib_visible", "no_bib_visible"):
            raise ValueError("unknown visual state")
        if (row["state"] == "target_bib_visible") != bool(row["boxes"]):
            raise ValueError("visual state and boxes disagree")
        for b in row["boxes"]:
            if not 0 <= b[0] < b[2] <= w or not 0 <= b[1] < b[3] <= h:
                raise ValueError("reference box outside image")


def evaluate(predictions, reference, cases, threshold=.10):
    """Count known surfaces and known negatives, never unlabelled positive regions."""
    results = {}
    for method in sorted({r["method"] for r in predictions}):
        for mode in sorted({r["mode"] for r in predictions}):
            entries = [r for r in predictions if r["method"] == method and r["mode"] == mode]
            details = []
            for entry in entries:
                ref = reference[entry["case_id"]]
                predictions_here = [p for p in entry["predictions"]
                                    if method == "contours" or p["score"] >= threshold]
                offset = ref["crop_origin"]
                gt = [[b[0] + offset[0], b[1] + offset[1], b[2] + offset[0], b[3] + offset[1]] for b in ref["boxes"]]
                best = max((iou_xyxy(g, p["box"]) for g in gt for p in predictions_here), default=0.0)
                text = cases[entry["case_id"]]["event"]["region"]
                supported = any(coverage(text, p["box"]) >= .5 for p in predictions_here)
                details.append({"case_id": entry["case_id"], "state": ref["state"],
                    "best_iou": best, "target_hit_iou50": bool(gt) and best >= .5,
                    "target_hit_iou30": bool(gt) and best >= .3,
                    "text_region_supported": supported,
                    "negative_proposal_count": len(predictions_here) if not gt else None})
            costs = [r["wall_s"] for r in entries]
            results[f"{method}/{mode}"] = {
                "positive_cases": sum(r["state"] == "target_bib_visible" for r in details),
                "target_hits_iou50": sum(r["target_hit_iou50"] for r in details),
                "target_hits_iou30": sum(r["target_hit_iou30"] for r in details),
                "negative_cases": sum(r["state"] == "no_bib_visible" for r in details),
                "negative_cases_with_proposal": sum(bool(r["negative_proposal_count"]) for r in details),
                "negative_proposals": sum(r["negative_proposal_count"] or 0 for r in details),
                "positive_text_regions_supported": sum(r["text_region_supported"] and r["state"] == "target_bib_visible" for r in details),
                "negative_text_regions_supported": sum(r["text_region_supported"] and r["state"] == "no_bib_visible" for r in details),
                "median_wall_s": float(np.median(costs)), "max_wall_s": max(costs), "details": details}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args()
    if args.out.exists() or args.threads < 1:
        parser.error("output must be new and thread count positive")
    reference = json.loads(args.reference.read_text())
    if sha256(args.cases) != reference["source_cases_sha256"]:
        raise ValueError("case manifest differs from the visual reference")
    validate_reference(reference, args.images)
    cases = {r["case_id"]: r for r in json.loads(args.cases.read_text())}
    import torch
    import cv2
    from racevision.bib_localizer import RtDetrBibLocalizer
    torch.set_num_threads(args.threads)
    cv2.setNumThreads(args.threads)
    started = time.perf_counter()
    localizer = RtDetrBibLocalizer(args.checkpoint, min_score=.01, device="cpu")
    load_s = time.perf_counter() - started
    # One unmeasured warmup; no checkpoint/model/preprocessing changes.
    first = reference["cases"][0]
    pixels = np.array(Image.open(args.images / first["image"]).convert("RGB"))
    localizer.extract([BibQuery(None, first["track_id"], (0, 0, pixels.shape[1], pixels.shape[0]),
                               (0, 0, pixels.shape[1], pixels.shape[0]), pixels)])
    outputs = []
    for row in reference["cases"]:
        cid = row["case_id"]
        case = cases[cid]
        for mode in ("person_review_crop", "original_ocr_crop"):
            if mode == "person_review_crop":
                pixels = np.array(Image.open(args.images / row["image"]).convert("RGB"))
                x, y = row["crop_origin"]
                crop = (x, y, x + pixels.shape[1], y + pixels.shape[0])
            else:
                crop = tuple(case["attempt"]["crop_bbox"])
                pixels = np.array(Image.open(args.images / row["frame_image"]).convert("RGB").crop(crop))
            query = BibQuery(None, row["track_id"], tuple(case["attempt"]["person_bbox"]), crop, pixels)
            for method in ("contours", "existing_localizer"):
                wall, cpu = time.perf_counter(), time.process_time()
                if method == "contours":
                    pred = contour_proposals(pixels)
                    for p in pred:
                        b = p["box"]; p["box"] = [b[0]+crop[0], b[1]+crop[1], b[2]+crop[0], b[3]+crop[1]]
                else:
                    attempt, = localizer.extract([query])
                    pred = [{"box": list(e.region), "score": e.region_score, "claim": e.claim} for e in attempt.evidence]
                outputs.append({"case_id": cid, "method": method, "mode": mode,
                                "crop_bbox": crop, "wall_s": time.perf_counter()-wall,
                                "cpu_s": time.process_time()-cpu, "predictions": pred})
        print(f"Completed {cid}", flush=True)
    manifest = {"schema": "racevision.linda_surface_probe/1", "source_reference_sha256": sha256(args.reference),
        "source_cases_sha256": sha256(args.cases), "code_sha256": sha256(Path(__file__)),
        "code_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "producer": localizer.producer.to_dict(), "python": platform.python_version(),
        "torch": torch.__version__, "opencv": cv2.__version__, "cpu_threads": args.threads,
        "checkpoint_files": {p.name: sha256(p) for p in args.checkpoint.iterdir() if p.is_file()},
        "load_wall_s": load_s, "operating_point": {"localizer_min_score": .10, "target_iou": [.5, .3],
            "text_region_coverage": .5, "contours": "Canny 50/150, polygon epsilon .03, area>=16, h>=4, aspect .5..6, rectangle fill>=.65"},
        "scope": "Selected diagnostic visual references, not an independent or representative accuracy estimate. No OCR rerun, owner proof or live decision changes."}
    summary = evaluate(outputs, {r["case_id"]: r for r in reference["cases"]}, cases)
    args.out.mkdir(parents=True)
    for name, value in (("manifest.json", manifest), ("predictions.json", outputs), ("summary.json", summary)):
        (args.out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
