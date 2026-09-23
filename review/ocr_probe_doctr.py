#!/usr/bin/env python3
"""Architecture probe: can a pretrained OCR model find and read BIBs on our person crops?

Experiment only -- docTR is NOT a Race-Vision dependency. Run it from a separate
environment that has python-doctr installed (docs/OCR_PROBE_V1.md):

    <doctr-venv>/bin/python review/ocr_probe_doctr.py infer     # dev only
    .venv/bin/python review/ocr_probe_doctr.py report            # no docTR needed

Dev is holdout-v1-bibs dev plus holdout-v1-bibs-dev2 (never test). Conditions:

* e2e: docTR detection (db_resnet50) + recognition (parseq) on the whole person crop,
* oracle: recognition only, on the human BIB box (+15 % margin) -- the reading
  ceiling when localization is perfect,
* v1top: recognition on the highest-scoring feasibility_v1 box whose centre
  lies in the torso zone (any score) -- specialised localizer + generic reader.

Every reading is done twice: with the full parseq alphabet (``text``) and
with a digit mask on the output layer, so decoding can only produce digits or
end-of-word (``digits``). The first version of this probe (holdout-v1-bibs dev
only, also fast_base) is kept in doctr_probe/dev/ (commit 388664b).

Writes review/holdout_bib_eval/doctr_probe/dev_all/{raw.json,metrics.json};
infer only computes images missing from raw.json.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent

SETS = ("holdout_v1_bibs", "holdout_v1_bibs_dev2")
OUT = HERE / "holdout_bib_eval" / "doctr_probe" / "dev_all"
V1_PREDICTIONS = HERE / "holdout_bib_eval" / "feasibility_v1" / "dev" / "predictions.json"
TRANSCRIPTIONS = HERE / "annotation_sets" / "holdout_v1_bibs" / "transcriptions_dev.json"
DETECTOR = "db_resnet50"
RECOGNIZER = "parseq"
MARGIN = 0.15
TORSO_X = (0.20, 0.80)
TORSO_Y = (0.15, 0.70)
NUMBER = re.compile(r"^\d{1,4}$")


def load_items() -> list[dict]:
    """Dev images of both sets with their boxes; readable target boxes carry the number."""
    transcribed = {(b["key"], b["box_index"]): b["number"]
                   for b in json.loads(TRANSCRIPTIONS.read_text(encoding="utf-8"))["boxes"]}
    items = []
    for name in SETS:
        folder = HERE / "annotation_sets" / name
        worklist = json.loads((folder / "worklist.json").read_text(encoding="utf-8"))
        truth = json.loads((folder / "ground_truth.json").read_text(encoding="utf-8"))["images"]
        for item in worklist["images"]:
            if item["split"] != "dev":
                continue
            key = f"{item['scene']}/{item['crop']}"
            boxes = []
            for index, b in enumerate(truth[key]["boxes"]):
                number = b.get("number") or transcribed.get((key, index))
                boxes.append({"box": [b["x1"], b["y1"], b["x2"], b["y2"]], "target": bool(b.get("target_track")),
                              "readable": b.get("readable"), "number": number})
            items.append({**item, "key": key, "set": name, "image_root": worklist["image_root"], "gt": boxes})
    return items


def image_path(item: dict) -> Path:
    return REPO_ROOT / item["image_root"] / item["scene"] / item["crop"]


def expand(box: list[float], width: int, height: int, margin: float) -> list[int]:
    x1, y1, x2, y2 = box
    dx, dy = (x2 - x1) * margin, (y2 - y1) * margin
    return [max(0, int(x1 - dx)), max(0, int(y1 - dy)), min(width, int(x2 + dx + 1)), min(height, int(y2 + dy + 1))]


def in_torso(box: list[float], width: float, height: float) -> bool:
    cx, cy = (box[0] + box[2]) / 2 / width, (box[1] + box[3]) / 2 / height
    return TORSO_X[0] <= cx <= TORSO_X[1] and TORSO_Y[0] <= cy <= TORSO_Y[1]


# ---------------------------------------------------------------- inference


def digit_reader(recognition_predictor):
    """A parseq predictor whose output layer can only emit digits or end-of-word."""
    import torch

    predictor = recognition_predictor(RECOGNIZER, pretrained=True)
    model = predictor.model
    allowed = torch.zeros(len(model.vocab) + 1, dtype=torch.bool)
    for index, char in enumerate(model.vocab):
        allowed[index] = char.isdigit()
    allowed[len(model.vocab)] = True  # end of word

    class MaskedHead(torch.nn.Module):
        def __init__(self, head):
            super().__init__()
            self.head = head

        def forward(self, x):
            logits = self.head(x)
            return logits.masked_fill(~allowed.to(logits.device), float("-inf"))

    model.head = MaskedHead(model.head)
    return predictor


def infer(_: argparse.Namespace) -> int:
    import doctr
    import numpy as np
    from doctr.models import ocr_predictor, recognition_predictor
    from PIL import Image

    items = load_items()
    v1 = json.loads(V1_PREDICTIONS.read_text(encoding="utf-8"))["predictions"]
    raw_path = OUT / "raw.json"
    raw = json.loads(raw_path.read_text(encoding="utf-8")) if raw_path.exists() else {
        "doctr": doctr.__version__, "detector": DETECTOR, "recognizer": RECOGNIZER, "margin": MARGIN, "images": {}}
    todo = [i for i in items if i["key"] not in raw["images"]]
    print(f"{len(todo)} of {len(items)} images to process", file=sys.stderr, flush=True)
    if not todo:
        return 0
    ocr = ocr_predictor(det_arch=DETECTOR, reco_arch=RECOGNIZER, pretrained=True)
    reader = recognition_predictor(RECOGNIZER, pretrained=True)
    digits_only = digit_reader(recognition_predictor)

    def read_both(crops):
        if not crops:
            return []
        return [({"text": t, "conf": round(float(c), 3)}, {"text": d, "conf": round(float(dc), 3)})
                for (t, c), (d, dc) in zip(reader(crops), digits_only(crops))]

    started = time.time()
    for number, item in enumerate(todo, start=1):
        image = Image.open(image_path(item)).convert("RGB")
        pixels = np.array(image)
        record: dict = {}

        words, word_crops = [], []
        for block in ocr([pixels]).pages[0].blocks:
            for line in block.lines:
                for word in line.words:
                    (x1, y1), (x2, y2) = word.geometry
                    box = [x1 * image.width, y1 * image.height, x2 * image.width, y2 * image.height]
                    words.append({"text": word.value, "conf": round(float(word.confidence), 3),
                                  "box": [round(v, 1) for v in box]})
                    word_crops.append(np.array(image.crop([int(box[0]), int(box[1]),
                                                           int(box[2] + 1), int(box[3] + 1)])))
        for word, (_, digit) in zip(words, read_both(word_crops)):
            word["digits"] = digit["text"]
        record["e2e"] = words

        oracle = read_both([np.array(image.crop(expand(b["box"], image.width, image.height, MARGIN)))
                            for b in item["gt"]])
        record["oracle"] = [{"text": t["text"], "conf": t["conf"], "digits": d["text"]} for t, d in oracle]

        torso = [p for p in v1[item["key"]] if in_torso(p["box"], image.width, image.height)]
        if torso:
            best = torso[0]  # predictions are sorted by score
            (text, digit), = read_both([np.array(image.crop(expand(best["box"], image.width, image.height, MARGIN)))])
            record["v1top"] = {"text": text["text"], "conf": text["conf"], "digits": digit["text"],
                               "box": best["box"], "score": best["score"]}
        raw["images"][item["key"]] = record
        if number % 50 == 0:
            print(f"  {number}/{len(todo)} ({time.time() - started:.0f} s)", file=sys.stderr, flush=True)
    raw.setdefault("seconds", []).append({"images": len(todo), "seconds": round(time.time() - started, 1)})

    OUT.mkdir(parents=True, exist_ok=True)
    raw_path.write_text(json.dumps(raw, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


# ---------------------------------------------------------------- report


def digits(text: str) -> str:
    return re.sub(r"\D", "", text)


def centre_in(box: list[float], region: list[float], margin: float = 0.1) -> bool:
    x1, y1, x2, y2 = region
    dx, dy = (x2 - x1) * margin, (y2 - y1) * margin
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return x1 - dx <= cx <= x2 + dx and y1 - dy <= cy <= y2 + dy


def reading_on_box(record: dict, index: int, box: list[float], condition: str, field: str) -> str:
    if condition == "oracle":
        return record["oracle"][index][field]
    if condition == "v1top":
        got = record.get("v1top")
        return got[field] if got and centre_in(got["box"], box) else ""
    inside = sorted((w for w in record["e2e"] if centre_in(w["box"], box)), key=lambda w: w["box"][0])
    return "".join(digits(w[field]) for w in inside)


def report(_: argparse.Namespace) -> int:
    items = {i["key"]: i for i in load_items()}
    raw = json.loads((OUT / "raw.json").read_text(encoding="utf-8"))
    missing = [k for k in items if k not in raw["images"]]
    if missing:
        raise SystemExit(f"{len(missing)} images without docTR output -- run infer first")
    metrics: dict = {"doctr": raw["doctr"], "detector": DETECTOR, "recognizer": RECOGNIZER,
                     "seconds": raw.get("seconds"), "n_images": len(items)}

    targets = [(key, index, box) for key, item in items.items() for index, box in enumerate(item["gt"])
               if box["target"] and box["readable"] and box["number"]]
    reading: dict = {}
    for condition in ("oracle", "v1top", "e2e"):
        for field in ("text", "digits"):
            rows = []
            for key, index, box in targets:
                read = reading_on_box(raw["images"][key], index, box["box"], condition, field)
                rows.append({"image": f"{items[key]['set']}#{items[key]['order'] + 1}", "source": items[key]["source"],
                             "bib_height": round(box["box"][3] - box["box"][1], 1), "truth": box["number"],
                             "read": read, "correct": digits(read) in box["number"].split("/")})
            by_source = Counter(r["source"] for r in rows)
            reading[f"{condition}/{field}"] = {
                "correct": sum(r["correct"] for r in rows), "n": len(rows),
                "by_source": {s: {"correct": sum(r["correct"] for r in rows if r["source"] == s), "n": n}
                              for s, n in sorted(by_source.items())},
                "by_height": {label: {"correct": sum(r["correct"] for r in rows if low <= r["bib_height"] < high),
                                      "n": sum(low <= r["bib_height"] < high for r in rows)}
                              for low, high, label in ((0, 20, "<20 px"), (20, 25, "20-25 px"), (25, 999, ">=25 px"))},
                "rows": rows}
    metrics["reading_readable_targets"] = reading

    found, total, where = Counter(), Counter(), Counter()
    foreign_numbers = foreign_images = 0
    for key, item in items.items():
        words = raw["images"][key]["e2e"]
        width = item["crop_bbox"][2] - item["crop_bbox"][0]
        height = item["crop_bbox"][3] - item["crop_bbox"][1]
        for box in item["gt"]:
            kind = "target_readable" if box["target"] and box["readable"] else \
                   "target_unreadable" if box["target"] else "other_person"
            total[kind] += 1
            found[kind] += any(centre_in(w["box"], box["box"]) for w in words)
        foreign = False
        for word in words:
            owner = next((b for b in item["gt"] if centre_in(word["box"], b["box"])), None)
            place = "outside_bib" if owner is None else "target_bib" if owner["target"] else "other_bib"
            numeric = bool(NUMBER.match(word["text"]))
            where[f"{place}/{'number' if numeric else 'text'}"] += 1
            if place != "target_bib" and numeric and in_torso(word["box"], width, height):
                foreign_numbers += 1
                foreign = True
        foreign_images += foreign
    metrics["e2e_detection"] = {"bib_found": {k: {"k": found[k], "n": total[k]} for k in sorted(total)},
                                "words_by_place": dict(sorted(where.items())),
                                "numbers_in_torso_not_on_target_bib": foreign_numbers,
                                "images_with_such_a_number": foreign_images}

    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for name, block in reading.items():
        print(f"{name:14s} {block['correct']:3d}/{block['n']}  by source {block['by_source']}  by height {block['by_height']}")
    print(json.dumps(metrics["e2e_detection"], ensure_ascii=False))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("infer", "report"))
    args = parser.parse_args()
    return infer(args) if args.step == "infer" else report(args)


if __name__ == "__main__":
    raise SystemExit(main())
