#!/usr/bin/env python3
"""Holdout-Review: menschliche Urteile ueber eine geschichtete Track-Stichprobe.

    python3 review/holdout_review.py report \\
        --review-dir review/holdout_reviews/holdout_v1_review

Zweck
-----

``holdout_v1`` hat keine Ground Truth. Dieses Modul beantwortet zwei Fragen,
die ohne menschliches Urteil offen bleiben:

1. **Gate:** Wie viele Tracks, die geometrisch fuer einen BIB-Versuch
   taugen, aber an der automatischen Rolle oder am Lifecycle scheitern, sind
   Athleten mit sichtbarer Startnummer -- verglichen mit den Tracks, die
   heute den Localizer erreichen?
2. **Groesse:** Ab welcher Personenhoehe ist die Startnummer *derselben*
   Person noch sichtbar bzw. lesbar (Groessenleiter innerhalb eines Tracks)?

Die Qualitaet des Localizers wird hier bewusst **nicht** beurteilt. Dafuer
sind BIB-Boxen auf den Holdout-Crops (``/annotate``) wiederverwendbar; ein
Treffer/Fehlschlag-Urteil ueber ``feasibility_v1`` waere es nicht.

Schichtung
----------

Die Schichten sind **faktorisiert**, nicht sequentiell: Die geometrische
Eignung (``geo``) wird fuer jeden Track rollen- und lifecycle-unabhaengig mit
der unveraenderten M3-Bildregel neu berechnet (``holdout_review_sample.py``).
Damit misst ``role_blocked`` nur den Verlust durch die Rolle und
``lifecycle_blocked`` nur den durch den Lifecycle -- ohne Tracks, die ohnehin
an Groesse, Seitenrand oder Seitenverhaeltnis gescheitert waeren.

Drei Dinge bleiben getrennt: der Lauf (nur gelesen), die Stichprobe
(``manifest.json`` plus Bildausschnitte), die Urteile (``judgements.json``).
Einheit ist der **Track**, nicht die Person.

Nur Python-Standardbibliothek (wie der Server).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import threading
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_REVIEW_DIR = HERE / "holdout_reviews" / "holdout_v1_review"

# -- Schichten ----------------------------------------------------------------

STRATA: dict[str, str] = {
    "reference": "bestaetigt, automatisch athlete, geometrisch geeignet -- erreicht heute den Localizer (= bib_eligible)",
    "role_blocked": "bestaetigt, geometrisch geeignet, Rolle nicht athlete -- nur an der Rolle gescheitert",
    "lifecycle_blocked": "nie bestaetigt, geometrisch geeignet -- nur am Lifecycle gescheitert",
    "geometry_blocked": "bestaetigt, ohne geometrisch geeignetes Bild (nur gezaehlt)",
    "provisional_other": "nie bestaetigt, ohne geometrisch geeignetes Bild (nur gezaehlt)",
}

# Standard-Stichprobengroesse je Quelle und Schicht. 0 = nur zaehlen.
DEFAULT_SAMPLE_SIZES: dict[str, int] = {
    "reference": 25,
    "role_blocked": 25,
    "lifecycle_blocked": 12,
    "geometry_blocked": 0,
    "provisional_other": 0,
}

# Groessenleiter: je Band ein Bild derselben Person, unterhalb der heutigen
# 18-%-Schwelle. Die Pixelhoehe wird mitgeschrieben; ausgewertet wird nach
# Pixeln, weil der Localizer jeden Crop ohnehin auf feste Groesse skaliert.
LADDER_BANDS: tuple[tuple[str, float, float], ...] = (
    ("10-12", 0.10, 0.12),
    ("12-15", 0.12, 0.15),
    ("15-18", 0.15, 0.18),
)


def assign_stratum(track: dict, geo_eligible: bool) -> str:
    """Genau eine Schicht je Track (Eintrag aus ``tracks.jsonl``)."""
    confirmed = track.get("state") == "confirmed"
    if not geo_eligible:
        return "geometry_blocked" if confirmed else "provisional_other"
    if not confirmed:
        return "lifecycle_blocked"
    return "reference" if track.get("role") == "athlete" else "role_blocked"


def spread(pool: list[dict], count: int, min_spacing: float = 0.3) -> list[dict]:
    """Bis zu ``count`` Beobachtungen, gleichmaessig ueber die Zeit verteilt.

    Die groesste Beobachtung ist immer dabei: sie ist das beste verfuegbare
    Bild fuer die Frage, ob die Person ueberhaupt eine BIB traegt. Keine
    Bildqualitaet, keine BIB-Heuristik.
    """
    pool = sorted(pool, key=lambda o: float(o["timestamp"]))
    if not pool:
        return []
    largest = max(pool, key=lambda o: (o["bbox"][3] - o["bbox"][1], -float(o["timestamp"])))
    if len(pool) <= count:
        picks = list(pool)
    elif count > 1:
        picks = [pool[round(i * (len(pool) - 1) / (count - 1))] for i in range(count)]
    else:
        picks = [largest]
    chosen = [largest]
    for obs in picks:
        if obs is not largest and all(
            abs(float(obs["timestamp"]) - float(c["timestamp"])) >= min_spacing for c in chosen
        ):
            chosen.append(obs)
    chosen.sort(key=lambda o: float(o["timestamp"]))
    return chosen


def ladder_frames(pool: list[dict], frame_height: int) -> list[tuple[str, dict]]:
    """Je Leiterband die Beobachtung mit der hoechsten Detection-Confidence."""
    out = []
    for name, low, high in LADDER_BANDS:
        band = [o for o in pool if low <= (o["bbox"][3] - o["bbox"][1]) / frame_height < high]
        if band:
            out.append((name, max(band, key=lambda o: (float(o["confidence"]), -float(o["timestamp"])))))
    return out


def draw_sample(population: dict[str, list[dict]], sizes: dict[str, int], seed: int) -> dict[str, list[dict]]:
    """Einfache Zufallsstichprobe je Schicht, reproduzierbar.

    ``population`` ist je Schicht bereits nach (Szene, Track) sortiert, damit
    das Ergebnis nicht von der Einlesereihenfolge abhaengt.
    """
    out: dict[str, list[dict]] = {}
    for stratum in sorted(population):
        rows = population[stratum]
        n = min(sizes.get(stratum, 0), len(rows))
        rng = random.Random(f"{seed}:{stratum}")
        out[stratum] = sorted(rng.sample(rows, n), key=lambda r: (r["scene"], r["track_id"])) if n else []
    return out


# -- Urteile ------------------------------------------------------------------
#
# So wenige Fragen wie moeglich. Rollen wie Offizielle/Zuschauer werden nicht
# unterschieden: fuer die Gate-Frage zaehlt nur, ob ein Athlet mit BIB
# verloren geht. "Sichtbar" und "lesbar" bleiben getrennt, weil das eine die
# Localization, das andere eine spaetere Recognition betrifft.

QUESTIONS: dict[str, dict] = {
    "person": {
        "label": "Person in der grünen Box",
        "options": {
            "athlete": "Athlet/in",
            "not_athlete": "kein/e Athlet/in",
            "box_error": "Boxfehler (mehrere Personen, Grafik, keine Person)",
            "unclear": "unklar",
        },
        "required": True,
    },
    "bib": {
        "label": "Startnummer dieser Person (bestes Bild)",
        "options": {
            "readable": "Nummer lesbar",
            "visible": "BIB sichtbar, Nummer nicht sicher lesbar",
            "not_visible": "keine BIB zu sehen",
            "unclear": "unklar",
        },
        # Nur fuer Athleten (und unklare Personen) erforderlich: bei
        # Nicht-Athleten spielt die BIB fuer keine Auswertung eine Rolle.
        "required": True,
        "required_if": {"person": ["athlete", "unclear"]},
    },
    "not_visible_reason": {
        "label": "Warum keine BIB?",
        "options": {
            "view": "Rücken/Seite zur Kamera",
            "occluded": "verdeckt (Arme, Personen, Gegenstände)",
            "none_worn": "Vorderseite sichtbar, keine BIB getragen",
            "image": "zu klein/unscharf",
        },
        "required": False,
        "when": {"bib": ["not_visible"]},
    },
}

LADDER_OPTIONS: dict[str, str] = {
    "readable": "lesbar",
    "visible": "sichtbar, nicht lesbar",
    "not_visible": "nicht zu sehen",
}

# Die Leiter wird nur gefragt, wenn die BIB derselben Person im besten Bild
# mindestens sichtbar war -- sonst misst sie die Blickrichtung, nicht die Groesse.
USABLE_BIB = ("readable", "visible")


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def ladder_required(answers: dict, ladder_ids: list[str]) -> bool:
    return bool(ladder_ids) and answers.get("person") == "athlete" and answers.get("bib") in USABLE_BIB


def validate_answers(answers: dict, ladder_ids: list[str]) -> dict:
    """Prueft Werte gegen :data:`QUESTIONS`; unbekannte Felder sind Fehler."""
    cleaned: dict = {}
    for key, value in answers.items():
        if value is None:
            continue
        if key == "ladder":
            if not isinstance(value, dict):
                raise ValueError("ladder muss ein Objekt sein")
            ladder = {}
            for frame_id, level in value.items():
                if frame_id not in ladder_ids:
                    raise ValueError(f"unbekanntes Leiterbild: {frame_id}")
                if level is None:
                    continue
                if level not in LADDER_OPTIONS:
                    raise ValueError(f"ungueltiger Leiterwert: {level}")
                ladder[frame_id] = level
            if ladder:
                cleaned["ladder"] = ladder
            continue
        spec = QUESTIONS.get(key)
        if spec is None:
            raise ValueError(f"unbekannte Frage: {key}")
        if value not in spec["options"]:
            raise ValueError(f"ungueltiger Wert fuer {key}: {value}")
        cleaned[key] = value
    # Abhaengige Fragen fallen weg, wenn ihre Bedingung nicht mehr gilt.
    for key, spec in QUESTIONS.items():
        for other, allowed in spec.get("when", {}).items():
            if key in cleaned and cleaned.get(other) not in allowed:
                del cleaned[key]
    if "ladder" in cleaned and not ladder_required(cleaned, ladder_ids):
        del cleaned["ladder"]
    return cleaned


def gate_complete(answers: dict) -> bool:
    """Reicht das Urteil fuer die Schicht-Auswertung (Person, ggf. BIB)?

    Die Groessenleiter gehoert nicht dazu: sie wird getrennt ausgewertet,
    damit eine fehlende Leiter nicht das Personen-/BIB-Urteil verwirft.
    """
    for key, spec in QUESTIONS.items():
        if not spec["required"]:
            continue
        conditions = spec.get("required_if", {})
        if all(answers.get(other) in allowed for other, allowed in conditions.items()) and not answers.get(key):
            return False
    return True


def is_complete(answers: dict, ladder_ids: list[str]) -> bool:
    if not gate_complete(answers):
        return False
    if ladder_required(answers, ladder_ids):
        return set(answers.get("ladder", {})) == set(ladder_ids)
    return True


def ladder_ids(item: dict) -> list[str]:
    return [frame["id"] for frame in item.get("ladder", [])]


class ReviewSet:
    """Manifest einer Stichprobe, nur gelesen."""

    def __init__(self, directory: Path):
        self.directory = Path(directory)
        self.manifest_path = self.directory / "manifest.json"
        self._data: dict | None = None
        self._lock = threading.Lock()

    def available(self) -> bool:
        return self.manifest_path.is_file()

    @property
    def data(self) -> dict:
        with self._lock:
            if self._data is None:
                self._data = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            return self._data

    @property
    def items(self) -> list[dict]:
        return sorted(self.data["items"], key=lambda i: i["order"])

    def item(self, item_id: str) -> dict | None:
        return next((i for i in self.data["items"] if i["item_id"] == item_id), None)


# Diese Felder verraten, wo ein Track in der Pipeline haengt oder aus welchem
# Segmenttyp er stammt. Die Oberflaeche bekommt sie nicht zu sehen.
BLINDED_FIELDS = ("stratum", "role", "role_score", "state", "bib_reason", "bib_eligible",
                  "segment", "segment_kind", "scene", "track_id", "item_label")


def blinded(item: dict) -> dict:
    return {k: v for k, v in item.items() if k not in BLINDED_FIELDS}


class JudgementStore:
    """Menschliche Urteile, atomar geschrieben.

    Ein Track ohne Eintrag ist "noch nicht beurteilt" -- nicht dasselbe wie
    ein Eintrag mit ``person: unclear``.
    """

    def __init__(self, path: Path, review_id: str | None = None):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._data = self._load(review_id)

    def _load(self, review_id: str | None) -> dict:
        if not self.path.exists():
            return {"version": 2, "review_id": review_id, "items": {}}
        data = json.loads(self.path.read_text(encoding="utf-8"))
        data.setdefault("items", {})
        if review_id and data.get("review_id") not in (None, review_id):
            raise SystemExit(f"{self.path} gehoert zu {data.get('review_id')}, nicht zu {review_id}")
        data["review_id"] = data.get("review_id") or review_id
        return data

    def _save_locked(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(self._data, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
                       encoding="utf-8")
        os.replace(tmp, self.path)

    def snapshot(self) -> dict:
        with self._lock:
            return json.loads(json.dumps(self._data["items"]))

    def save(self, item_id: str, answers: dict, ladder: list[str], note: str = "") -> dict:
        cleaned = validate_answers(answers, ladder)
        with self._lock:
            existing = self._data["items"].get(item_id)
            entry = {
                "answers": cleaned,
                "note": note or "",
                "complete": is_complete(cleaned, ladder),
                "created_at": existing["created_at"] if existing else now_iso(),
                "updated_at": now_iso(),
            }
            self._data["items"][item_id] = entry
            self._save_locked()
            return json.loads(json.dumps(entry))

    def clear(self, item_id: str) -> None:
        with self._lock:
            self._data["items"].pop(item_id, None)
            self._save_locked()


def progress(review: ReviewSet, store: JudgementStore) -> dict:
    snapshot = store.snapshot()
    items = review.items
    # Neu berechnet statt des gespeicherten Flags: so gilt immer die aktuelle Regel.
    done = sum(1 for i in items if i["item_id"] in snapshot
               and is_complete(snapshot[i["item_id"]]["answers"], ladder_ids(i)))
    started = sum(1 for i in items if i["item_id"] in snapshot)
    return {"total": len(items), "complete": done, "started": started, "open": len(items) - started}


# -- Auswertung ---------------------------------------------------------------
#
# Bewusst einfach. Innerhalb einer Schicht ist die Stichprobe eine einfache
# Zufallsstichprobe; Anteile bekommen ein Wilson-Intervall. Die Hochrechnung
# auf die Schicht (N x p) benutzt dasselbe Intervall x N -- ohne
# Endlichkeitskorrektur, also eher zu breit; ist die Schicht vollstaendig
# beurteilt, steht "Vollerhebung" dabei. Schichten werden nie ungewichtet
# zusammengeworfen.


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """95-%-Wilson-Intervall fuer einen Anteil; None ohne Beobachtungen."""
    if n <= 0:
        return None
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def _share(rows: list, predicate) -> dict:
    k = sum(1 for r in rows if predicate(r))
    n = len(rows)
    return {"k": k, "n": n, "p": (k / n) if n else None, "ci95": wilson(k, n)}


def _relevant(a: dict) -> bool:
    return a.get("person") == "athlete" and a.get("bib") in USABLE_BIB


PX_BINS: tuple[tuple[float, float, str], ...] = (
    (0, 100, "<100 px"), (100, 130, "100-130 px"), (130, 160, "130-160 px"),
    (160, 200, "160-200 px"), (200, math.inf, ">=200 px"),
)


def px_bin(px: float) -> str:
    for low, high, name in PX_BINS:
        if low <= px < high:
            return name
    return PX_BINS[-1][2]


def build_report(manifest: dict, judgements: dict) -> dict:
    items = {i["item_id"]: i for i in manifest["items"]}
    judged: dict[tuple[str, str], list[dict]] = {}
    ladder_rows: list[dict] = []
    status = {"entries": 0, "gate_evaluable": 0, "not_evaluable": [],
              "ladder_expected_tracks": 0, "ladder_answered_tracks": 0,
              "ladder_expected_frames": 0, "ladder_answered_frames": 0}
    for item_id, entry in judgements.items():
        item = items.get(item_id)
        if item is None:
            continue
        answers = entry["answers"]
        status["entries"] += 1
        # Vollstaendigkeit wird aus den Antworten neu bestimmt, nicht aus dem
        # beim Speichern abgelegten Flag.
        if not gate_complete(answers):
            status["not_evaluable"].append(item_id)
            continue
        status["gate_evaluable"] += 1
        judged.setdefault((item["source"], item["stratum"]), []).append(answers)
        ids = ladder_ids(item)
        if ladder_required(answers, ids):
            given = answers.get("ladder", {})
            status["ladder_expected_tracks"] += 1
            status["ladder_expected_frames"] += len(ids)
            status["ladder_answered_tracks"] += bool(given)
            status["ladder_answered_frames"] += len(given)
        for frame in item.get("ladder", []):
            level = answers.get("ladder", {}).get(frame["id"])
            if level:
                ladder_rows.append({"source": item["source"], "item_id": item_id, "band": frame["band"],
                                    "px": frame["height_px"], "level": level})

    strata_out = []
    for source, per_stratum in sorted(manifest["population"].items()):
        for stratum in STRATA:
            population_n = per_stratum.get(stratum, 0)
            rows = judged.get((source, stratum), [])
            row = {
                "source": source, "stratum": stratum, "population": population_n,
                "sampled": manifest["sample_sizes"].get(source, {}).get(stratum, 0),
                "judged": len(rows),
                "census": bool(rows) and len(rows) == population_n,
                "athlete": _share(rows, lambda a: a.get("person") == "athlete"),
                "bib_visible": _share(rows, lambda a: a.get("bib") in USABLE_BIB),
                "bib_readable": _share(rows, lambda a: a.get("bib") == "readable"),
                "relevant": _share(rows, _relevant),
                "not_visible_reasons": {},
            }
            for a in rows:
                reason = a.get("not_visible_reason")
                if a.get("person") == "athlete" and reason:
                    row["not_visible_reasons"][reason] = row["not_visible_reasons"].get(reason, 0) + 1
            rel = row["relevant"]
            if rel["n"]:
                lo, hi = rel["ci95"]
                row["relevant_tracks_est"] = {"est": rel["p"] * population_n,
                                              "ci95": (lo * population_n, hi * population_n)}
            strata_out.append(row)

    # Groessenleiter: Einheit Bild, aber mehrere Bilder je Track -- deshalb
    # steht die Zahl der Tracks daneben. Nur je Quelle, nie gepoolt.
    ladder_out = []
    for source in sorted({r["source"] for r in ladder_rows}):
        for _, _, name in PX_BINS:
            rows = [r for r in ladder_rows if r["source"] == source and px_bin(r["px"]) == name]
            if rows:
                ladder_out.append({
                    "source": source, "px_bin": name, "tracks": len({r["item_id"] for r in rows}),
                    "readable": _share(rows, lambda r: r["level"] == "readable"),
                    "visible": _share(rows, lambda r: r["level"] in USABLE_BIB),
                })
    return {
        "review_id": manifest.get("review_id"),
        "run_dir": manifest.get("run_dir"),
        "unit": "Tracks (keine Personen; Fragmentierung nicht korrigiert)",
        "status": status,
        "strata": strata_out,
        "ladder_by_px": ladder_out,
    }


def _fmt_share(s: dict) -> str:
    if not s["n"]:
        return "–"
    lo, hi = s["ci95"]
    return f"{s['k']}/{s['n']} ({s['p']:.0%}; {lo:.0%}–{hi:.0%})"


def render_markdown(report: dict) -> str:
    lines = [f"# Holdout-Review {report['review_id']}", "",
             f"Lauf: `{report['run_dir']}` · Einheit: {report['unit']}", "",
             "Anteile: k/n (Anteil; 95-%-Wilson-Intervall). "
             "Hochrechnung = Anteil × Schichtgröße, Intervall ohne Endlichkeitskorrektur.", "",
             "## Datenlage", "",
             f"* Einträge: {report['status']['entries']}, davon für die Schichten auswertbar "
             f"(Person, bei Athleten auch BIB): {report['status']['gate_evaluable']}",
             f"* nicht auswertbar: {', '.join(report['status']['not_evaluable']) or '–'}",
             f"* Größenleiter: {report['status']['ladder_answered_frames']}/"
             f"{report['status']['ladder_expected_frames']} Bilder in "
             f"{report['status']['ladder_answered_tracks']}/{report['status']['ladder_expected_tracks']} Tracks beantwortet",
             "",
             "## Schichten", "",
             "| Quelle | Schicht | N | beurteilt | Athlet | BIB sichtbar | lesbar | Athlet + BIB sichtbar | Tracks gesch. |",
             "|---|---|---:|---:|---|---|---|---|---|"]
    for r in report["strata"]:
        est = r.get("relevant_tracks_est")
        est_s = f"{est['est']:.0f} ({est['ci95'][0]:.0f}–{est['ci95'][1]:.0f})" if est else "–"
        if r["census"]:
            est_s += " Vollerhebung"
        lines.append(f"| {r['source']} | {r['stratum']} | {r['population']} | {r['judged']}/{r['sampled']} | "
                     f"{_fmt_share(r['athlete'])} | {_fmt_share(r['bib_visible'])} | "
                     f"{_fmt_share(r['bib_readable'])} | {_fmt_share(r['relevant'])} | {est_s} |")
    reasons = [r for r in report["strata"] if r["not_visible_reasons"]]
    if reasons:
        lines += ["", "## Athleten ohne sichtbare BIB – Gründe", ""]
        for r in reasons:
            lines.append(f"* {r['source']} / {r['stratum']}: {r['not_visible_reasons']}")
    lines += ["", "## Größenleiter (dieselbe Person, BIB im besten Bild sichtbar)", "",
              "Nur ein Bild je Größenband. Bei Rollski/Skilanglauf wechselt die Sichtbarkeit der BIB "
              "innerhalb weniger Bilder (Arme, Stöcke, Drehung); ein einzelnes Bild misst dann den "
              "Moment, nicht die Größe. Keine Größenkurve – siehe docs/HOLDOUT_V1.md.", "",
              "| Quelle | Pixelhöhe | Tracks | lesbar | sichtbar |", "|---|---|---:|---|---|"]
    for r in report["ladder_by_px"]:
        lines.append(f"| {r['source']} | {r['px_bin']} | {r['tracks']} | "
                     f"{_fmt_share(r['readable'])} | {_fmt_share(r['visible'])} |")
    return "\n".join(lines) + "\n"


def cmd_report(args: argparse.Namespace) -> int:
    review = ReviewSet(Path(args.review_dir))
    if not review.available():
        raise SystemExit(f"kein Manifest unter {review.manifest_path}")
    store = JudgementStore(review.directory / "judgements.json", review.data.get("review_id"))
    report = build_report(review.data, store.snapshot())
    (review.directory / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    text = render_markdown(report)
    (review.directory / "report.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify(review_dir: Path, repo_root: Path, videos: bool = False) -> list[str]:
    """Prueft, ob Bilder, Lauf und (optional) Quellvideos zum Manifest passen.

    Liefert die Liste der Abweichungen; leer heisst: alles, worauf sich die
    Urteile beziehen, ist bytegleich vorhanden. Fehlt der Lauf, wird das
    gemeldet, nicht uebergangen.
    """
    review = ReviewSet(review_dir)
    manifest = review.data
    problems: list[str] = []
    for item in manifest["items"]:
        for frame in item["frames"] + item.get("ladder", []):
            path = review_dir / frame["file"]
            if not path.is_file():
                problems.append(f"Bild fehlt: {frame['file']}")
            elif _sha256(path) != frame["sha256"]:
                problems.append(f"Bild weicht ab: {frame['file']}")
    run_dir = repo_root / manifest["run_dir"]
    for name, digest in manifest["provenance_sha256"].items():
        path = run_dir / name
        if not path.is_file():
            problems.append(f"Laufdatei fehlt: {manifest['run_dir']}/{name}")
        elif _sha256(path) != digest:
            problems.append(f"Laufdatei weicht ab: {manifest['run_dir']}/{name}")
    if videos:
        for name, digest in manifest["video_sha256"].items():
            path = repo_root / name
            if not path.is_file():
                problems.append(f"Quellvideo fehlt: {name}")
            elif _sha256(path) != digest:
                problems.append(f"Quellvideo weicht ab: {name}")
    judgements = review_dir / "judgements.json"
    if judgements.is_file():
        data = json.loads(judgements.read_text(encoding="utf-8"))
        if data.get("review_id") != manifest.get("review_id"):
            problems.append("judgements.json gehoert zu einer anderen Stichprobe")
        ids = {i["item_id"] for i in manifest["items"]}
        problems += [f"Urteil ohne Track im Manifest: {k}" for k in data.get("items", {}) if k not in ids]
    return problems


def cmd_verify(args: argparse.Namespace) -> int:
    review_dir = Path(args.review_dir)
    problems = verify(review_dir, HERE.parent, videos=args.videos)
    manifest = ReviewSet(review_dir).data
    frames = sum(len(i["frames"]) + len(i.get("ladder", [])) for i in manifest["items"])
    print(f"{manifest['review_id']}: {len(manifest['items'])} Tracks, {frames} Bilder, "
          f"{len(manifest['provenance_sha256'])} Laufdateien"
          + (f", {len(manifest['video_sha256'])} Quellvideos" if args.videos else ", Quellvideos nicht geprueft"))
    for problem in problems:
        print("  " + problem)
    print("OK" if not problems else f"{len(problems)} Abweichung(en)")
    return 0 if not problems else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    rep = sub.add_parser("report", help="Auswertung schreiben (report.json, report.md)")
    rep.add_argument("--review-dir", default=str(DEFAULT_REVIEW_DIR))
    rep.set_defaults(func=cmd_report)
    ver = sub.add_parser("verify", help="Bilder, Lauf und optional Quellvideos gegen das Manifest pruefen")
    ver.add_argument("--review-dir", default=str(DEFAULT_REVIEW_DIR))
    ver.add_argument("--videos", action="store_true", help="auch die Quellvideos hashen (dauert)")
    ver.set_defaults(func=cmd_verify)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
