#!/usr/bin/env python3
"""Menschliche Ground Truth für Tracks -- Ablage, Zuordnung und Auswertung.

race-vision schreibt, was es *glaubt*: eine Rolle je Track, einen Score, einen
Lebenszyklus. Dieses Modul nimmt auf, was ein Mensch *sieht*. Beides bleibt
strikt getrennt:

* Die automatischen Dateien (``debug/*.jsonl``, ``debug/*.tracks.jsonl``)
  werden **nur gelesen, nie geschrieben**. Sie sind das Messergebnis eines
  Laufs und dürfen sich nicht nachträglich ändern -- sonst ließe sich später
  nicht mehr sagen, was der Algorithmus ausgegeben hat und was ein Mensch
  korrigiert hat.
* Die menschlichen Urteile liegen in einer eigenen Datei,
  ``review/track_ground_truth.json``.

Was nicht bewertet wurde, ist kein Fehler
-----------------------------------------

Das ist die wichtigste Regel hier. Eine Sichtung darf jederzeit abgebrochen
werden, und ein Video darf zu drei Prozent gesichtet sein. Daraus folgt:

* Ein Track ohne menschliches Urteil ist ``nicht bewertet`` -- weder richtig
  noch falsch. Er geht in keine Quote ein.
* Ein nicht gesichteter Zeitbereich erzeugt keine verpassten Athleten.
* ``Athlete fehlt`` zählt nur, wo ein Mensch ausdrücklich hingesehen und es
  vermerkt hat.
* Es gibt keine Warnung, weil eine Sichtung unvollständig ist. Unvollständig
  ist der Normalfall.

Deshalb trägt jede Sitzung einen Abdeckungsgrad (``partial`` / ``complete``)
und optional die tatsächlich gesichteten Zeitbereiche.
"""

from __future__ import annotations

import json
import os
import threading
from bisect import bisect_right
from datetime import datetime, timezone
from pathlib import Path

# --------------------------------------------------------------------------
# Vokabular
# --------------------------------------------------------------------------

#: Wie ein Mensch eine Person einstuft. Bewusst grob: für die Ground Truth
#: zählt nur, ob race-vision die Person als Sportler behandeln sollte.
#: Zwischen Kampfrichter, Helfer und Zuschauer zu unterscheiden, ist hier
#: keine Hilfe -- alle drei sind "kein Athlet".
HUMAN_ROLES = ("athlete", "not_athlete", "unclear")

#: Ein Trackfehler ist etwas anderes als eine falsche Rolle: die Person kann
#: richtig eingestuft und die Spur trotzdem kaputt sein. Deshalb ein eigenes
#: Feld und keine vierte Rolle.
TRACK_ERRORS = ("id_switch", "merged", "split", "wrong_box", "other")

COVERAGE = ("partial", "complete")

DEFAULT_COVERAGE = "partial"


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


# --------------------------------------------------------------------------
# Trackdaten eines Laufs (nur lesend)
# --------------------------------------------------------------------------


class TrackData:
    """Die automatischen Ergebnisse zu einem Debugvideo.

    Gelesen werden die beiden Dateien, die ``python3 -m racevision`` neben dem
    Debugvideo ablegt:

    ``<stem>.tracks.jsonl``
        eine Zeile je abgeschlossenem Track -- Rolle, Score, Lebenszyklus.

    ``<stem>.jsonl``
        eine Zeile je Beobachtung -- Box, Bildnummer, Zeitstempel.

    Zwei Zeitachsen
    ---------------

    Das Debugvideo hat **ein Bild je ausgewertetem Bild** und läuft mit der
    Detection Cadence, typischerweise 10 fps. Der Zeitstempel in den
    Beobachtungen ist dagegen die Position im **Quellvideo**. Bei einer Quelle
    mit schwankender Bildrate laufen die beiden auseinander -- Sekunde 78 im
    Debugvideo kann Sekunde 130 in der Aufnahme sein.

    Verbindendes Element ist deshalb immer die **Bildnummer**, nie die Zeit.

    Sparsam im Speicher
    -------------------

    Ein Volllauf hat leicht hunderttausend Beobachtungen. Die als Python-Dicts
    vorzuhalten kostet ein Vielfaches der Datei; gespeichert wird deshalb je
    Beobachtung ein flaches Tupel, und die Dict-Form entsteht erst fuer das
    eine Bild, das gerade gebraucht wird.
    """

    def __init__(self, video: Path, root: Path):
        self.video = video
        self.root = root
        self.stem = video.with_suffix("")
        self.tracks: dict[int, dict] = {}
        self.spans: list[tuple[int, int, int]] = []   # (track_id, erstes, letztes Bild)
        self.frames = 0
        self.fps = 0.0
        self.source_hint = ""
        # Bildnummer -> Liste flacher Tupel
        # (track_id, x1, y1, x2, y2, confidence, state, cls)
        self._by_frame: dict[int, list[tuple]] = {}
        self._frame_time: dict[int, float] = {}
        self._frame_numbers: list[int] = []
        self._loaded = False

    # -- Vorhandensein -----------------------------------------------------

    @property
    def summary_path(self) -> Path:
        return Path(str(self.stem) + ".tracks.jsonl")

    @property
    def observation_path(self) -> Path:
        return Path(str(self.stem) + ".jsonl")

    def available(self) -> bool:
        return self.summary_path.is_file() and self.observation_path.is_file()

    # -- Laden -------------------------------------------------------------

    def load(self) -> "TrackData":
        if self._loaded:
            return self
        self._loaded = True
        if not self.available():
            return self

        for line in self.summary_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            self.tracks[int(row["track_id"])] = row

        first: dict[int, int] = {}
        last: dict[int, int] = {}
        with self.observation_path.open(encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                frame = int(row["frame"])
                track_id = int(row["track_id"])
                bbox = row.get("bbox") or [0.0, 0.0, 0.0, 0.0]
                self._by_frame.setdefault(frame, []).append(
                    (
                        track_id,
                        float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]),
                        float(row.get("confidence", 0.0)),
                        row.get("state", "provisional"),
                        row.get("class", "person"),
                    )
                )
                self._frame_time[frame] = float(row.get("timestamp", 0.0))
                first.setdefault(track_id, frame)
                last[track_id] = frame
                self.frames = max(self.frames, frame + 1)

        self.spans = sorted(
            (track_id, first[track_id], last[track_id]) for track_id in first
        )
        self._frame_numbers = sorted(self._frame_time)
        return self

    # -- Zugriff -----------------------------------------------------------

    @staticmethod
    def _expand(frame: int, timestamp: float, row: tuple) -> dict:
        track_id, x1, y1, x2, y2, confidence, state, cls = row
        return {
            "timestamp": timestamp,
            "track_id": track_id,
            "class": cls,
            "confidence": confidence,
            "bbox": [x1, y1, x2, y2],
            "frame": frame,
            "state": state,
        }

    def observations_at(self, frame: int) -> list[dict]:
        self.load()
        frame = int(frame)
        timestamp = self._frame_time.get(frame, 0.0)
        return [self._expand(frame, timestamp, row) for row in self._by_frame.get(frame, [])]

    def observation_for(self, track_id: int, frame: int) -> dict | None:
        """Beobachtung eines Tracks in einem Bild, sonst die zeitlich nächste.

        Beim Bewerten steht das Video selten exakt auf einem Bild, in dem der
        Track vorkommt. Statt dann nichts zu speichern, wird die nächste
        Beobachtung desselben Tracks genommen -- die Box gehört so oder so zu
        dieser Person.
        """
        self.load()
        frame = int(frame)
        track_id = int(track_id)
        for row in self._by_frame.get(frame, []):
            if row[0] == track_id:
                return self._expand(frame, self._frame_time.get(frame, 0.0), row)

        # Sonst die zeitlich naechste Beobachtung desselben Tracks. Das ist der
        # Normalfall, wenn ein Track ueber die Trackliste ausgewaehlt wird,
        # ohne dass das Video genau auf einem seiner Bilder steht.
        best_frame = None
        for other in self._by_frame:
            if best_frame is not None and abs(other - frame) >= abs(best_frame - frame):
                continue
            if any(row[0] == track_id for row in self._by_frame[other]):
                best_frame = other
        if best_frame is None:
            return None
        for row in self._by_frame[best_frame]:
            if row[0] == track_id:
                return self._expand(
                    best_frame, self._frame_time.get(best_frame, 0.0), row
                )
        return None

    def time_of(self, frame: int) -> float | None:
        """Quellzeitpunkt eines Bildes, sonst der des letzten Bildes davor.

        Nicht jedes Bild des Debugvideos enthält eine Beobachtung; in einer
        Lücke gilt der zuletzt bekannte Quellzeitpunkt. Umgerechnet wird nie:
        Debugzeit und Quellzeit laufen auseinander (siehe Klassendoku).
        """
        self.load()
        frame = int(frame)
        exact = self._frame_time.get(frame)
        if exact is not None:
            return exact
        index = bisect_right(self._frame_numbers, frame)
        if index == 0:
            return None
        return self._frame_time[self._frame_numbers[index - 1]]

    def active_ids(self, frame: int) -> list[int]:
        self.load()
        return [row[0] for row in self._by_frame.get(int(frame), [])]

    def to_payload(self) -> dict:
        """Kompakte Fassung für die Oberfläche.

        Die Beobachtungen selbst werden **nicht** mitgeschickt: ein Volllauf
        hat davon mehrere hunderttausend. Es genügen die Zusammenfassungen und
        je Track die Bildnummern, zwischen denen er vorkommt; die Boxen holt
        die Oberfläche bildweise nach, wenn sie gebraucht werden.
        """
        self.load()
        return {
            "has_tracks": bool(self.tracks),
            "frames": self.frames,
            "fps": self.fps,
            "source_hint": self.source_hint,
            "tracks": {
                str(track_id): {
                    "track_id": track_id,
                    "role": row.get("role", "unknown"),
                    "role_score": row.get("role_score", 0.0),
                    "state": row.get("state", "provisional"),
                    "first_seen": row.get("first_seen"),
                    "last_seen": row.get("last_seen"),
                    "duration": row.get("duration"),
                    "detections": row.get("number_of_detections"),
                }
                for track_id, row in sorted(self.tracks.items())
            },
            "spans": [[t, a, b] for t, a, b in self.spans],
        }


# --------------------------------------------------------------------------
# Ablage
# --------------------------------------------------------------------------


class GroundTruthStore:
    """Hält die menschlichen Urteile und schreibt sie atomar.

    Aufbau je Sitzung -- eine Sitzung ist ein gesichtetes Debugvideo::

        {
          "version": 1,
          "sessions": {
            "debug/m2.1-A-crosslauf-sport.mp4": {
              "source_video": "crosslauf/finish-live/....mp4",
              "coverage": "partial",
              "reviewed_ranges": [{"from": 120.0, "to": 190.0}],
              "tracks": { "47": { ... } },
              "missing_athletes": [ { "t": 132.5, ... } ]
            }
          }
        }

    Die Identität eines Urteils ist **nicht** allein die Track-Kennung. Eine
    spätere Fassung des Trackers vergibt andere Nummern; gespeichert werden
    deshalb zusätzlich Quellvideo, Zeitstempel und Box. Damit lässt sich ein
    Urteil auch dann wiederfinden, wenn aus ID 47 später ID 51 wird.
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> dict:
        if not self.path.exists():
            return {"version": 1, "sessions": {}}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise SystemExit(f"{self.path} ist nicht lesbar: {exc}")
        data.setdefault("version", 1)
        data.setdefault("sessions", {})
        return data

    def _save_locked(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(
            json.dumps(self._data, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp, self.path)

    def _session_locked(self, video: str) -> dict:
        session = self._data["sessions"].setdefault(video, {})
        # ``coverage`` wird hier bewusst **nicht** vorbelegt. Sonst liesse sich
        # ein ausdruecklich gewaehltes "teilweise" nicht von "nie angefasst"
        # unterscheiden -- und das Aufraeumen wuerde es wieder wegwerfen.
        session.setdefault("tracks", {})
        session.setdefault("missing_athletes", [])
        session.setdefault("reviewed_ranges", [])
        return session

    # -- Lesen -------------------------------------------------------------

    def snapshot(self) -> dict:
        with self._lock:
            return json.loads(json.dumps(self._data["sessions"]))

    def session(self, video: str) -> dict:
        with self._lock:
            return json.loads(json.dumps(self._data["sessions"].get(video, {})))

    # -- Schreiben ---------------------------------------------------------

    def set_track(
        self,
        video: str,
        track_id: int,
        human_role: str,
        track_error: str | None = None,
        note: str = "",
        observation: dict | None = None,
        automatic: dict | None = None,
        source_video: str = "",
    ) -> dict:
        """Legt ein Urteil an oder ändert ein vorhandenes.

        Ein Track wird **einmal** bewertet, nicht Bild für Bild. Eine zweite
        Bewertung desselben Tracks ersetzt die erste, sie kommt nicht dazu --
        deshalb ist der Schlüssel die Track-Kennung.
        """
        if human_role not in HUMAN_ROLES:
            raise ValueError(f"unbekannte Rolle: {human_role}")
        if track_error not in (None, "") and track_error not in TRACK_ERRORS:
            raise ValueError(f"unbekannter Trackfehler: {track_error}")

        with self._lock:
            session = self._session_locked(video)
            if source_video:
                session["source_video"] = source_video

            key = str(int(track_id))
            entry = session["tracks"].get(key)
            created = entry.get("created_at") if entry else now_iso()

            entry = {
                "track_id": int(track_id),
                "human_role": human_role,
                "track_error": track_error or None,
                "note": note or "",
                "created_at": created,
                "updated_at": now_iso(),
            }
            if observation:
                entry["t"] = round(float(observation.get("timestamp", 0.0)), 3)
                entry["frame"] = int(observation.get("frame", 0))
                entry["bbox"] = [round(float(v), 1) for v in observation.get("bbox", [])]
            if automatic:
                entry["automatic_role"] = automatic.get("role")
                entry["automatic_role_score"] = automatic.get("role_score")
                entry["track_state"] = automatic.get("state")

            session["tracks"][key] = entry
            session["updated_at"] = now_iso()
            self._save_locked()
            return json.loads(json.dumps(entry))

    def delete_track(self, video: str, track_id: int) -> dict:
        with self._lock:
            session = self._data["sessions"].get(video)
            if not session:
                return {}
            session.get("tracks", {}).pop(str(int(track_id)), None)
            session["updated_at"] = now_iso()
            self._prune_locked(video)
            self._save_locked()
            return json.loads(json.dumps(self._data["sessions"].get(video, {})))

    def add_missing_athlete(
        self,
        video: str,
        t: float,
        note: str = "",
        position: tuple[float, float] | None = None,
        source_video: str = "",
        source_t: float | None = None,
    ) -> dict:
        """Vermerkt: hier ist ein Sportler, für den es keinen brauchbaren Track gibt.

        Das ist eine andere Fehlerklasse als eine falsche Rolle -- hier hat
        nicht die Einschätzung versagt, sondern Erkennung oder Tracking. Sie
        zählt nur, weil ein Mensch an dieser Stelle ausdrücklich hingesehen
        hat.
        """
        with self._lock:
            session = self._session_locked(video)
            if source_video:
                session["source_video"] = source_video
            entry = {
                "t": round(float(t), 2),
                "note": note or "",
                "created_at": now_iso(),
            }
            if source_t is not None:
                entry["source_t"] = round(float(source_t), 3)
            if position:
                entry["x"] = round(float(position[0]), 4)
                entry["y"] = round(float(position[1]), 4)
            session["missing_athletes"].append(entry)
            session["missing_athletes"].sort(key=lambda m: m["t"])
            session["updated_at"] = now_iso()
            self._save_locked()
            return json.loads(json.dumps(session))

    def delete_missing_athlete(self, video: str, t: float) -> dict:
        with self._lock:
            session = self._data["sessions"].get(video)
            if not session:
                return {}
            session["missing_athletes"] = [
                m for m in session.get("missing_athletes", [])
                if abs(float(m["t"]) - float(t)) >= 0.005
            ]
            session["updated_at"] = now_iso()
            self._prune_locked(video)
            self._save_locked()
            return json.loads(json.dumps(self._data["sessions"].get(video, {})))

    def set_coverage(
        self,
        video: str,
        coverage: str | None = None,
        note: str | None = None,
        source_video: str = "",
    ) -> dict:
        if coverage is not None and coverage not in COVERAGE:
            raise ValueError(f"unbekannter Abdeckungsgrad: {coverage}")
        with self._lock:
            session = self._session_locked(video)
            if coverage is not None:
                session["coverage"] = coverage
            if note is not None:
                session["note"] = note
            if source_video:
                session["source_video"] = source_video
            session["updated_at"] = now_iso()
            self._prune_locked(video)
            self._save_locked()
            return json.loads(json.dumps(self._data["sessions"].get(video, {})))

    def add_reviewed_range(self, video: str, start: float, end: float) -> dict:
        """Merkt einen tatsächlich gesichteten Zeitbereich.

        Überlappende Bereiche werden zusammengelegt, damit die Liste nicht bei
        jedem Hin- und Herspringen wächst.
        """
        low, high = sorted((float(start), float(end)))
        with self._lock:
            session = self._session_locked(video)
            ranges = [
                (float(r["from"]), float(r["to"])) for r in session["reviewed_ranges"]
            ]
            ranges.append((low, high))
            ranges.sort()
            merged: list[list[float]] = []
            for begin, stop in ranges:
                if merged and begin <= merged[-1][1] + 0.5:
                    merged[-1][1] = max(merged[-1][1], stop)
                else:
                    merged.append([begin, stop])
            session["reviewed_ranges"] = [
                {"from": round(a, 2), "to": round(b, 2)} for a, b in merged
            ]
            session["updated_at"] = now_iso()
            self._save_locked()
            return json.loads(json.dumps(session))

    def _prune_locked(self, video: str) -> None:
        """Leere Sitzungen wieder entfernen.

        Wie bei den Videobewertungen: die Datei soll nur enthalten, wo
        tatsächlich jemand hingesehen hat.
        """
        session = self._data["sessions"].get(video)
        if session is None:
            return
        if (
            not session.get("tracks")
            and not session.get("missing_athletes")
            and not session.get("reviewed_ranges")
            and not session.get("note")
            # Ein ausdruecklich gesetzter Sichtungsgrad ist selbst eine Aussage
            # -- auch "teilweise", und auch ohne ein einziges Urteil.
            and "coverage" not in session
        ):
            del self._data["sessions"][video]


# --------------------------------------------------------------------------
# Auswertung
# --------------------------------------------------------------------------


def effective_coverage(session: dict | None) -> str | None:
    """Der Sichtungsgrad, wie ihn die Oberflaeche zeigt.

    Drei Zustaende, und sie haengen **allein** am gespeicherten Wert, nie an
    der Zahl bewerteter Tracks:

    ``None``        keine Sitzung -- nicht gesichtet
    ``partial``     es gibt eine Sitzung, ausdruecklich oder durch Bewerten
    ``complete``    ausdruecklich als vollstaendig gesichtet markiert

    Ein Video kann vollstaendig gesichtet sein und trotzdem unbewertete Tracks
    enthalten. Das ist kein Widerspruch und kein Fehler.
    """
    if not session:
        return None
    return session.get("coverage") or DEFAULT_COVERAGE


def evaluate(session: dict, tracks: dict | None = None) -> dict:
    """Stellt menschliches Urteil und automatische Rolle gegenüber.

    Gezählt wird **ausschließlich**, was ein Mensch bewertet hat:

    ===========================  =========================  ==================
    automatisch                  menschlich                 zählt als
    ===========================  =========================  ==================
    ``athlete``                  ``athlete``                true positive
    ``athlete``                  ``not_athlete``            false positive
    nicht ``athlete``            ``athlete``                verpasster Athlet
    beliebig                     ``unclear``                gar nicht
    ===========================  =========================  ==================

    ``Athlete fehlt`` wird **getrennt** ausgewiesen und geht nicht in den
    Recall ein: dort hat nicht die Rolleneinschätzung versagt, sondern
    Erkennung oder Tracking. Die beiden Fehlerklassen zu vermischen würde
    verdecken, woran zu arbeiten ist.

    Nicht bewertete Tracks erscheinen als Zahl, nie als Fehler.
    """
    tracks = tracks or {}
    judged = session.get("tracks", {}) or {}

    counters = {
        "true_positive": 0,
        "false_positive": 0,
        "missed_athlete": 0,
        "true_negative": 0,
        "unclear": 0,
        "track_errors": 0,
    }
    error_kinds: dict[str, int] = {}
    human = {"athlete": 0, "not_athlete": 0, "unclear": 0}

    for key, entry in judged.items():
        role = entry.get("human_role")
        if role in human:
            human[role] += 1
        if entry.get("track_error"):
            counters["track_errors"] += 1
            kind = entry["track_error"]
            error_kinds[kind] = error_kinds.get(kind, 0) + 1

        if role == "unclear":
            counters["unclear"] += 1
            continue

        automatic = entry.get("automatic_role")
        if automatic is None:
            automatic = (tracks.get(str(key)) or {}).get("role")

        if role == "athlete":
            if automatic == "athlete":
                counters["true_positive"] += 1
            else:
                counters["missed_athlete"] += 1
        elif role == "not_athlete":
            if automatic == "athlete":
                counters["false_positive"] += 1
            else:
                counters["true_negative"] += 1

    missing = len(session.get("missing_athletes", []) or [])

    reviewed = len(judged)
    total = len(tracks)
    # Nicht bewertet heisst nicht bewertet. Kein Fehler, keine Warnung.
    unreviewed = max(0, total - reviewed) if total else 0

    tp = counters["true_positive"]
    fp = counters["false_positive"]
    fn = counters["missed_athlete"]
    precision = tp / (tp + fp) if (tp + fp) else None
    recall = tp / (tp + fn) if (tp + fn) else None

    return {
        "coverage": effective_coverage(session),
        "reviewed_ranges": session.get("reviewed_ranges", []),
        "tracks_total": total,
        "tracks_reviewed": reviewed,
        "tracks_unreviewed": unreviewed,
        "human": human,
        "counters": counters,
        "track_error_kinds": error_kinds,
        "missing_athletes": missing,
        # Bewusst None statt 0, wenn es nichts zu rechnen gibt -- eine 0 %
        # Precision ohne eine einzige Bewertung waere eine Falschaussage.
        "precision": None if precision is None else round(precision, 4),
        "recall": None if recall is None else round(recall, 4),
        "basis": (
            "nur manuell bewertete Tracks; nicht bewertete Tracks und nicht "
            "gesichtete Zeitbereiche gehen nicht ein"
        ),
    }
