#!/usr/bin/env python3
"""Track decision v1: one start number per track from docTR readings (docs/TRACK_DECISION_V1.md).

    .venv/bin/python review/track_decision_probe.py

Dev only; reads the docTR probe output and feasibility_v1 predictions, needs
neither docTR nor a model. Writes review/holdout_bib_eval/track_decision_v1/dev/metrics.json.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from bib_eval import iou_xyxy  # noqa: E402
from ocr_probe_doctr import OUT as DOCTR_OUT, V1_PREDICTIONS, load_items  # noqa: E402

OUT = HERE / "holdout_bib_eval" / "track_decision_v1" / "dev"
NUMBER = re.compile(r"^\d{1,4}$")
MIN_CONF = 0.5
PERSON_TORSO_X = (0.15, 0.85)
PERSON_TORSO_Y = (0.15, 0.70)
STATIC_IOU = 0.5
STATIC_TRACKS = 3
V1_MIN_SCORE = 0.05
FILTERS = ("F0", "F1", "F2", "F3")
SUPPORT = {"S1": 1, "S2": 2}


def centre(box: list[float]) -> tuple[float, float]:
    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2


def inside(point: tuple[float, float], box: list[float]) -> bool:
    return box[0] <= point[0] <= box[2] and box[1] <= point[1] <= box[3]


def in_person_torso(word_box: list[float], person: list[float]) -> bool:
    x, y = centre(word_box)
    width, height = person[2] - person[0], person[3] - person[1]
    rx, ry = (x - person[0]) / width, (y - person[1]) / height
    return PERSON_TORSO_X[0] <= rx <= PERSON_TORSO_X[1] and PERSON_TORSO_Y[0] <= ry <= PERSON_TORSO_Y[1]


def to_frame(box: list[float], crop_bbox: list[float]) -> list[float]:
    return [box[0] + crop_bbox[0], box[1] + crop_bbox[1], box[2] + crop_bbox[0], box[3] + crop_bbox[1]]


def static_text(items: list[dict], words: dict[str, list[dict]]) -> set[tuple[str, int]]:
    """(image key, word index) of words that recur at the same frame position in other tracks."""
    by_scene: dict[str, list[tuple[str, int, int, list[float]]]] = defaultdict(list)
    for item in items:
        for index, word in enumerate(words[item["key"]]):
            by_scene[item["scene"]].append((item["key"], index, item["track_id"], to_frame(word["box"], item["crop_bbox"])))
    flagged = set()
    for entries in by_scene.values():
        for key, index, track, box in entries:
            others = {t for _, _, t, other in entries if t != track and iou_xyxy(box, other) >= STATIC_IOU}
            if len(others) >= STATIC_TRACKS:
                flagged.add((key, index))
    return flagged


def candidates(item: dict, words: list[dict], static: set, v1: list[dict], level: str) -> list[dict]:
    """Numeric readings of one image that pass the filter level."""
    kept = []
    for index, word in enumerate(words):
        if not NUMBER.match(word["text"]) or word["conf"] < MIN_CONF:
            continue
        if level >= "F1" and not in_person_torso(word["box"], item["person_in_crop"]):
            continue
        if level >= "F2" and (item["key"], index) in static:
            continue
        if level >= "F3" and not any(p["score"] >= V1_MIN_SCORE and inside(centre(word["box"]), p["box"]) for p in v1):
            continue
        kept.append(word)
    return kept


def decide(frames: list[list[dict]], min_frames: int) -> str | None:
    """Number with the highest summed confidence; None when open or tied."""
    total: dict[str, float] = defaultdict(float)
    seen: dict[str, int] = Counter()
    for frame in frames:
        for number in {w["text"] for w in frame}:
            seen[number] += 1
        for word in frame:
            total[word["text"]] += word["conf"]
    ranked = sorted(((score, number) for number, score in total.items() if seen[number] >= min_frames), reverse=True)
    if not ranked or (len(ranked) > 1 and ranked[0][0] == ranked[1][0]):
        return None
    return ranked[0][1]


def truth_of(frames: list[dict]) -> dict:
    """Human numbers of a track; a conflict is when no number fits every reading."""
    readings, visible = [], False
    for item in frames:
        for box in item["gt"]:
            if box["target"]:
                visible = True
                if box["readable"] and box["number"]:
                    readings.append(set(box["number"].split("/")))
    numbers = set().union(*readings) if readings else set()
    conflict = bool(readings) and not set.intersection(*readings)
    return {"numbers": numbers, "target_visible": visible, "conflict": conflict}


def main() -> int:
    items = load_items()
    words = {k: v["e2e"] for k, v in json.loads((DOCTR_OUT / "raw.json").read_text(encoding="utf-8"))["images"].items()}
    v1 = json.loads(V1_PREDICTIONS.read_text(encoding="utf-8"))["predictions"]
    static = static_text(items, words)
    tracks: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for item in items:
        tracks[(item["scene"], item["track_id"])].append(item)

    metrics: dict = {"tracks": len(tracks), "static_words": len(static), "variants": {}}
    for level in FILTERS:
        for name, min_frames in SUPPORT.items():
            rows = []
            for (scene, track_id), frames in sorted(tracks.items()):
                truth = truth_of(frames)
                decision = decide([candidates(f, words[f["key"]], static, v1[f["key"]], level) for f in frames], min_frames)
                if truth["numbers"]:
                    outcome = "open" if decision is None else "correct" if decision in truth["numbers"] else "wrong"
                    kind = "checkable_conflict" if truth["conflict"] else "checkable"
                else:
                    outcome = "open" if decision is None else "number"
                    kind = "unreadable_target" if truth["target_visible"] else "no_target_bib"
                rows.append({"scene": scene, "track_id": track_id, "source": frames[0]["source"], "kind": kind,
                             "truth": sorted(truth["numbers"]), "decision": decision, "outcome": outcome})
            summary: dict = {}
            for source in ("all", *sorted({r["source"] for r in rows})):
                subset = [r for r in rows if source == "all" or r["source"] == source]
                summary[source] = {kind: dict(Counter(r["outcome"] for r in subset if r["kind"].startswith(kind)))
                                   for kind in ("checkable", "unreadable_target", "no_target_bib")}
            metrics["variants"][f"{level}/{name}"] = {"summary": summary,
                                                      "wrong": [r for r in rows if r["outcome"] == "wrong"],
                                                      "no_target_numbers": [r for r in rows if r["kind"] == "no_target_bib"
                                                                            and r["outcome"] == "number"]}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"tracks {metrics['tracks']}, static words {metrics['static_words']}")
    for variant, block in metrics["variants"].items():
        s = block["summary"]["all"]
        print(f"{variant:6s} checkable {s['checkable']}  unreadable {s['unreadable_target']}  no-BIB {s['no_target_bib']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
