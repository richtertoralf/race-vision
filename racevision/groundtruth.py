"""Menschliche Track-Label aus M2.2 -- als Evaluationsschicht, nicht als Tor.

Zwei Saetze, die alles Weitere bestimmen:

**Im Livebetrieb gibt es keinen Menschen.** Kein produktiver Pfad von
race-vision darf von ``human_role`` oder von ``track_ground_truth.json``
abhaengen. Die Kette bleibt:

    confirmed track -> automatische Athlete-Einstufung -> BIB-Eignung
    -> Kandidatenframes

Lokalisierung/OCR sind geplante Folgestufen. Die obige Standardpolicy steuert
Rechenaufwand, keine Consumer-Verwendbarkeit einer BIB-Beobachtung.

Dieses Modul haengt sich **daneben**, nicht dazwischen. Ohne
Ground-Truth-Datei laeuft M3a unveraendert; mit ihr kommen zusaetzliche
Kennzahlen, eine Referenzgruppe und ein Vergleich automatisch gegen
menschlich dazu.

**Ein menschliches Urteil ist ein Track-Label, kein Frame-Label.** Wenn
jemand einen Track als ``athlete`` markiert, heisst das: *diese verfolgte
Person ist ein Athlet* -- fuer den **ganzen** Track. Es heisst ausdruecklich
nicht, dass der angeklickte Moment fuer eine Startnummer besonders geeignet
waere. Geklickt wird irgendwann, waehrend die Spur stabil sichtbar ist; der
Track laeuft davor und danach oft noch Sekunden weiter, und die besten Bilder
fuer eine Startnummer liegen fast immer spaeter.

Zeitpunkt, Bildnummer und Box eines Urteils sind deshalb hier ausschliesslich

    Identitaetsanker + Provenienz

fuer die Frage "welchen Track hat der Mensch bewertet?" -- und **niemals** ein
Kandidat fuer die Startnummernerkennung. Die Auswahl der Kandidatenframes in
``bib.py`` bekommt den Anker gar nicht erst zu sehen.

Die Datei selbst wird nur gelesen. Gesichtet wird im Review-Player des
Original-Checkouts; dort liegt die Wahrheit, und dorthin schreibt M3a nie.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field, replace

# Wofuer ein Urteil stehen kann. Deckungsgleich mit ``review/groundtruth.py``;
# bewusst hier noch einmal genannt, damit dieses Modul nicht vom
# Sichtungswerkzeug abhaengt.
ATHLETE = "athlete"
NOT_ATHLETE = "not_athlete"
UNCLEAR = "unclear"

# ``unclear`` heisst: der Mensch konnte es nicht entscheiden. Das ist weder ein
# Ja noch ein Nein, und es darf in keine Quote eingehen -- weder als Treffer
# noch als Fehler.
EXCLUDED_FROM_BIB = (NOT_ATHLETE, UNCLEAR)

DIRECT = "m2.2_review"
MIGRATED = "migrated_from_m2"

# Toleranz des Boxvergleichs bei der Migration. Bewusst so eng, dass nur eine
# bitgleiche Erkennung durchkommt: M2.1 hat Detektor, Duplikatpruefung und
# Tracker nicht angefasst, die Erkennungen sind dieselben Zahlen. Wer hier
# grosszuegig wird, migriert irgendwann den Nachbarn.
MATCH_TOLERANCE_PX = 0.15


def file_digest(path: str) -> str:
    """SHA-256 einer Datei -- damit nachweisbar bleibt, was gelesen wurde."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


@dataclass(frozen=True)
class Label:
    """Ein menschliches Urteil ueber **einen ganzen Track**.

    ``anchor_*`` beschreibt den Moment, in dem geurteilt wurde. Es ist der
    Nachweis, *welcher* Track gemeint war -- nicht der Moment, in dem eine
    Startnummer gesucht werden soll.
    """

    track_id: int
    human_role: str
    anchor_t: float
    anchor_frame: int | None = None
    anchor_bbox: tuple[float, ...] | None = None

    origin: str = DIRECT
    source_review_video: str = ""
    source_track_id: int | None = None
    target_run: str = ""
    match_method: str = "direct"
    match_tolerance_px: float | None = None
    note: str = ""

    def to_dict(self) -> dict:
        out = {
            "track_id": self.track_id,
            "human_role": self.human_role,
            "label_origin": self.origin,
            "source_review_video": self.source_review_video,
            "target_run": self.target_run,
            "match_method": self.match_method,
            # Ausdruecklich als Anker benannt, damit niemand auf die Idee
            # kommt, daraus einen BIB-Zeitpunkt zu lesen.
            "review_anchor_t": round(self.anchor_t, 3),
            "review_anchor_frame": self.anchor_frame,
            "review_anchor_bbox": (
                [round(float(v), 1) for v in self.anchor_bbox]
                if self.anchor_bbox else None
            ),
        }
        if self.source_track_id is not None:
            out["source_track_id"] = self.source_track_id
        if self.match_tolerance_px is not None:
            out["match_tolerance_px"] = self.match_tolerance_px
        if self.note:
            out["note"] = self.note
        return out


@dataclass
class Unresolved:
    """Ein Urteil, das **nicht** uebertragen wurde -- mit Grund."""

    source_track_id: int
    human_role: str
    anchor_t: float
    reason: str
    candidates: list[int] = field(default_factory=list)

    @property
    def is_duplicate(self) -> bool:
        """Kein Problem, sondern eine Dublette: das Urteil gibt es schon."""
        return "traegt bereits dasselbe Urteil" in self.reason

    def to_dict(self) -> dict:
        out = {
            "source_track_id": self.source_track_id,
            "human_role": self.human_role,
            "review_anchor_t": round(self.anchor_t, 3),
            "reason": self.reason,
        }
        if self.candidates:
            out["candidate_track_ids"] = sorted(self.candidates)
        return out


class GroundTruthError(RuntimeError):
    pass


# -- Lesen --------------------------------------------------------------------


def load_session(path: str, session_key: str) -> tuple[dict[int, Label], dict]:
    """Liest die Urteile **einer** Sichtungssitzung. Nur lesend.

    ``session_key`` ist das Debugvideo, an dem gesichtet wurde. Die
    Track-Kennungen gelten ausschliesslich innerhalb genau dieses Laufs.
    """
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    sessions = data.get("sessions", {})
    session = sessions.get(session_key)
    if session is None:
        known = "\n  ".join(sorted(sessions)) or "(keine)"
        raise GroundTruthError(
            f"'{session_key}' steht nicht in {path}.\nGesichtet wurde:\n  {known}"
        )
    labels: dict[int, Label] = {}
    for key, entry in session.get("tracks", {}).items():
        track_id = int(key)
        labels[track_id] = Label(
            track_id=track_id,
            human_role=str(entry.get("human_role")),
            anchor_t=float(entry.get("t", 0.0)),
            anchor_frame=(
                int(entry["frame"]) if entry.get("frame") is not None else None
            ),
            anchor_bbox=(
                tuple(float(v) for v in entry["bbox"]) if entry.get("bbox") else None
            ),
            origin=DIRECT,
            source_review_video=session_key,
            target_run=session_key,
            match_method="direct",
        )
    return labels, session


def sessions_in(path: str) -> dict[str, dict]:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle).get("sessions", {})


def verify(labels: dict[int, Label], observations: dict[int, list[dict]]) -> list[str]:
    """Prueft, ob die Urteile wirklich zu **dieser** Lauf-Ausgabe gehoeren.

    M2.2 speichert zu jedem Urteil Zeitpunkt, Bildnummer und Box -- gerade
    weil Track-Kennungen zwischen Laeufen nicht stabil sind. Passt die
    gespeicherte Box zur Box desselben Tracks zum selben Zeitpunkt, ist es
    derselbe Lauf. Passt sie nicht, wird nichts zurechtgebogen.
    """
    problems: list[str] = []
    for track_id, label in sorted(labels.items()):
        stamp = round(label.anchor_t, 3)
        rows = observations.get(track_id, [])
        match = next((r for r in rows if round(r["timestamp"], 3) == stamp), None)
        if match is None:
            problems.append(
                f"Track {track_id}: zur bewerteten Zeit {stamp:.3f} s gibt es in "
                f"dieser Ausgabe keine Beobachtung"
            )
            continue
        if label.anchor_bbox and any(
            abs(float(a) - float(b)) > MATCH_TOLERANCE_PX
            for a, b in zip(match["bbox"], label.anchor_bbox)
        ):
            problems.append(
                f"Track {track_id} bei {stamp:.3f} s: Box {match['bbox']} weicht "
                f"von der bewerteten Box {list(label.anchor_bbox)} ab"
            )
        if label.anchor_frame is not None and int(match["frame"]) != label.anchor_frame:
            problems.append(
                f"Track {track_id} bei {stamp:.3f} s: Bild {match['frame']} statt "
                f"bewertetem Bild {label.anchor_frame}"
            )
    return problems


# -- Migration M2 -> M2.1 -----------------------------------------------------


def migrate(
    source_labels: dict[int, Label],
    source_review_video: str,
    target_run: str,
    target_observations: dict[int, list[dict]],
    target_states: dict[int, str],
    existing: dict[int, Label] | None = None,
    tolerance: float = MATCH_TOLERANCE_PX,
) -> tuple[dict[int, Label], list[Unresolved]]:
    """Uebertraegt Urteile eines M2-Laufs auf den M2.1-Lauf derselben Szene.

    Uebertragen wird das **Track-Label**, nicht der Bewertungszeitpunkt. Aus
    "M2 Track 17 ist ein Athlet" wird "M2.1 Track 22 ist ein Athlet" -- fuer
    den ganzen Track 22. Wo M3a danach seine Kandidatenframes hernimmt,
    entscheidet es selbst und ohne den Anker.

    Uebertragen wird nur bei vollstaendiger Eindeutigkeit:

    1. zum Ankerzeitpunkt gibt es im Ziel-Lauf ueberhaupt Beobachtungen,
    2. genau **eine** davon hat innerhalb der Toleranz dieselbe Box,
    3. der Ziel-Track ist ``confirmed``,
    4. kein zweites Urteil beansprucht denselben Ziel-Track,
    5. ein bereits vorhandenes direktes Urteil widerspricht nicht.

    Faellt eine Bedingung aus, wird nicht migriert, sondern gemeldet. Keine
    Naechster-Nachbar-Suche, keine grosszuegige IoU, keine Vermutung ueber
    aehnliche Kennungen.
    """
    existing = existing or {}

    # Beobachtungen einmal nach Zeitpunkt umschluesseln.
    by_time: dict[float, list[tuple[int, dict]]] = {}
    for track_id, rows in target_observations.items():
        for row in rows:
            by_time.setdefault(round(row["timestamp"], 3), []).append((track_id, row))

    migrated: dict[int, Label] = {}
    unresolved: list[Unresolved] = []
    claimed: dict[int, int] = {}   # Ziel-Track -> Quell-Track

    for source_id, label in sorted(source_labels.items()):
        stamp = round(label.anchor_t, 3)
        report = lambda reason, cands=(): unresolved.append(  # noqa: E731
            Unresolved(source_id, label.human_role, label.anchor_t, reason, list(cands))
        )

        if label.anchor_bbox is None:
            report("kein Ankerkasten gespeichert")
            continue
        rows = by_time.get(stamp, [])
        if not rows:
            report("im Ziel-Lauf gibt es zu diesem Zeitpunkt keine Beobachtung")
            continue

        hits = [
            track_id for track_id, row in rows
            if all(
                abs(float(a) - float(b)) <= tolerance
                for a, b in zip(row["bbox"], label.anchor_bbox)
            )
        ]
        if not hits:
            report("keine Box stimmt innerhalb der Toleranz ueberein",
                   [t for t, _ in rows])
            continue
        if len(set(hits)) > 1:
            report("mehrdeutig: mehrere Tracks passen", hits)
            continue

        target_id = hits[0]
        state = target_states.get(target_id)
        if state != "confirmed":
            report(f"Ziel-Track {target_id} ist '{state or 'unbekannt'}', "
                   f"nicht confirmed", [target_id])
            continue
        if target_id in claimed and claimed[target_id] != source_id:
            report(f"Ziel-Track {target_id} ist schon von Quell-Track "
                   f"{claimed[target_id]} beansprucht", [target_id])
            continue
        prior = existing.get(target_id)
        if prior is not None and prior.human_role != label.human_role:
            report(f"widerspricht der vorhandenen Bewertung "
                   f"'{prior.human_role}' von Track {target_id}", [target_id])
            continue
        if prior is not None:
            # Das vorhandene Urteil bleibt stehen -- ein direktes ist die
            # staerkere Aussage, ein frueher migriertes das aeltere Recht.
            # Trotzdem protokollieren: sonst schliesst die Rechnung nicht,
            # und still verschwundene Bewertungen sind das Letzte, was man
            # in einem Ground-Truth-Werkzeug haben will.
            report(f"Ziel-Track {target_id} traegt bereits dasselbe Urteil "
                   f"('{prior.human_role}', {prior.origin})", [target_id])
            continue

        claimed[target_id] = source_id
        migrated[target_id] = replace(
            label,
            track_id=target_id,
            origin=MIGRATED,
            source_review_video=source_review_video,
            source_track_id=source_id,
            target_run=target_run,
            match_method="source_time+bbox_exact",
            match_tolerance_px=tolerance,
        )

    return migrated, unresolved


# -- Labeldatei ---------------------------------------------------------------


def write_labels(
    path: str,
    target_run: str,
    labels: dict[int, Label],
    unresolved: list[Unresolved],
    provenance: dict,
) -> None:
    """Schreibt die zusammengefuehrten Label in eine eigene Datei.

    Bewusst nicht zurueck in ``track_ground_truth.json``: dort steht, was ein
    Mensch tatsaechlich gesichtet hat. Ein migriertes Label ist etwas anderes,
    und es soll auch anders aussehen.
    """
    payload = {
        "version": 1,
        "target_run": target_run,
        "provenance": provenance,
        "counts": counts(labels),
        "labels": [labels[k].to_dict() for k in sorted(labels)],
        "unresolved": [u.to_dict() for u in unresolved],
    }
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def read_labels(path: str) -> tuple[dict[int, Label], dict]:
    with open(path, encoding="utf-8") as handle:
        payload = json.load(handle)
    labels: dict[int, Label] = {}
    for entry in payload.get("labels", []):
        labels[int(entry["track_id"])] = Label(
            track_id=int(entry["track_id"]),
            human_role=str(entry["human_role"]),
            anchor_t=float(entry.get("review_anchor_t", 0.0)),
            anchor_frame=entry.get("review_anchor_frame"),
            anchor_bbox=(
                tuple(entry["review_anchor_bbox"])
                if entry.get("review_anchor_bbox") else None
            ),
            origin=str(entry.get("label_origin", DIRECT)),
            source_review_video=str(entry.get("source_review_video", "")),
            source_track_id=entry.get("source_track_id"),
            target_run=str(entry.get("target_run", "")),
            match_method=str(entry.get("match_method", "direct")),
            match_tolerance_px=entry.get("match_tolerance_px"),
        )
    return labels, payload


def counts(labels: dict[int, Label]) -> dict[str, int]:
    out: dict[str, int] = {}
    for label in labels.values():
        out[label.human_role] = out.get(label.human_role, 0) + 1
        key = f"{label.human_role}/{label.origin}"
        out[key] = out.get(key, 0) + 1
    return out
