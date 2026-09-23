#!/usr/bin/env python3
"""Architecture probe: can a pretrained OCR model find and read BIBs on our person crops?

Experiment only -- docTR is NOT a Race-Vision dependency. Run it from a separate
environment that has python-doctr installed (docs/OCR_PROBE_V1.md):

    <doctr-venv>/bin/python review/ocr_probe_doctr.py infer     # dev split only
    .venv/bin/python review/ocr_probe_doctr.py report            # no docTR needed

Conditions on holdout-v1-bibs dev (never test):

* e2e_<det>: docTR detection + recognition (parseq) on the whole person crop,
* oracle: recognition only, on the human BIB box (+15 % margin) -- the reading
  ceiling when localization is perfect,
* v1top: recognition on the highest-scoring feasibility_v1 box whose centre
  lies in the torso zone (any score) -- specialised localizer + generic reader.

Writes review/holdout_bib_eval/doctr_probe/dev/{raw.json,metrics.json}.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
sys.path.insert(0, str(HERE))

SET_DIR = HERE / "annotation_sets" / "holdout_v1_bibs"
OUT = HERE / "holdout_bib_eval" / "doctr_probe" / "dev"
V1_PREDICTIONS = HERE / "holdout_bib_eval" / "feasibility_v1" / "dev" / "predictions.json"
TRANSCRIPTIONS = SET_DIR / "transcriptions_dev_provisional.json"
DETECTORS = ("fast_base", "db_resnet50")
RECOGNIZER = "parseq"
MARGIN = 0.15
TORSO_X = (0.20, 0.80)
TORSO_Y = (0.15, 0.70)
NUMBER = re.compile(r"^\d{1,4}$")


def load_items() -> list[dict]:
    worklist = json.loads((SET_DIR / "worklist.json").read_text(encoding="utf-8"))
    truth = json.loads((SET_DIR / "ground_truth.json").read_text(encoding="utf-8"))["images"]
    items = []
    for item in worklist["images"]:
        if item["split"] != "dev":
            continue
        key = f"{item['scene']}/{item['crop']}"
        boxes = [{"box": [b["x1"], b["y1"], b["x2"], b["y2"]], "target": bool(b.get("target_track")),
                  "readable": b.get("readable")} for b in truth[key]["boxes"]]
        items.append({**item, "key": key, "gt": boxes})
    return items


def image_path(item: dict) -> Path:
    root = json.loads((SET_DIR / "worklist.json").read_text(encoding="utf-8"))["image_root"]
    return REPO_ROOT / root / item["scene"] / item["crop"]


def expand(box: list[float], width: int, height: int, margin: float) -> list[int]:
    x1, y1, x2, y2 = box
    dx, dy = (x2 - x1) * margin, (y2 - y1) * margin
    return [max(0, int(x1 - dx)), max(0, int(y1 - dy)), min(width, int(x2 + dx + 1)), min(height, int(y2 + dy + 1))]


def in_torso(box: list[float], width: float, height: float) -> bool:
    cx, cy = (box[0] + box[2]) / 2 / width, (box[1] + box[3]) / 2 / height
    return TORSO_X[0] <= cx <= TORSO_X[1] and TORSO_Y[0] <= cy <= TORSO_Y[1]


# ---------------------------------------------------------------- inference


def infer(_: argparse.Namespace) -> int:
    import doctr
    import numpy as np
    from doctr.models import ocr_predictor, recognition_predictor
    from PIL import Image

    items = load_items()
    v1 = json.loads(V1_PREDICTIONS.read_text(encoding="utf-8"))["predictions"]
    reader = recognition_predictor(RECOGNIZER, pretrained=True)
    raw: dict = {"doctr": doctr.__version__, "recognizer": RECOGNIZER, "margin": MARGIN,
                 "seconds": {}, "images": {i["key"]: {} for i in items}}

    for det in DETECTORS:
        model = ocr_predictor(det_arch=det, reco_arch=RECOGNIZER, pretrained=True)
        started = time.time()
        for item in items:
            pixels = np.array(Image.open(image_path(item)).convert("RGB"))
            height, width = pixels.shape[:2]
            words = []
            for block in model([pixels]).pages[0].blocks:
                for line in block.lines:
                    for word in line.words:
                        (x1, y1), (x2, y2) = word.geometry
                        words.append({"text": word.value, "conf": round(float(word.confidence), 3),
                                      "box": [round(x1 * width, 1), round(y1 * height, 1),
                                              round(x2 * width, 1), round(y2 * height, 1)]})
            raw["images"][item["key"]][f"e2e_{det}"] = words
        raw["seconds"][f"e2e_{det}"] = round(time.time() - started, 1)
        print(f"e2e_{det}: {raw['seconds'][f'e2e_{det}']} s", file=sys.stderr, flush=True)

    started = time.time()
    for item in items:
        image = Image.open(image_path(item)).convert("RGB")
        crops, owners = [], []
        for index, box in enumerate(item["gt"]):
            crops.append(np.array(image.crop(expand(box["box"], image.width, image.height, MARGIN))))
            owners.append(("oracle", index))
        torso = [p for p in v1[item["key"]] if in_torso(p["box"], image.width, image.height)]
        if torso:
            best = torso[0]  # predictions are sorted by score
            crops.append(np.array(image.crop(expand(best["box"], image.width, image.height, MARGIN))))
            owners.append(("v1top", best))
        readings = reader(crops) if crops else []
        record = raw["images"][item["key"]]
        record["oracle"] = [None] * len(item["gt"])
        for (kind, ref), (text, conf) in zip(owners, readings):
            reading = {"text": text, "conf": round(float(conf), 3)}
            if kind == "oracle":
                record["oracle"][ref] = reading
            else:
                record["v1top"] = {**reading, "box": ref["box"], "score": ref["score"]}
    raw["seconds"]["recognition_oracle_and_v1top"] = round(time.time() - started, 1)

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "raw.json").write_text(json.dumps(raw, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(raw["seconds"]), file=sys.stderr)
    return 0


# ---------------------------------------------------------------- report


def digits(text: str) -> str:
    return re.sub(r"\D", "", text)


def centre_in(box: list[float], region: list[float], margin: float = 0.1) -> bool:
    x1, y1, x2, y2 = region
    dx, dy = (x2 - x1) * margin, (y2 - y1) * margin
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return x1 - dx <= cx <= x2 + dx and y1 - dy <= cy <= y2 + dy


def report(_: argparse.Namespace) -> int:
    items = {i["key"]: i for i in load_items()}
    raw = json.loads((OUT / "raw.json").read_text(encoding="utf-8"))
    truth = json.loads(TRANSCRIPTIONS.read_text(encoding="utf-8"))
    numbers = {(b["key"], b["box_index"]): b for b in truth["boxes"]}
    metrics: dict = {"doctr": raw["doctr"], "seconds": raw["seconds"], "transcriptions_confirmed": truth["confirmed"],
                     "n_images": len(items)}

    # Reading of the readable target BIBs (with a provisional transcription).
    reading: dict = {}
    for condition in ["oracle", "v1top", *[f"e2e_{d}" for d in DETECTORS]]:
        rows = []
        for (key, index), label in sorted(numbers.items(), key=lambda kv: kv[1]["image"]):
            item, record = items[key], raw["images"][key]
            box = item["gt"][index]["box"]
            if condition == "oracle":
                got = record["oracle"][index]
                text = got["text"] if got else ""
            elif condition == "v1top":
                got = record.get("v1top")
                text = got["text"] if got and centre_in(got["box"], box) else ""
            else:
                inside = [w for w in record[condition] if centre_in(w["box"], box)]
                text = " ".join(w["text"] for w in sorted(inside, key=lambda w: w["box"][0]))
            rows.append({"image": label["image"], "truth": label["number"], "uncertain": label["uncertain"],
                         "read": text, "correct": digits(text) == label["number"]})
        reading[condition] = {"correct": sum(r["correct"] for r in rows), "n": len(rows),
                              "correct_certain": sum(r["correct"] for r in rows if not r["uncertain"]),
                              "n_certain": sum(not r["uncertain"] for r in rows), "rows": rows}
    metrics["reading_readable_targets"] = reading

    # docTR detection as a localizer, and everything else it reads.
    for det in DETECTORS:
        condition = f"e2e_{det}"
        found = Counter()
        total = Counter()
        where = Counter()
        numeric_elsewhere_torso = 0
        images_with_foreign_number_in_torso = 0
        examples = defaultdict(list)
        for key, item in items.items():
            words = raw["images"][key][condition]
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
                numeric = bool(NUMBER.match(word["text"]))
                if owner is not None:
                    place = "target_bib" if owner["target"] else "other_bib"
                else:
                    place = "outside_bib"
                where[f"{place}/{'number' if numeric else 'text'}"] += 1
                if place != "target_bib" and numeric and in_torso(word["box"], width, height):
                    numeric_elsewhere_torso += 1
                    foreign = True
                if place == "outside_bib" and word["conf"] >= 0.5 and len(examples[place]) < 400:
                    examples[place].append(f"#{item['order'] + 1}:{word['text']}")
            images_with_foreign_number_in_torso += foreign
        metrics[condition] = {
            "bib_found_by_detection": {k: {"k": found[k], "n": total[k]} for k in sorted(total)},
            "words_by_place": dict(sorted(where.items())),
            "numbers_in_torso_not_on_target_bib": numeric_elsewhere_torso,
            "images_with_such_a_number": images_with_foreign_number_in_torso,
            "outside_bib_words_conf_ge_0.5": examples["outside_bib"],
        }

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in metrics.items() if k != "reading_readable_targets"}, indent=1, ensure_ascii=False))
    for condition, block in reading.items():
        print(condition, f"{block['correct']}/{block['n']}", f"certain {block['correct_certain']}/{block['n_certain']}",
              [(r["image"], r["truth"], r["read"]) for r in block["rows"]])
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("infer", "report"))
    args = parser.parse_args()
    return infer(args) if args.step == "infer" else report(args)


if __name__ == "__main__":
    raise SystemExit(main())
