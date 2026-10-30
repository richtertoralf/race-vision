#!/usr/bin/env python3
"""Finalisiert den BIB-Box-Ground-Truth-Datensatz fuer das Detector-Training.

    python3 review/bib_dataset.py

Liest ausschliesslich, ohne etwas an ihnen zu aendern:

* ``review/annotation_worklist.json`` -- die Arbeitsliste,
* ``review/bib_box_ground_truth.json`` -- die menschliche Annotation,
* die Crop-Bilder selbst unter ``--m3a`` (fuer Hash-Pruefung und Bildmasse).

Beide Eingabedateien bleiben das unveraenderte Protokoll der manuellen
Arbeit. Erzeugt wird ausschliesslich abgeleitetes Material:

* ``review/annotation_split_v1.json`` -- Machbarkeitssplit (ueberschrieben;
  die bisherige Fassung stammte aus der Zeit vor Abschluss der Annotation),
* ``review/bib_coco/{train,val,test}.json`` -- COCO-Trainingsformat fuer
  ``PekingU/rtdetr_v2_r18vd``, eine Klasse ``bib``.

Kanonische Duplikat-Aufloesung
-------------------------------

Drei Bildpaare in der Arbeitsliste sind byte-identische Crops zweier
verschiedener Szenen-Identitaeten desselben Quellvideos (eine "benannte"
Szene und der zugehoerige "full"-Lauf bekommen unabhaengige Track-Kennungen
fuer denselben realen Zeitpunkt). Das ist derselbe Fall, den
``annotation_worklist.py`` fuer sieben andere Paare bereits automatisch
zusammenfuehrt -- dort mit derselben Regel: die "benannte" Seite bleibt,
die "full"-Seite wird fallengelassen und als ``merged_duplicates``
vermerkt. Diese drei Paare sind nur deshalb noch getrennt in der
Arbeitsliste, weil sie vor der letzten Verfeinerung dieser Dedup-Logik
ausgewaehlt wurden; diese Funktion wendet dieselbe Regel nachtraeglich an.

Wenn die fallengelassene Seite eines Paares noch ein weiteres, nicht
dupliziertes Bild desselben Tracks beisteuert (hier: Track 1962), bleibt
dieses Bild im Datensatz, aber sein Track wird fuer den Split mit dem Track
der behaltenen Seite verschmolzen -- sonst wuerden zwei Aufnahmen praktisch
derselben realen Spur zu unterschiedlichen Zeitpunkten auf verschiedene
Splits verteilt, das reale Leakage-Risiko, das diese Session beheben soll.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_M3A = Path(os.environ.get("RACE_VISION_DATA", Path.home() / "race-vision-data")) / "bib-dataset-v1"
CATEGORY_ID = 1
CATEGORY_NAME = "bib"


def image_key(scene: str, crop: str) -> str:
    return f"{scene}/{crop}"


def load_data(review_dir: Path) -> tuple[list[dict], dict[str, dict]]:
    worklist = json.loads((review_dir / "annotation_worklist.json").read_text(encoding="utf-8"))["images"]
    gt = json.loads((review_dir / "bib_box_ground_truth.json").read_text(encoding="utf-8"))["images"]
    return worklist, gt


def validate(worklist: list[dict], gt: dict[str, dict], m3a_root: Path) -> list[str]:
    errors: list[str] = []
    worklist_keys: set[str] = set()
    for img in worklist:
        key = image_key(img["scene"], img["crop"])
        worklist_keys.add(key)
        entry = gt.get(key)
        if entry is None:
            errors.append(f"offen (nicht annotiert): {key}")
            continue
        if entry["state"] not in ("boxes", "no_bib_visible", "unclear"):
            errors.append(f"unbekannter state bei {key}: {entry['state']}")
            continue
        if entry["state"] == "boxes" and not entry["boxes"]:
            errors.append(f"state=boxes ohne Boxen bei {key}")
        if entry["state"] != "boxes" and entry["boxes"]:
            errors.append(f"state={entry['state']} aber Boxen vorhanden bei {key}")

        path = m3a_root / img["scene"] / img["crop"]
        if not path.is_file():
            errors.append(f"Bilddatei fehlt: {key}")
            continue
        from PIL import Image
        with Image.open(path) as im:
            w, h = im.size
        for b in entry["boxes"]:
            if b["x2"] <= b["x1"] or b["y2"] <= b["y1"]:
                errors.append(f"Box ohne Flaeche bei {key}: {b}")
            if b["x1"] < 0 or b["y1"] < 0 or b["x2"] > w or b["y2"] > h:
                errors.append(f"Box ausserhalb des Bildes ({w}x{h}) bei {key}: {b}")

    for key in gt:
        if key not in worklist_keys:
            errors.append(f"GT-Eintrag ohne Arbeitslisteneintrag: {key}")
    return errors


def hash_images(worklist: list[dict], m3a_root: Path) -> dict[str, list[str]]:
    by_hash: dict[str, list[str]] = defaultdict(list)
    for img in worklist:
        key = image_key(img["scene"], img["crop"])
        path = m3a_root / img["scene"] / img["crop"]
        by_hash[hashlib.sha256(path.read_bytes()).hexdigest()].append(key)
    return by_hash


def resolve_duplicates(
    worklist: list[dict], by_hash: dict[str, list[str]]
) -> tuple[dict[str, str], dict[str, list[dict]]]:
    """Liefert (dropped_key -> kept_key, kept_key -> Liste verworfener Provenienz)."""
    key_to_img = {image_key(i["scene"], i["crop"]): i for i in worklist}
    drop_to_keep: dict[str, str] = {}
    merge_notes: dict[str, list[dict]] = defaultdict(list)
    for keys in by_hash.values():
        if len(keys) < 2:
            continue
        named = [k for k in keys if not key_to_img[k]["scene"].startswith("m2.1-full")]
        keep = named[0] if named else keys[0]
        for k in keys:
            if k == keep:
                continue
            drop_to_keep[k] = keep
            dropped_img = key_to_img[k]
            merge_notes[keep].append({
                "scene": dropped_img["scene"], "track_id": dropped_img["track_id"], "crop": dropped_img["crop"],
            })
    return drop_to_keep, merge_notes


def track_groups(worklist: list[dict], drop_to_keep: dict[str, str]) -> dict[tuple, tuple]:
    """(scene, track_id) -> Gruppen-Schluessel; verschmilzt Tracks, die ueber
    eine Bild-Duplikat-Kante verbunden sind."""
    key_to_img = {image_key(i["scene"], i["crop"]): i for i in worklist}
    parent: dict[tuple, tuple] = {}

    def find(x: tuple) -> tuple:
        parent.setdefault(x, x)
        while parent[x] != x:
            x = parent[x]
        return x

    def union(a: tuple, b: tuple) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    def track_of(key: str) -> tuple:
        img = key_to_img[key]
        return (img["scene"], img["track_id"])

    for img in worklist:
        find(track_of(image_key(img["scene"], img["crop"])))
    for dropped, kept in drop_to_keep.items():
        union(track_of(dropped), track_of(kept))

    return {t: find(t) for t in parent}


def build_final_images(
    worklist: list[dict], gt: dict[str, dict], drop_to_keep: dict[str, str], merge_notes: dict[str, list[dict]]
) -> list[dict]:
    final = []
    for img in worklist:
        key = image_key(img["scene"], img["crop"])
        if key in drop_to_keep:
            continue
        entry = gt[key]
        if entry["state"] == "unclear":
            continue
        record = {**img, "key": key, "gt": entry}
        if key in merge_notes:
            record["merged_duplicates"] = merge_notes[key]
        final.append(record)
    return final


def assign_splits(
    final_images: list[dict], group_of: dict[tuple, tuple], seed: int,
    ratios: tuple[float, float, float] = (0.70, 0.15, 0.15),
) -> dict[tuple, str]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for img in final_images:
        g = group_of[(img["scene"], img["track_id"])]
        groups[g].append(img)

    rng = random.Random(seed)
    group_items = list(groups.items())
    rng.shuffle(group_items)
    group_items.sort(key=lambda kv: -len(kv[1]))

    total = len(final_images)
    names = ("train", "val", "test")
    targets = {n: r * total for n, r in zip(names, ratios)}
    counts = {n: 0 for n in names}
    assign: dict[tuple, str] = {}

    for g, imgs in group_items:
        chosen = max(names, key=lambda n: targets[n] - counts[n])
        assign[g] = chosen
        counts[chosen] += len(imgs)

    def has_state(split: str, state: str) -> bool:
        return any(img["gt"]["state"] == state for g, s in assign.items() if s == split for img in groups[g])

    # Zustandsvielfalt sicherstellen: falls ein Split kein no_bib_visible-Bild
    # hat, die kleinste Gruppe mit einem negativen Bild aus dem groessten
    # anderen Split dorthin verschieben (deterministisch, keine Zufallswahl).
    for split in names:
        if has_state(split, "no_bib_visible"):
            continue
        candidates = [
            (g, s) for g, s in assign.items() if s != split
            and any(img["gt"]["state"] == "no_bib_visible" for img in groups[g])
        ]
        if not candidates:
            continue
        candidates.sort(key=lambda gs: (-counts[gs[1]], len(groups[gs[0]])))
        g, _ = candidates[0]
        assign[g] = split
        counts[split] += len(groups[g])
        counts[_] -= len(groups[g])

    return assign


def write_split_file(path: Path, final_images: list[dict], assign: dict[tuple, str], group_of: dict[tuple, tuple]) -> dict[str, list[str]]:
    split_keys: dict[str, list[str]] = {"train": [], "val": [], "test": []}
    for img in final_images:
        g = group_of[(img["scene"], img["track_id"])]
        split_keys[assign[g]].append(img["key"])
    for keys in split_keys.values():
        keys.sort()
    path.write_text(json.dumps(split_keys, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return split_keys


def to_coco(images: list[dict], m3a_root: Path) -> dict:
    from PIL import Image

    coco_images = []
    coco_annotations = []
    ann_id = 1
    for img_id, img in enumerate(images, start=1):
        path = m3a_root / img["scene"] / img["crop"]
        with Image.open(path) as im:
            width, height = im.size
        entry = {
            "id": img_id,
            "file_name": img["key"],
            "width": width,
            "height": height,
            "scene": img["scene"],
            "track_id": img["track_id"],
            "timestamp": img["timestamp"],
            "frame": img.get("frame"),
            "video": img.get("video"),
            "sport": img.get("sport"),
            "crop_pool": img.get("crop_pool"),
        }
        if img.get("merged_duplicates"):
            entry["merged_duplicates"] = img["merged_duplicates"]
        coco_images.append(entry)

        if img["gt"]["state"] == "boxes":
            for box in img["gt"]["boxes"]:
                x1, y1, x2, y2 = box["x1"], box["y1"], box["x2"], box["y2"]
                w, h = x2 - x1, y2 - y1
                coco_annotations.append({
                    "id": ann_id,
                    "image_id": img_id,
                    "category_id": CATEGORY_ID,
                    "bbox": [round(x1, 1), round(y1, 1), round(w, 1), round(h, 1)],
                    "area": round(w * h, 1),
                    "iscrowd": 0,
                })
                ann_id += 1

    return {
        "images": coco_images,
        "annotations": coco_annotations,
        "categories": [{"id": CATEGORY_ID, "name": CATEGORY_NAME, "supercategory": "none"}],
    }


def summarize(name: str, images: list[dict]) -> dict:
    positive = sum(1 for i in images if i["gt"]["state"] == "boxes")
    negative = sum(1 for i in images if i["gt"]["state"] == "no_bib_visible")
    boxes = sum(len(i["gt"]["boxes"]) for i in images if i["gt"]["state"] == "boxes")
    return {"split": name, "images": len(images), "positive": positive, "negative": negative, "boxes": boxes}


def run(args: argparse.Namespace) -> int:
    review_dir = Path(args.review_dir)
    m3a_root = Path(args.m3a)

    worklist, gt = load_data(review_dir)

    print("== Validierung ==", file=sys.stderr)
    errors = validate(worklist, gt, m3a_root)
    if errors:
        for e in errors:
            print(f"  FEHLER: {e}", file=sys.stderr)
        print(f"{len(errors)} Fehler -- abgebrochen.", file=sys.stderr)
        return 1
    print(f"  {len(worklist)} Arbeitslisteneintraege, {len(gt)} GT-Eintraege, keine Fehler.", file=sys.stderr)

    print("== Duplikat-Erkennung (SHA-256 ueber alle Crop-Dateien) ==", file=sys.stderr)
    by_hash = hash_images(worklist, m3a_root)
    dup_groups = {h: ks for h, ks in by_hash.items() if len(ks) > 1}
    for h, ks in dup_groups.items():
        print(f"  Duplikatgruppe: {ks}", file=sys.stderr)
    drop_to_keep, merge_notes = resolve_duplicates(worklist, by_hash)
    print(f"  {len(dup_groups)} Duplikatgruppen, {len(drop_to_keep)} Bilder verworfen (kanonisch aufgeloest).",
          file=sys.stderr)

    group_of = track_groups(worklist, drop_to_keep)
    final_images = build_final_images(worklist, gt, drop_to_keep, merge_notes)
    n_unclear = sum(1 for e in gt.values() if e["state"] == "unclear")
    print(f"== Finaler Datensatz: {len(final_images)} Bilder "
          f"({len(worklist)} Arbeitsliste - {len(drop_to_keep)} Duplikate - {n_unclear} unclear) ==",
          file=sys.stderr)

    print("== Split ==", file=sys.stderr)
    assign = assign_splits(final_images, group_of, seed=args.seed)
    split_path = review_dir / "annotation_split_v1.json"
    split_keys = write_split_file(split_path, final_images, assign, group_of)
    by_key = {img["key"]: img for img in final_images}
    for name in ("train", "val", "test"):
        stats = summarize(name, [by_key[k] for k in split_keys[name]])
        print(f"  {stats}", file=sys.stderr)
    print(f"  geschrieben: {split_path}", file=sys.stderr)

    # Kreuzkontrolle: keine Hash-Duplikate ueber Splits, kein Track in
    # mehreren Splits.
    hash_of_key = {k: h for h, ks in by_hash.items() for k in ks}
    for h, ks in by_hash.items():
        kept = [k for k in ks if k not in drop_to_keep]
        splits_seen = {assign[group_of[(by_key[k]["scene"], by_key[k]["track_id"])]] for k in kept if k in by_key}
        assert len(splits_seen) <= 1, f"Hash-Duplikat ueber Splits verteilt: {ks}"
    track_to_split: dict[tuple, str] = {}
    for img in final_images:
        t = (img["scene"], img["track_id"])
        s = assign[group_of[t]]
        if t in track_to_split:
            assert track_to_split[t] == s, f"Track {t} in mehreren Splits"
        track_to_split[t] = s
    for name in ("train", "val", "test"):
        imgs = [by_key[k] for k in split_keys[name]]
        assert any(i["gt"]["state"] == "boxes" for i in imgs), f"Split {name} ohne positive Bilder"
        assert any(i["gt"]["state"] == "no_bib_visible" for i in imgs), f"Split {name} ohne no_bib_visible-Bilder"
    print("  Kreuzkontrolle bestanden: 0 Hash-Duplikate ueber Splits, 0 Tracks in mehreren Splits, "
          "alle Splits enthalten positive und no_bib_visible-Bilder.", file=sys.stderr)

    print("== COCO-Export ==", file=sys.stderr)
    coco_dir = review_dir / "bib_coco"
    coco_dir.mkdir(parents=True, exist_ok=True)
    for name in ("train", "val", "test"):
        imgs = [by_key[k] for k in split_keys[name]]
        coco = to_coco(imgs, m3a_root)
        out_path = coco_dir / f"{name}.json"
        out_path.write_text(json.dumps(coco, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"  {out_path}: {len(coco['images'])} Bilder, {len(coco['annotations'])} Boxen", file=sys.stderr)

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--review-dir", default=str(HERE))
    parser.add_argument("--m3a", default=str(DEFAULT_M3A))
    parser.add_argument("--seed", type=int, default=20260921, help="fuer reproduzierbare Split-Zuweisung")
    return parser


if __name__ == "__main__":
    raise SystemExit(run(build_parser().parse_args()))
