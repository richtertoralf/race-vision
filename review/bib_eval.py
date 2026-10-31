#!/usr/bin/env python3
"""Evaluiert einen BIB-Localization-Checkpoint auf einem COCO-Split.

    python3 review/bib_eval.py --checkpoint review/bib_runs/feasibility_v1/best \
        --coco-json review/bib_coco/test.json --run-name feasibility_v1

Nur Lesezugriff auf den angegebenen Split und die Crop-Bilder. Schreibt
Metriken und qualitative Beispielbilder nach ``review/bib_runs/<run-name>/eval_<split-stem>/``.

Metriken (IoU >= 0.5, ein-eindeutiges Greedy-Matching nach Score sortiert):

* Recall, Precision
* False Positives auf den no_bib_visible-Bildern des Splits
* Anzahl Bilder mit mindestens einem korrekten Treffer (von allen positiven Bildern)
* Recall-Aufschluesselung nach GT-Boxflaeche (Median-Split des Splits selbst --
  bei ~30-35 Testboxen nur als grobe Tendenz zu lesen, nicht als belastbare Statistik)
* zusaetzlich: einfache Single-Class-AP@0.5 (All-Point-Interpolation, kein
  pycocotools noetig)

Qualitative Beispiele (deterministisch nach file_name sortiert, keine
Handauswahl): gute Treffer, False Negatives, False Positives -- als
angezeichnete Bilder unter ``.../qualitative/{good,false_negative,false_positive}/``.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
from pathlib import Path

import torch
from PIL import Image, ImageDraw
from transformers import RTDetrImageProcessor, RTDetrV2ForObjectDetection

HERE = Path(__file__).resolve().parent
DEFAULT_IMAGE_ROOT = Path(os.environ.get("RACE_VISION_DATA", Path.home() / "race-vision-data")) / "bib-dataset-v1"
DEFAULT_RUNS_DIR = HERE / "bib_runs"
IOU_THRESHOLD = 0.5
GT_COLOR = (0, 200, 0)
PRED_COLOR = (230, 30, 30)


def iou_xyxy(a: list[float], b: list[float]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def xywh_to_xyxy(b: list[float]) -> list[float]:
    x, y, w, h = b
    return [x, y, x + w, y + h]


def load_split(coco_path: Path):
    data = json.loads(coco_path.read_text(encoding="utf-8"))
    anns_by_img: dict[int, list[dict]] = {}
    for a in data["annotations"]:
        anns_by_img.setdefault(a["image_id"], []).append(a)
    images = sorted(data["images"], key=lambda im: im["file_name"])
    return images, anns_by_img


@torch.no_grad()
def infer_all(model, processor, images, image_root, score_threshold, device):
    """Liefert je Bild eine Liste von {box:[x1,y1,x2,y2], score} bei jedem
    Score, sortiert nach Score absteigend. Kein NMS-Zusatzcode noetig --
    ``post_process_object_detection`` fuehrt bereits die modell-interne
    Query-basierte Deduplizierung durch (RT-DETR ist NMS-frei)."""
    model.eval()
    results = {}
    for meta in images:
        pil = Image.open(image_root / meta["file_name"]).convert("RGB")
        enc = processor(images=[pil], return_tensors="pt").to(device)
        out = model(**enc)
        target_sizes = torch.tensor([pil.size[::-1]])
        r = processor.post_process_object_detection(
            out, threshold=score_threshold, target_sizes=target_sizes
        )[0]
        preds = sorted(
            (
                {"box": box.tolist(), "score": float(score)}
                for box, score in zip(r["boxes"], r["scores"])
            ),
            key=lambda p: -p["score"],
        )
        results[meta["id"]] = preds
    return results


def match_greedy(gt_boxes: list[list[float]], preds: list[dict], iou_threshold: float):
    """Score-sortiertes Greedy-Matching, ein Pred pro GT-Box maximal.
    Liefert (tp_pred_indices, matched_gt_indices, fp_pred_indices)."""
    matched_gt: set[int] = set()
    tp_idx: list[int] = []
    fp_idx: list[int] = []
    for pi, p in enumerate(preds):
        best_iou, best_gi = 0.0, -1
        for gi, gt in enumerate(gt_boxes):
            if gi in matched_gt:
                continue
            i = iou_xyxy(gt, p["box"])
            if i > best_iou:
                best_iou, best_gi = i, gi
        if best_iou >= iou_threshold:
            matched_gt.add(best_gi)
            tp_idx.append(pi)
        else:
            fp_idx.append(pi)
    return tp_idx, matched_gt, fp_idx


def compute_ap(all_preds_with_labels: list[tuple[float, bool]], total_gt: int) -> float:
    """Single-Class-AP bei IoU>=0.5, All-Point-Interpolation (wie COCO/VOC2012).
    Erwartet Liste aus (score, is_tp) ueber alle Bilder hinweg, bereits mit
    Greedy-Matching pro Bild bestimmt."""
    if total_gt == 0:
        return float("nan")
    ranked = sorted(all_preds_with_labels, key=lambda x: -x[0])
    tp_cum = 0
    fp_cum = 0
    precisions = []
    recalls = []
    for score, is_tp in ranked:
        if is_tp:
            tp_cum += 1
        else:
            fp_cum += 1
        precisions.append(tp_cum / (tp_cum + fp_cum))
        recalls.append(tp_cum / total_gt)
    # all-point interpolation: precision envelope ist monoton fallend von rechts
    for i in range(len(precisions) - 2, -1, -1):
        precisions[i] = max(precisions[i], precisions[i + 1])
    ap = 0.0
    prev_recall = 0.0
    for p, r in zip(precisions, recalls):
        ap += p * (r - prev_recall)
        prev_recall = r
    return ap


def draw_boxes(pil: Image.Image, gt_boxes: list[list[float]], pred_boxes: list[dict]) -> Image.Image:
    im = pil.copy()
    draw = ImageDraw.Draw(im)
    for b in gt_boxes:
        draw.rectangle(b, outline=GT_COLOR, width=2)
    for p in pred_boxes:
        draw.rectangle(p["box"], outline=PRED_COLOR, width=1)
        draw.text((p["box"][0], max(0, p["box"][1] - 10)), f"{p['score']:.2f}", fill=PRED_COLOR)
    return im


def run(args: argparse.Namespace) -> int:
    device = torch.device("cpu")
    processor = RTDetrImageProcessor.from_pretrained(args.checkpoint)
    model = RTDetrV2ForObjectDetection.from_pretrained(args.checkpoint).to(device)

    images, anns_by_img = load_split(args.coco_json)
    preds_by_img = infer_all(model, processor, images, args.image_root, args.score_threshold, device)

    out_dir = DEFAULT_RUNS_DIR / args.run_name / f"eval_{args.coco_json.stem}"
    qual_dir = out_dir / "qualitative"
    for sub in ("good", "false_negative", "false_positive"):
        (qual_dir / sub).mkdir(parents=True, exist_ok=True)

    total_gt = 0
    total_tp = 0
    total_fp = 0
    total_fn = 0
    images_with_hit = 0
    n_positive_images = 0
    neg_images_with_fp = 0
    n_negative_images = 0
    ap_input: list[tuple[float, bool]] = []
    gt_areas_hit: list[tuple[float, bool]] = []  # (gt_area, was_matched)

    good_examples, fn_examples, fp_examples = [], [], []

    for meta in images:
        anns = anns_by_img.get(meta["id"], [])
        gt_xyxy = [xywh_to_xyxy(a["bbox"]) for a in anns]
        preds = preds_by_img[meta["id"]]
        tp_idx, matched_gt, fp_idx = match_greedy(gt_xyxy, preds, IOU_THRESHOLD)

        for pi, p in enumerate(preds):
            ap_input.append((p["score"], pi in tp_idx))
        for gi, gt_box in enumerate(gt_xyxy):
            area = (gt_box[2] - gt_box[0]) * (gt_box[3] - gt_box[1])
            gt_areas_hit.append((area, gi in matched_gt))

        if gt_xyxy:
            n_positive_images += 1
            total_gt += len(gt_xyxy)
            total_tp += len(matched_gt)
            total_fn += len(gt_xyxy) - len(matched_gt)
            if matched_gt:
                images_with_hit += 1
                good_examples.append((meta, gt_xyxy, preds, tp_idx))
            if len(matched_gt) < len(gt_xyxy):
                fn_examples.append((meta, gt_xyxy, preds, tp_idx))
        else:
            n_negative_images += 1
            if preds:
                neg_images_with_fp += 1
                fp_examples.append((meta, gt_xyxy, preds, tp_idx))

        total_fp += len(fp_idx)

    recall = total_tp / total_gt if total_gt else float("nan")
    precision = total_tp / (total_tp + total_fp) if (total_tp + total_fp) else float("nan")
    ap50 = compute_ap(ap_input, total_gt)

    areas = [a for a, _ in gt_areas_hit]
    size_breakdown = {}
    if areas:
        median_area = statistics.median(areas)
        small = [hit for a, hit in gt_areas_hit if a < median_area]
        large = [hit for a, hit in gt_areas_hit if a >= median_area]
        size_breakdown = {
            "median_gt_area_px2": median_area,
            "small_below_median": {"n": len(small), "recall": (sum(small) / len(small)) if small else float("nan")},
            "large_at_or_above_median": {"n": len(large), "recall": (sum(large) / len(large)) if large else float("nan")},
            "note": "Median-Split innerhalb dieses Splits, kein absoluter COCO-Groessenmassstab -- bei so wenigen Boxen nur als grobe Tendenz zu lesen.",
        }

    metrics = {
        "checkpoint": str(args.checkpoint),
        "coco_json": str(args.coco_json),
        "score_threshold": args.score_threshold,
        "iou_threshold": IOU_THRESHOLD,
        "n_images": len(images),
        "n_positive_images": n_positive_images,
        "n_negative_images": n_negative_images,
        "total_gt_boxes": total_gt,
        "total_tp": total_tp,
        "total_fp": total_fp,
        "total_fn": total_fn,
        "recall_at_iou0.5": recall,
        "precision_at_iou0.5": precision,
        "ap50_simple": ap50,
        "false_positives_on_no_bib_visible_images": neg_images_with_fp,
        "images_with_at_least_one_correct_hit": images_with_hit,
        "images_with_at_least_one_correct_hit_over_positive_images": images_with_hit / n_positive_images if n_positive_images else float("nan"),
        "size_breakdown": size_breakdown,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2), file=sys.stderr)
    print(f"Metriken geschrieben: {out_dir / 'metrics.json'}", file=sys.stderr)

    def save_examples(examples, sub, limit):
        examples = examples[: limit if limit else len(examples)]
        index = []
        for meta, gt_xyxy, preds, tp_idx in examples:
            pil = Image.open(args.image_root / meta["file_name"]).convert("RGB")
            annotated = draw_boxes(pil, gt_xyxy, preds)
            out_name = meta["file_name"].replace("/", "__")
            annotated.save(qual_dir / sub / out_name)
            index.append({
                "file_name": meta["file_name"],
                "image_id": meta["id"],
                "n_gt": len(gt_xyxy),
                "n_pred": len(preds),
                "n_tp": len(tp_idx),
            })
        (qual_dir / sub / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
        return len(examples)

    n_good = save_examples(good_examples, "good", args.max_examples)
    n_fn = save_examples(fn_examples, "false_negative", args.max_examples)
    n_fp = save_examples(fp_examples, "false_positive", args.max_examples)
    print(f"Qualitative Beispiele: {n_good} good, {n_fn} false_negative, {n_fp} false_positive -> {qual_dir}", file=sys.stderr)

    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--checkpoint", type=Path, required=True)
    p.add_argument("--coco-json", type=Path, required=True)
    p.add_argument("--image-root", type=Path, default=DEFAULT_IMAGE_ROOT)
    p.add_argument("--run-name", required=True)
    p.add_argument("--score-threshold", type=float, default=0.5)
    p.add_argument("--max-examples", type=int, default=8, help="0 = alle")
    return p


if __name__ == "__main__":
    raise SystemExit(run(build_parser().parse_args()))
