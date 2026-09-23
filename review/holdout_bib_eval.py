#!/usr/bin/env python3
"""Evaluate a BIB localizer checkpoint on holdout-v1-bibs (docs/BIB_EVALUATION.md).

    .venv/bin/python review/holdout_bib_eval.py \
        --checkpoint review/bib_runs/feasibility_v1/best --name feasibility_v1

Only the dev split by default. ``--split test`` additionally needs ``--testbook``
and must be entered in the test book of docs/BIB_EVALUATION.md.

Inference keeps every box down to MIN_SCORE so that operating points can be
chosen afterwards without rerunning the model. Writes
``review/holdout_bib_eval/<name>/<split>/{predictions.json,metrics.json,examples.html}``.

Terms:

* target box: ground-truth BIB of the person in the tracker box,
* other box: ground-truth BIB of another person in the crop,
* a prediction is matched greedily by score to a free ground-truth box of either
  kind at IoU >= the matching threshold; unmatched predictions are false positives,
* operational hit: the rule used by the temporal study and holdout review --
  score >= 0.10 and box centre inside the torso zone of the crop.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import random
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO_ROOT))

from bib_eval import compute_ap, iou_xyxy  # noqa: E402
from temporal_bib_report import SCORE_THRESHOLD, TORSO_X, TORSO_Y, wilson  # noqa: E402

# dev is holdout-v1-bibs dev plus its extension; test only holdout-v1-bibs (docs/BIB_DATASET.md).
SETS = {"dev": ("holdout_v1_bibs", "holdout_v1_bibs_dev2"), "test": ("holdout_v1_bibs",)}
OUT_ROOT = HERE / "holdout_bib_eval"
MIN_SCORE = 0.01
IOU_MAIN = 0.5
IOU_LOOSE = 0.3
FP_BUDGET = 0.10  # false positives per image at the primary operating point
BOOTSTRAP = 2000
HEIGHT_BINS = ((0, 12, "<12 px"), (12, 16, "12-16 px"), (16, 22, "16-22 px"), (22, math.inf, ">=22 px"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def git_head() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True).stdout.strip()


def load_set(split: str) -> list[dict]:
    """Worklist items of one split, from every set of that split, joined with their human judgement."""
    items: list[dict] = []
    for name in SETS[split]:
        folder = HERE / "annotation_sets" / name
        worklist = json.loads((folder / "worklist.json").read_text(encoding="utf-8"))
        truth = json.loads((folder / "ground_truth.json").read_text(encoding="utf-8"))["images"]
        for item in worklist["images"]:
            if item["split"] != split:
                continue
            key = f"{item['scene']}/{item['crop']}"
            entry = truth[key]
            if not entry.get("complete", False) or entry["state"] == "unclear":
                print(f"warning: {name} {key} incomplete or unclear", file=sys.stderr)
            boxes = [{"box": [b["x1"], b["y1"], b["x2"], b["y2"]], "target": bool(b.get("target_track")),
                      "readable": b.get("readable"), "number": b.get("number")} for b in entry["boxes"]]
            items.append({**item, "key": key, "set": name, "image_root": worklist["image_root"],
                          "gt": boxes, "box_error": bool(entry.get("box_error"))})
    keys = [i["key"] for i in items]
    if len(keys) != len(set(keys)):
        raise SystemExit("the same image appears in two sets")
    return items


def infer(items: list[dict], localizer) -> dict[str, list[dict]]:
    """Predictions through the runtime adapter, as crop-relative boxes (the ground truth is crop-relative)."""
    import numpy as np
    from PIL import Image

    from racevision.bib_evidence import BibQuery, frame_to_crop

    preds = {}
    for item in items:
        pixels = np.array(Image.open(REPO_ROOT / item["image_root"] / item["scene"] / item["crop"]).convert("RGB"))
        query = BibQuery(frame=None, track_id=item["track_id"], person_bbox=tuple(item["bbox"]),
                         crop_bbox=tuple(item["crop_bbox"]), pixels=pixels)
        attempt, = localizer.extract([query])
        preds[item["key"]] = [{"box": [round(v, 1) for v in frame_to_crop(e.region, attempt.crop_bbox)],
                               "score": round(float(e.region_score), 4)} for e in attempt.evidence]
    return preds


def match(gt: list[dict], preds: list[dict], threshold: float, iou: float) -> list[dict]:
    """Label each prediction >= threshold: target / other / fp; greedy by score."""
    taken: set[int] = set()
    labelled = []
    for pred in preds:
        if pred["score"] < threshold:
            continue
        best, best_iou = -1, 0.0
        for index, box in enumerate(gt):
            if index in taken:
                continue
            value = iou_xyxy(box["box"], pred["box"])
            if value > best_iou:
                best, best_iou = index, value
        if best_iou >= iou:
            taken.add(best)
            labelled.append({**pred, "kind": "target" if gt[best]["target"] else "other", "gt": best})
        else:
            labelled.append({**pred, "kind": "fp", "gt": None})
    return labelled


def in_torso(box: list[float], width: float, height: float) -> bool:
    cx, cy = (box[0] + box[2]) / 2 / width, (box[1] + box[3]) / 2 / height
    return TORSO_X[0] <= cx <= TORSO_X[1] and TORSO_Y[0] <= cy <= TORSO_Y[1]


def crop_size(item: dict) -> tuple[float, float]:
    x1, y1, x2, y2 = item["crop_bbox"]
    return x2 - x1, y2 - y1


def height_bin(box: list[float]) -> str:
    height = box[3] - box[1]
    return next(label for low, high, label in HEIGHT_BINS if low <= height < high)


_LABELS: dict[tuple[str, float], list[dict]] = {}


def labels(item: dict, preds: list[dict], threshold: float, iou: float) -> list[dict]:
    """match() at any threshold, from one matching at MIN_SCORE.

    Greedy matching visits predictions by descending score, so the labels of
    all predictions >= t do not depend on the lower-scored ones below t.
    """
    key = (item["key"], iou)
    if key not in _LABELS:
        _LABELS[key] = match(item["gt"], preds, MIN_SCORE, iou)
    return [p for p in _LABELS[key] if p["score"] >= threshold]


def score_image(item: dict, preds: list[dict], threshold: float, iou: float) -> dict:
    labelled = labels(item, preds, threshold, iou)
    found = {p["gt"] for p in labelled if p["gt"] is not None}
    return {
        "targets": [(box, index in found) for index, box in enumerate(item["gt"]) if box["target"]],
        "others": [(box, index in found) for index, box in enumerate(item["gt"]) if not box["target"]],
        "fp": sum(p["kind"] == "fp" for p in labelled),
        "labelled": labelled,
    }


def operating_point(items: list[dict], preds: dict, iou: float) -> float:
    """Lowest score threshold whose false positives per image stay within FP_BUDGET."""
    fp_scores = sorted((p["score"] for i in items for p in labels(i, preds[i["key"]], MIN_SCORE, iou)
                        if p["kind"] == "fp"), reverse=True)
    allowed = int(FP_BUDGET * len(items))
    if len(fp_scores) <= allowed:
        return MIN_SCORE
    # Just above the first false positive that would exceed the budget.
    cut = fp_scores[allowed]
    above = [p["score"] for i in items for p in labels(i, preds[i["key"]], MIN_SCORE, iou) if p["score"] > cut]
    return min(above) if above else 1.0


def target_recall(items: list[dict], preds: dict, threshold: float, iou: float, select=lambda item, box: True) -> tuple[int, int]:
    hit = total = 0
    for item in items:
        for box, found in score_image(item, preds[item["key"]], threshold, iou)["targets"]:
            if select(item, box):
                total += 1
                hit += found
    return hit, total


def bootstrap(items: list[dict], statistic, seed: int = 20260923) -> tuple[float, float] | None:
    """95 % percentile interval, resampling whole tracks."""
    tracks: dict[tuple, list[dict]] = defaultdict(list)
    for item in items:
        tracks[(item["scene"], item["track_id"])].append(item)
    keys = sorted(tracks)
    rng = random.Random(seed)
    values = []
    for _ in range(BOOTSTRAP):
        sample = [item for _ in keys for item in tracks[keys[rng.randrange(len(keys))]]]
        value = statistic(sample)
        if value is not None:
            values.append(value)
    if not values:
        return None
    values.sort()
    return values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]


def ratio(k: int, n: int) -> dict:
    return {"k": k, "n": n, "p": round(k / n, 3) if n else None,
            "ci95_wilson": [round(v, 3) for v in wilson(k, n)] if n else None}


def evaluate(items: list[dict], preds: dict) -> dict:
    metrics: dict = {"n_images": len(items), "n_tracks": len({(i["scene"], i["track_id"]) for i in items})}
    n_target = sum(b["target"] for i in items for b in i["gt"])
    metrics["ground_truth"] = {
        "images_with_target_bib": sum(any(b["target"] for b in i["gt"]) for i in items),
        "target_boxes": n_target,
        "target_readable": sum(b["target"] and b["readable"] is True for i in items for b in i["gt"]),
        "other_boxes": sum(not b["target"] for i in items for b in i["gt"]),
        "images_without_bib": sum(not i["gt"] for i in items),
        "box_error_images": sum(i["box_error"] for i in items),
    }

    # AP over all BIBs and over target BIBs (other-person matches ignored there).
    for iou in (IOU_MAIN, IOU_LOOSE):
        ranked_all, ranked_target = [], []
        for item in items:
            for p in score_image(item, preds[item["key"]], MIN_SCORE, iou)["labelled"]:
                ranked_all.append((p["score"], p["kind"] != "fp"))
                if p["kind"] != "other":
                    ranked_target.append((p["score"], p["kind"] == "target"))
        metrics[f"ap_all_iou{iou}"] = round(compute_ap(ranked_all, sum(len(i["gt"]) for i in items)), 3)
        metrics[f"ap_target_iou{iou}"] = round(compute_ap(ranked_target, n_target), 3)

    # Primary: target recall at <= FP_BUDGET false positives per image.
    for iou in (IOU_MAIN, IOU_LOOSE):
        threshold = operating_point(items, preds, iou)
        hit, total = target_recall(items, preds, threshold, iou)
        ci = bootstrap(items, lambda s: (lambda h, t: h / t if t else None)(*target_recall(s, preds, threshold, iou)))
        metrics[f"primary_iou{iou}"] = {"threshold": threshold, "target_recall": ratio(hit, total),
                                        "ci95_track_bootstrap": [round(v, 3) for v in ci] if ci else None}

    # Fixed operating point of the pipeline (0.10), several breakdowns.
    fixed = {}
    for iou in (IOU_MAIN, IOU_LOOSE):
        rows = {}
        for name, select in {
            "all": lambda i, b: True,
            "readable": lambda i, b: b["readable"] is True,
            "not_readable": lambda i, b: b["readable"] is False,
            **{f"source={s}": (lambda s: lambda i, b: i["source"] == s)(s) for s in sorted({i["source"] for i in items})},
            **{f"layer={l}": (lambda l: lambda i, b: i["layer"] == l)(l) for l in ("A", "B")},
            **{f"bib_height {label}": (lambda label: lambda i, b: height_bin(b["box"]) == label)(label)
               for *_, label in HEIGHT_BINS},
        }.items():
            rows[name] = ratio(*target_recall(items, preds, SCORE_THRESHOLD, iou, select))
        for source in sorted({i["source"] for i in items}):
            for layer in ("A", "B"):
                for readable in (True, False):
                    rows[f"{source}/{layer}/readable={readable}"] = ratio(*target_recall(
                        items, preds, SCORE_THRESHOLD, iou,
                        lambda i, b, s=source, l=layer, r=readable: i["source"] == s and i["layer"] == l and b["readable"] is r))
        scored = [score_image(i, preds[i["key"]], SCORE_THRESHOLD, iou) for i in items]
        fixed[f"iou{iou}"] = {
            "target_recall": rows,
            "other_boxes_found": ratio(sum(f for s in scored for _, f in s["others"]), sum(len(s["others"]) for s in scored)),
            "fp_per_image": round(sum(s["fp"] for s in scored) / len(items), 3),
            "fp_per_image_without_bib": round(sum(s["fp"] for s, i in zip(scored, items) if not i["gt"])
                                              / max(1, sum(not i["gt"] for i in items)), 3),
            "images_without_bib_with_fp": ratio(sum(bool(s["fp"]) for s, i in zip(scored, items) if not i["gt"]),
                                                sum(not i["gt"] for i in items)),
        }
    metrics["at_threshold_0.10"] = fixed

    # Operational hit (score >= 0.10, centre in torso zone) against the truth.
    confusion: dict[str, int] = defaultdict(int)
    hit_kind: dict[str, int] = defaultdict(int)
    for item in items:
        width, height = crop_size(item)
        labelled = labels(item, preds[item["key"]], SCORE_THRESHOLD, IOU_LOOSE)
        torso = [p for p in labelled if in_torso(p["box"], width, height)]
        has_target = any(b["target"] for b in item["gt"])
        confusion[f"target_visible={has_target}/operational_hit={bool(torso)}"] += 1
        if torso:
            best = torso[0]  # highest score
            hit_kind[best["kind"]] += 1
    metrics["operational_hit"] = {
        "image_confusion": dict(sorted(confusion.items())),
        "best_torso_box_is": dict(sorted(hit_kind.items())),
        "note": f"box kind by IoU >= {IOU_LOOSE} against any ground-truth BIB",
    }

    # Where do other-person BIBs lie? Torso zone would attribute them to the target.
    torso_other = sum(in_torso(b["box"], *crop_size(i)) for i in items for b in i["gt"] if not b["target"])
    torso_target = sum(in_torso(b["box"], *crop_size(i)) for i in items for b in i["gt"] if b["target"])
    metrics["zone_check"] = {"other_boxes_centre_in_torso": ratio(torso_other, metrics["ground_truth"]["other_boxes"]),
                             "target_boxes_centre_in_torso": ratio(torso_target, n_target)}

    # Track level (two frames per track): any target found vs any target visible.
    per_track: dict[tuple, list[bool]] = defaultdict(lambda: [False, False])
    for item in items:
        state = per_track[(item["scene"], item["track_id"], item["source"])]
        for _, found in score_image(item, preds[item["key"]], SCORE_THRESHOLD, IOU_LOOSE)["targets"]:
            state[0] = True
            state[1] |= found
    by_source: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for (_, _, source), (visible, found) in per_track.items():
        if visible:
            by_source[source][0] += 1
            by_source[source][1] += found
    metrics["tracks_with_visible_target_found"] = {s: ratio(f, v) for s, (v, f) in sorted(by_source.items())}

    # Score separation: best score on target boxes vs best false-positive score.
    target_scores, fp_scores = [], []
    for item in items:
        for p in score_image(item, preds[item["key"]], MIN_SCORE, IOU_LOOSE)["labelled"]:
            (target_scores if p["kind"] == "target" else fp_scores if p["kind"] == "fp" else []).append(p["score"])
    def quantiles(values):
        values = sorted(values)
        return {q: round(values[min(len(values) - 1, int(q * len(values)))], 3) for q in (0.5, 0.9)} if values else {}
    metrics["score_distribution"] = {"matched_target": {"n": len(target_scores), **quantiles(target_scores)},
                                     "false_positive": {"n": len(fp_scores), **quantiles(fp_scores)}}
    return metrics


def examples_html(items: list[dict], preds: dict, out: Path) -> None:
    """Every image with a target BIB or a prediction, boxes drawn on top; deterministic order."""
    rows = []
    for item in sorted(items, key=lambda i: i["order"]):
        scored = score_image(item, preds[item["key"]], SCORE_THRESHOLD, IOU_LOOSE)
        if not item["gt"] and not scored["labelled"]:
            continue
        width, height = crop_size(item)
        shapes = []
        for box in item["gt"]:
            colour = "#2ecc71" if box["target"] else "#3498db"
            x1, y1, x2, y2 = box["box"]
            shapes.append(f'<rect x="{x1}" y="{y1}" width="{x2-x1}" height="{y2-y1}" fill="none" stroke="{colour}" stroke-width="1"/>')
        for p in scored["labelled"]:
            x1, y1, x2, y2 = p["box"]
            colour = {"target": "#f1c40f", "other": "#9b59b6", "fp": "#e74c3c"}[p["kind"]]
            shapes.append(f'<rect x="{x1}" y="{y1}" width="{x2-x1}" height="{y2-y1}" fill="none" stroke="{colour}" '
                          f'stroke-width="1" stroke-dasharray="2,1"/>')
        missed = sum(not f for _, f in scored["targets"])
        label = (f"#{item['order'] + 1} {item['source'][:5]} {item['layer']} "
                 f"Ziel {len(scored['targets']) - missed}/{len(scored['targets'])} FP {scored['fp']}")
        src = Path("..") / ".." / ".." / (REPO_ROOT / item["image_root"]).relative_to(HERE) / item["scene"] / item["crop"]
        rows.append(
            f'<figure><svg viewBox="0 0 {width} {height}" width="{width * 2.5:.0f}" height="{height * 2.5:.0f}">'
            f'<image href="{html.escape(str(src))}" width="{width}" height="{height}"/>{"".join(shapes)}</svg>'
            f'<figcaption>{html.escape(label)}</figcaption></figure>')
    (out / "examples.html").write_text(
        "<!doctype html><meta charset=utf-8><title>BIB-Evaluation Beispiele</title>"
        "<style>body{background:#111;color:#ddd;font:13px sans-serif}figure{display:inline-block;margin:6px}</style>"
        "<p>Grün: Ziel-BIB (GT) · Blau: BIB anderer Person (GT) · gestrichelt Gelb: Treffer Ziel · Violett: Treffer andere Person · "
        f"Rot: Fehltreffer (Score ≥ {SCORE_THRESHOLD}, IoU ≥ {IOU_LOOSE})</p>" + "".join(rows), encoding="utf-8")


def run(args: argparse.Namespace) -> int:
    if args.split == "test" and not args.testbook:
        raise SystemExit("test split only for a model fixed on dev; pass --testbook and record it in docs/BIB_EVALUATION.md")
    checkpoint = Path(args.checkpoint)
    out = OUT_ROOT / args.name / args.split
    out.mkdir(parents=True, exist_ok=True)
    items = load_set(args.split)
    pred_path = out / "predictions.json"
    from racevision.bib_localizer import RtDetrBibLocalizer

    localizer = RtDetrBibLocalizer(checkpoint, min_score=MIN_SCORE)
    weights = localizer.producer.weights_sha256
    producer = localizer.producer.to_dict()
    preds: dict = {}
    if pred_path.exists():
        cached = json.loads(pred_path.read_text(encoding="utf-8"))
        if cached.get("producer") == producer:
            preds = cached["predictions"]
    todo = [i for i in items if i["key"] not in preds]
    if todo:
        started = time.time()
        preds.update(infer(todo, localizer))
        pred_path.write_text(json.dumps({
            "producer": producer, "checkpoint": str(checkpoint), "checkpoint_sha256": weights, "min_score": MIN_SCORE,
            "split": args.split, "seconds_last_run": round(time.time() - started, 1), "predictions": preds,
        }, indent=1) + "\n", encoding="utf-8")
    metrics = {
        "name": args.name, "split": args.split, "producer": producer,
        "checkpoint": str(checkpoint), "checkpoint_sha256": weights,
        "ground_truth_sha256": {name: sha256(HERE / "annotation_sets" / name / "ground_truth.json")
                                for name in SETS[args.split]}, "code": git_head(),
        "iou_main": IOU_MAIN, "iou_loose": IOU_LOOSE, "fp_budget_per_image": FP_BUDGET,
        "operational_threshold": SCORE_THRESHOLD, "torso_zone": {"x": TORSO_X, "y": TORSO_Y},
        "all": evaluate(items, preds),
        "by_source": {s: evaluate([i for i in items if i["source"] == s], preds)
                      for s in sorted({i["source"] for i in items})},
        "by_set": {s: evaluate([i for i in items if i["set"] == s], preds) for s in SETS[args.split]},
    }
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    examples_html(items, preds, out)
    print(json.dumps(metrics, indent=1, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--split", choices=("dev", "test"), default="dev")
    parser.add_argument("--testbook", action="store_true", help="confirm this test evaluation is entered in the test book")
    return parser


if __name__ == "__main__":
    raise SystemExit(run(build_parser().parse_args()))
