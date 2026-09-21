#!/usr/bin/env python3
"""BIB-Localization-Smoke-Test: effektive Athlete-Population, Lese- und
Persistenzschicht -- getrennt von der automatischen Berechnung.

Drei Dinge stehen hier nebeneinander und werden nie vermischt:

* **automatische Rolle** (``debug/<szene>.tracks.jsonl``, nur gelesen),
* **menschliches Urteil** (live-Sitzung in ``review/track_ground_truth.json``
  plus migrierte Urteile aus ``racevision.groundtruth``-Labeldateien, beide
  nur gelesen),
* **Localization-Smoke-Ausgabe** (``localization_smoke.jsonl`` neben dem
  M3a-Lauf, geschrieben von ``review/localize_smoke.py``, hier nur gelesen).

Die menschliche *Review*-Entscheidung zur Localization (``found`` /
``not_found`` / ``not_visible`` / ``unclear``) ist eine vierte, komplett
getrennte Sache: sie landet in ``review/localization_ground_truth.json`` und
beeinflusst nichts von alledem. Kein Feld hier behauptet eine gelesene
Startnummer -- das bleibt ausschliesslich Sache der automatischen
Kern-Pipeline, die es fuer BIB Recognition noch nicht gibt.

Population
----------

Ein Track ist ein *effektiver Athlete*, wenn:

* ein menschliches Urteil ``athlete`` vorliegt (unabhaengig von der
  automatischen Rolle), oder
* kein entscheidendes menschliches Urteil vorliegt (keins, oder ``unclear``)
  und die automatische Rolle ``athlete`` ist.

Ein menschliches ``not_athlete`` schliesst immer aus, auch wenn die
automatische Rolle ``athlete`` war. Ein menschliches ``unclear`` schliesst
**nicht** aus -- es ist kein Nein, nur ein "nicht zuverlaessig zu sagen", und
faellt deshalb auf die automatische Rolle zurueck.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

REVIEW_STATES = ("found", "not_found", "not_visible", "unclear")

#: Herkunft eines effektiven Athlete-Tracks -- fuer den Bericht, nicht fuer
#: die Auswahl selbst.
ORIGIN_AUTOMATIC = "automatic"          # automatisch athlete, nicht bewertet (oder 'unclear')
ORIGIN_CONFIRMED = "confirmed"          # automatisch athlete, menschlich bestaetigt
ORIGIN_ADDED = "added_by_human"         # automatisch nicht athlete, menschlich athlete


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Effektive Athlete-Population
# ---------------------------------------------------------------------------


def merge_athlete_population(
    automatic_roles: dict[int, str], human_roles: dict[int, str]
) -> dict[int, dict]:
    """Fuehrt automatische Rolle und menschliches Urteil zur Review-Population.

    ``automatic_roles``  track_id -> automatische Rolle (u. a. 'athlete').
    ``human_roles``      track_id -> 'athlete' | 'not_athlete' | 'unclear'.

    Rueckgabe: track_id -> {"automatic_role", "human_role", "origin"} fuer
    jeden *effektiven* Athlete-Track. Ausgeschlossene und nie-athlete Tracks
    stehen nicht in der Rueckgabe -- sie sind fuer die Localization-Sichtung
    nicht relevant.
    """
    effective: dict[int, dict] = {}
    for track_id in set(automatic_roles) | set(human_roles):
        auto_role = automatic_roles.get(track_id)
        human_role = human_roles.get(track_id)

        if human_role == "athlete":
            origin = ORIGIN_CONFIRMED if auto_role == "athlete" else ORIGIN_ADDED
        elif human_role == "not_athlete":
            continue
        else:
            # kein Urteil oder 'unclear': faellt auf die automatische Rolle
            # zurueck, schliesst nichts aus.
            if auto_role != "athlete":
                continue
            origin = ORIGIN_AUTOMATIC

        effective[track_id] = {
            "automatic_role": auto_role,
            "human_role": human_role,
            "origin": origin,
        }
    return effective


def population_breakdown(effective: dict[int, dict]) -> dict[str, int]:
    """Die vier Kategorien aus der Diskussion, als Zaehlung."""
    counts = {ORIGIN_AUTOMATIC: 0, ORIGIN_CONFIRMED: 0, ORIGIN_ADDED: 0}
    for row in effective.values():
        counts[row["origin"]] += 1
    counts["effective_total"] = len(effective)
    return counts


# ---------------------------------------------------------------------------
# Menschliche Ground Truth zusammenfuehren (live-Sitzung + migrierte Labels)
# ---------------------------------------------------------------------------


def load_human_roles(review_session: dict, migrated_labels_path: Path | None) -> dict[int, str]:
    """Live-Sitzung plus migrierte M2-Urteile, live-Sitzung hat Vorrang.

    Beide Quellen werden nur gelesen. Migrierte Urteile decken Tracks ab, die
    nie in der live-Sitzung selbst landen (die Migration schreibt eine eigene
    Datei, siehe ``docs/BIB_CANDIDATES.md#migration-m2-urteile-auf-m21-heben``).
    In der Praxis sind beide Mengen disjunkt; ueberlappt es doch, gewinnt die
    live-Sitzung, weil sie die tatsaechlich aktiv gepflegte Quelle ist.
    """
    human: dict[int, str] = {}
    if migrated_labels_path is not None and migrated_labels_path.is_file():
        import sys

        root = str(Path(__file__).resolve().parent.parent)
        if root not in sys.path:
            sys.path.insert(0, root)
        from racevision import groundtruth as core_groundtruth

        labels, _ = core_groundtruth.read_labels(str(migrated_labels_path))
        for track_id, label in labels.items():
            human[track_id] = label.human_role

    for key, entry in (review_session.get("tracks") or {}).items():
        role = entry.get("human_role")
        if role:
            human[int(key)] = role
    return human


# ---------------------------------------------------------------------------
# Localization-Smoke-Ausgabe (nur gelesen)
# ---------------------------------------------------------------------------


class SmokeResults:
    """Die Ausgabe von ``localize_smoke.py`` fuer eine Szene, nur gelesen."""

    def __init__(self, path: Path):
        self.path = path
        self.meta: dict = {}
        self.tracks: dict[int, dict] = {}
        self._loaded = False

    def available(self) -> bool:
        return self.path.is_file()

    def load(self) -> "SmokeResults":
        if self._loaded:
            return self
        self._loaded = True
        if not self.available():
            return self
        with self.path.open(encoding="utf-8") as handle:
            first = True
            for line in handle:
                if not line.strip():
                    continue
                row = json.loads(line)
                if first:
                    first = False
                    if "meta" in row:
                        self.meta = row["meta"]
                        continue
                if "track_id" in row:
                    self.tracks[int(row["track_id"])] = row
        return self


class SmokeLibrary:
    """Findet ``localization_smoke.jsonl`` neben einem M3a-Lauf."""

    def __init__(self, m3a_root: Path | None):
        self.root = Path(m3a_root) if m3a_root else None
        self._lock = threading.Lock()
        self._cache: dict[str, tuple[tuple, SmokeResults]] = {}

    def path_for(self, scene: str) -> Path | None:
        if self.root is None or not scene:
            return None
        if scene != Path(scene).name or scene in (".", ".."):
            return None
        return self.root / scene / "localization_smoke.jsonl"

    def crops_root(self, scene: str) -> Path | None:
        if self.root is None or not scene:
            return None
        return self.root / scene / "localization_crops"

    def scene_root(self, scene: str) -> Path | None:
        """Das ganze Szenenverzeichnis -- Grundlage fuer ``/media-m3a/``, das
        sowohl Localization-Smoke-Crops als auch die regulaeren M3-Kandidaten-
        Crops ausliefert."""
        if self.root is None or not scene:
            return None
        if scene != Path(scene).name or scene in (".", ".."):
            return None
        return self.root / scene

    def results(self, scene: str) -> SmokeResults | None:
        path = self.path_for(scene)
        if path is None:
            return None
        try:
            info = path.stat()
            token = (info.st_mtime_ns, info.st_size)
        except OSError:
            return None
        with self._lock:
            cached = self._cache.get(scene)
            if cached and cached[0] == token:
                return cached[1]
        results = SmokeResults(path).load()
        with self._lock:
            self._cache[scene] = (token, results)
            while len(self._cache) > 8:
                self._cache.pop(next(iter(self._cache)))
        return results


# ---------------------------------------------------------------------------
# Manuelle Review-Entscheidung -- eigene Datei, eigene Ebene
# ---------------------------------------------------------------------------


class LocalizationStore:
    """Haelt die manuellen Localization-Review-Urteile, schreibt atomar.

    Aufbau, parallel zu ``review/track_ground_truth.json``::

        {
          "version": 1,
          "videos": {
            "debug/m2.1-B-rollski-sport.mp4": {
              "tracks": {
                "142": {
                  "state": "found",
                  "hit_timestamp": 197.024,
                  "hit_frame": 1234,
                  "hit_region_index": 0,
                  "better_timing_available": false,
                  "note": "",
                  "updated_at": "..."
                }
              }
            }
          }
        }

    Die Review-Einheit ist der **Track**, nicht der einzelne Kandidat -- ein
    Track bekommt genau einen Zustand. ``hit_timestamp``/``hit_frame`` sind
    der bereits vorhandene Source-/Frame-Kontext eines konkreten
    Localization-Kandidaten, keine neue Identitaetslogik.
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> dict:
        if not self.path.exists():
            return {"version": 1, "videos": {}}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise SystemExit(f"{self.path} ist nicht lesbar: {exc}")
        data.setdefault("version", 1)
        data.setdefault("videos", {})
        return data

    def _save_locked(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(
            json.dumps(self._data, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp, self.path)

    def session(self, video: str) -> dict:
        with self._lock:
            return json.loads(json.dumps(self._data["videos"].get(video, {"tracks": {}})))

    def set_track_review(
        self,
        video: str,
        track_id: int,
        state: str,
        hit_timestamp: float | None = None,
        hit_frame: int | None = None,
        hit_region_index: int | None = None,
        better_timing_available: bool | None = None,
        note: str = "",
    ) -> dict:
        if state not in REVIEW_STATES:
            raise ValueError(f"unbekannter Localization-Review-Zustand: {state}")
        with self._lock:
            entry_video = self._data["videos"].setdefault(video, {"tracks": {}})
            key = str(int(track_id))
            existing = entry_video["tracks"].get(key)
            created = existing.get("created_at") if existing else now_iso()
            entry = {
                "track_id": int(track_id),
                "state": state,
                "hit_timestamp": round(float(hit_timestamp), 3) if hit_timestamp is not None else None,
                "hit_frame": int(hit_frame) if hit_frame is not None else None,
                "hit_region_index": int(hit_region_index) if hit_region_index is not None else None,
                "better_timing_available": better_timing_available,
                "note": note or "",
                "created_at": created,
                "updated_at": now_iso(),
            }
            entry_video["tracks"][key] = entry
            self._save_locked()
            return json.loads(json.dumps(entry))


# ---------------------------------------------------------------------------
# Auswertung
# ---------------------------------------------------------------------------


def evaluate(effective: dict[int, dict], smoke: SmokeResults | None, review: dict) -> dict:
    """Die im Auftrag verlangten Kennzahlen -- Ursachen getrennt gehalten.

    ``effective``  die effektive Athlete-Population (siehe oben).
    ``smoke``      die gelesene Localization-Smoke-Ausgabe, kann fehlen.
    ``review``     eine Sitzung aus ``LocalizationStore.session()``.
    """
    reviewed = {int(k): v for k, v in (review.get("tracks") or {}).items()}
    smoke_tracks = smoke.tracks if smoke else {}

    with_candidate = []
    without_candidate = []
    for track_id in effective:
        row = smoke_tracks.get(track_id)
        if row is not None and row.get("tier") == "candidate":
            with_candidate.append(track_id)
        else:
            without_candidate.append(track_id)

    by_state = {state: [] for state in REVIEW_STATES}
    for track_id in with_candidate:
        entry = reviewed.get(track_id)
        if entry and entry.get("state") in REVIEW_STATES:
            by_state[entry["state"]].append(track_id)

    unreviewed = [
        track_id for track_id in with_candidate
        if track_id not in reviewed or reviewed[track_id].get("state") not in REVIEW_STATES
    ]

    false_positive_regions = []
    for track_id in with_candidate:
        row = smoke_tracks.get(track_id, {})
        entry = reviewed.get(track_id)
        state = entry.get("state") if entry else None
        hit_ts = entry.get("hit_timestamp") if entry else None
        hit_idx = entry.get("hit_region_index") if entry else None
        for frame in row.get("frames", []):
            for index, region in enumerate(frame.get("regions") or []):
                is_hit = (
                    state == "found"
                    and hit_ts is not None
                    and abs(frame["timestamp"] - hit_ts) < 0.005
                    and index == hit_idx
                )
                if not is_hit and state in ("found", "not_found", "not_visible"):
                    false_positive_regions.append(
                        {
                            "track_id": track_id,
                            "timestamp": frame["timestamp"],
                            "frame": frame.get("frame"),
                            "region_index": index,
                            "detector_score": region.get("score"),
                        }
                    )

    return {
        "effective_total": len(effective),
        "with_candidate": len(with_candidate),
        "without_candidate": len(without_candidate),
        "reviewed": len(with_candidate) - len(unreviewed),
        "unreviewed": len(unreviewed),
        "found": len(by_state["found"]),
        "not_found": len(by_state["not_found"]),
        "not_visible": len(by_state["not_visible"]),
        "unclear": len(by_state["unclear"]),
        "track_ids": {
            "with_candidate": sorted(with_candidate),
            "without_candidate": sorted(without_candidate),
            "found": sorted(by_state["found"]),
            "not_found": sorted(by_state["not_found"]),
            "not_visible": sorted(by_state["not_visible"]),
            "unclear": sorted(by_state["unclear"]),
        },
        "false_positive_regions": false_positive_regions,
    }
