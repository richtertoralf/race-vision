#!/usr/bin/env python3
"""BIB-Box-Annotation: liest die Arbeitsliste, speichert menschliche Boxen.

Getrennt von allem anderen im Review-Tool:

* die Arbeitsliste (``review/annotation_worklist.json``, geschrieben von
  ``annotation_worklist.py``) wird **nur gelesen**,
* automatische docTR-Regionen aus dem Localization-Smoke-Test
  (``localization_smoke.jsonl``, ``localization_ground_truth.json``) werden
  hier **nicht** gelesen und **nicht** angezeigt -- die menschliche
  BIB-Box-Annotation darf nicht von einer automatischen, nachweislich
  schwachen Baseline beeinflusst werden,
* menschliche Boxen landen in einer eigenen Datei,
  ``review/bib_box_ground_truth.json``.

Klasse ``bib``: die sichtbare nummerntragende Startnummernflaeche. Boxen
sind axis-aligned, in unskalierten Crop-Pixelkoordinaten -- dieselbe
Konvention wie ``crop_bbox`` ueberall sonst im Projekt.
"""

from __future__ import annotations

import json
import os
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

STATES = ("boxes", "no_bib_visible", "unclear")

# Optional per-worklist annotation schema. The original worklist has none, so
# its behaviour is unchanged. Newer sets can require that every box states
# whether it belongs to the target person (``target_track``) and whether a
# target BIB is readable (``readable``).
SCHEMA_KEYS = ("require_owner", "require_readability", "require_number")
# A read start number; alternatives for an ambiguous digit are separated by "/".
NUMBER_PATTERN = re.compile(r"^(?=[\d?]*\d)[\d?]{1,5}(/(?=[\d?]*\d)[\d?]{1,5})*$")
# Decision words of a comparison image; the first one in the note counts (E1 rule).
PAIR_DECISION = re.compile(r"unklar|verschieden|gleich|selbe", re.IGNORECASE)


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def image_key(scene: str, crop: str) -> str:
    return f"{scene}/{crop}"


class Worklist:
    """Die vorbereitete Bildliste, nur gelesen."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self._data: dict | None = None
        self._by_key: dict | None = None

    def available(self) -> bool:
        return self.path.is_file()

    def load(self) -> "Worklist":
        if self._data is None and self.available():
            self._data = json.loads(self.path.read_text(encoding="utf-8"))
        return self

    @property
    def images(self) -> list[dict]:
        self.load()
        return (self._data or {}).get("images", [])

    @property
    def meta(self) -> dict:
        self.load()
        data = self._data or {}
        return {
            "seed": data.get("seed"),
            "target_size": data.get("target_size"),
            "max_per_track": data.get("max_per_track"),
            "pool_size": data.get("pool_size"),
            "name": data.get("name"),
            "description": data.get("description"),
        }

    @property
    def schema(self) -> dict:
        self.load()
        raw = (self._data or {}).get("schema") or {}
        return {key: bool(raw.get(key)) for key in SCHEMA_KEYS}

    def image(self, key: str) -> dict | None:
        """The worklist entry of an image key, or None."""
        if self._by_key is None:
            self._by_key = {image_key(i["scene"], i["crop"]): i for i in self.images}
        return self._by_key.get(key)

    @property
    def image_root(self) -> str | None:
        """Repo-relative image directory of a set; None means the legacy M3a root."""
        self.load()
        return (self._data or {}).get("image_root")


class BibBoxStore:
    """Haelt die menschlichen BIB-Boxen, schreibt atomar.

    Aufbau::

        {
          "version": 1,
          "images": {
            "m2.1-A-crosslauf-sport/track-0047/03_t00127.348.jpg": {
              "scene": "...", "track_id": 47, "timestamp": 127.348, "frame": 1234,
              "state": "boxes",
              "boxes": [{"x1":.., "y1":.., "x2":.., "y2":.., "target_track": true}],
              "note": "", "created_at": "...", "updated_at": "..."
            }
          }
        }

    Ein Bild ohne Eintrag ist "noch nicht annotiert" -- das unterscheidet sich
    ausdruecklich von einem Eintrag mit ``state: "no_bib_visible"`` und leerem
    ``boxes``. Dasselbe Prinzip wie bei ``track_ground_truth.json``.
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> dict:
        if not self.path.exists():
            return {"version": 1, "images": {}}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise SystemExit(f"{self.path} ist nicht lesbar: {exc}")
        data.setdefault("version", 1)
        data.setdefault("images", {})
        return data

    def _save_locked(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(
            json.dumps(self._data, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp, self.path)

    def snapshot(self) -> dict:
        with self._lock:
            return json.loads(json.dumps(self._data["images"]))

    def entry(self, key: str) -> dict | None:
        with self._lock:
            found = self._data["images"].get(key)
            return json.loads(json.dumps(found)) if found is not None else None

    def save(
        self,
        key: str,
        scene: str,
        track_id: int,
        timestamp: float,
        frame: int | None,
        state: str,
        boxes: list[dict],
        note: str = "",
        box_error: bool | None = None,
        schema: dict | None = None,
        pair: bool = False,
    ) -> dict:
        if state not in STATES:
            raise ValueError(f"unbekannter Annotationszustand: {state}")
        if state == "boxes" and not boxes:
            raise ValueError("state 'boxes' verlangt mindestens eine Box")
        if state != "boxes" and boxes:
            raise ValueError("boxes muss leer sein, wenn kein Bild-Zustand 'boxes' ist")

        cleaned = []
        for box in boxes:
            x1, y1, x2, y2 = (float(box[k]) for k in ("x1", "y1", "x2", "y2"))
            if x2 <= x1 or y2 <= y1:
                raise ValueError("Box hat keine positive Flaeche")
            target = box.get("target_track")
            readable = box.get("readable")
            if target is not None and not isinstance(target, bool):
                raise ValueError("target_track must be true, false or null")
            if readable is not None and not isinstance(readable, bool):
                raise ValueError("readable must be true, false or null")
            if readable is not None and target is not True:
                raise ValueError("readable is only defined for a target-person BIB")
            number = box.get("number")
            if number is not None:
                number = str(number).strip()
                if not NUMBER_PATTERN.match(number):
                    raise ValueError("number must contain digits; '?' is one unknown digit, '/' separates alternatives")
                if readable is not True:
                    raise ValueError("number is only defined for a readable target-person BIB")
            item = {
                "x1": round(x1, 1), "y1": round(y1, 1),
                "x2": round(x2, 1), "y2": round(y2, 1),
                "target_track": target,
            }
            if readable is not None:
                item["readable"] = readable
            if number is not None:
                item["number"] = number
            cleaned.append(item)

        with self._lock:
            existing = self._data["images"].get(key)
            created = existing.get("created_at") if existing else now_iso()
            entry = {
                "scene": scene,
                "track_id": int(track_id),
                "timestamp": round(float(timestamp), 3),
                "frame": None if frame is None else int(frame),
                "state": state,
                "boxes": cleaned,
                "note": note or "",
                "created_at": created,
                "updated_at": now_iso(),
            }
            if box_error is not None:
                entry["box_error"] = bool(box_error)
            if schema and any(schema.values()):
                entry["complete"] = is_complete(entry, schema, pair)
            self._data["images"][key] = entry
            self._save_locked()
            return json.loads(json.dumps(entry))

    def clear(self, key: str) -> None:
        """Annotation eines Bildes wieder zuruecknehmen -- zurueck zu
        "noch nicht annotiert", nicht zu einem falschen Nullzustand."""
        with self._lock:
            self._data["images"].pop(key, None)
            self._save_locked()


def is_pair(image: dict, schema: dict) -> bool:
    """A comparison image of a set (crops A and B side by side): it has no tracked person box."""
    return bool(schema.get("require_owner")) and not image.get("person_in_crop")


def is_complete(entry: dict, schema: dict, pair: bool = False) -> bool:
    """Whether an annotated image carries every attribute its schema requires.

    Without a schema every annotated image is complete (original behaviour).
    A comparison image is complete only with an A/B decision in its note;
    boxes drawn on it are optional.
    """
    if pair:
        return bool(PAIR_DECISION.search(entry.get("note") or ""))
    if entry.get("state") != "boxes":
        return True
    for box in entry.get("boxes", []):
        if schema.get("require_owner") and box.get("target_track") is None:
            return False
        if schema.get("require_readability") and box.get("target_track") is True \
                and box.get("readable") is None:
            return False
        if schema.get("require_number") and box.get("readable") is True and not box.get("number"):
            return False
    return True


def progress(worklist: Worklist, store: BibBoxStore) -> dict:
    images = worklist.images
    snapshot = store.snapshot()
    schema = worklist.schema
    counts = {"total": len(images), "open": 0, "boxes": 0, "no_bib_visible": 0, "unclear": 0}
    if any(schema.values()):
        counts["incomplete"] = 0
    for image in images:
        key = image_key(image["scene"], image["crop"])
        entry = snapshot.get(key)
        if entry is None:
            counts["open"] += 1
        else:
            counts[entry["state"]] = counts.get(entry["state"], 0) + 1
            if "incomplete" in counts and not is_complete(entry, schema, is_pair(image, schema)):
                counts["incomplete"] += 1
    return counts
