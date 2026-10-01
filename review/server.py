#!/usr/bin/env python3
"""Sichtungswerkzeug für aufgezeichnete Testvideos von race-vision.

Kleiner lokaler Webserver ohne externe Abhängigkeiten. Er findet die im
Repository liegenden Videodateien rekursiv, liefert sie mit Unterstützung für
HTTP Range Requests aus (damit Seeking im Browser funktioniert) und speichert
die Bewertungen in einer lesbaren JSON-Datei.

Start:
    python3 review/server.py
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import shutil
import sys
import subprocess
import threading
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import annotation
import bibresults
import e2e_view
import groundtruth
import holdout_review
import localization_review

VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
STATUSES = ("ungeprueft", "geeignet", "ungeeignet")
DEFAULT_STATUS = "ungeprueft"

# Verzeichnisse, die beim Suchen nach Videos übersprungen werden.
SKIP_DIRS = {".git", "__pycache__", "node_modules", "review"}

RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")

HERE = Path(__file__).resolve().parent
STATIC_DIR = HERE / "static"

# Damit "import groundtruth" auch beim Start aus einem anderen Verzeichnis
# funktioniert.
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


# --------------------------------------------------------------------------
# Persistenz
# --------------------------------------------------------------------------


class Store:
    """Hält die Bewertungen und schreibt sie atomar in eine JSON-Datei."""

    def __init__(self, path: Path):
        self.path = path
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
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(
            json.dumps(self._data, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp, self.path)

    def snapshot(self) -> dict:
        with self._lock:
            return json.loads(json.dumps(self._data["videos"]))

    def entry(self, rel: str) -> dict:
        with self._lock:
            return json.loads(json.dumps(self._data["videos"].get(rel, {})))

    def set_review(self, rel: str, status: str | None, note: str | None) -> dict:
        with self._lock:
            entry = self._data["videos"].setdefault(rel, {})
            if status is not None:
                entry["status"] = status
            if note is not None:
                entry["note"] = note
            entry["updated_at"] = now_iso()
            self._prune_locked(rel)
            self._save_locked()
            return json.loads(json.dumps(self._data["videos"].get(rel, {})))

    def add_mark(self, rel: str, t: float, note: str) -> dict:
        with self._lock:
            entry = self._data["videos"].setdefault(rel, {})
            marks = entry.setdefault("marks", [])
            marks.append({"t": round(float(t), 2), "note": note, "created_at": now_iso()})
            marks.sort(key=lambda m: m["t"])
            entry["updated_at"] = now_iso()
            self._save_locked()
            return json.loads(json.dumps(entry))

    def update_mark(self, rel: str, t: float, note: str) -> dict:
        with self._lock:
            entry = self._data["videos"].setdefault(rel, {})
            for mark in entry.get("marks", []):
                if abs(mark["t"] - float(t)) < 0.005:
                    mark["note"] = note
                    break
            entry["updated_at"] = now_iso()
            self._prune_locked(rel)
            self._save_locked()
            return json.loads(json.dumps(self._data["videos"].get(rel, {})))

    def delete_mark(self, rel: str, t: float) -> dict:
        with self._lock:
            entry = self._data["videos"].get(rel)
            if not entry:
                return {}
            marks = entry.get("marks", [])
            entry["marks"] = [m for m in marks if abs(m["t"] - float(t)) >= 0.005]
            entry["updated_at"] = now_iso()
            self._prune_locked(rel)
            self._save_locked()
            return json.loads(json.dumps(self._data["videos"].get(rel, {})))

    def _prune_locked(self, rel: str) -> None:
        """Einträge ohne Informationsgehalt wieder entfernen.

        Videos ohne Eintrag gelten als ungeprüft; so bleibt die Datei klein und
        enthält nur wirklich gesichtetes Material.
        """
        entry = self._data["videos"].get(rel)
        if entry is None:
            return
        status = entry.get("status", DEFAULT_STATUS)
        if status == DEFAULT_STATUS and not entry.get("note") and not entry.get("marks"):
            del self._data["videos"][rel]


# --------------------------------------------------------------------------
# Videosuche
# --------------------------------------------------------------------------


class Library:
    """Findet die Videodateien unterhalb des Repository-Wurzelverzeichnisses."""

    def __init__(self, root: Path, cache_path: Path | None = None):
        self.root = root
        self.cache_path = cache_path
        self._lock = threading.Lock()
        self._durations = self._load_cache()
        self._ffprobe = shutil.which("ffprobe")

    def _load_cache(self) -> dict:
        if not self.cache_path or not self.cache_path.exists():
            return {}
        try:
            return json.loads(self.cache_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save_cache(self) -> None:
        if not self.cache_path:
            return
        try:
            tmp = self.cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._durations, indent=2), encoding="utf-8")
            os.replace(tmp, self.cache_path)
        except OSError:
            pass

    def scan(self) -> list[dict]:
        videos = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = sorted(
                d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")
            )
            for name in sorted(filenames):
                if Path(name).suffix.lower() not in VIDEO_SUFFIXES:
                    continue
                full = Path(dirpath) / name
                rel = full.relative_to(self.root).as_posix()
                try:
                    stat = full.stat()
                except OSError:
                    continue
                parts = rel.split("/")
                videos.append(
                    {
                        "path": rel,
                        "name": name,
                        "group": parts[0] if len(parts) > 1 else "(Wurzel)",
                        "subdir": "/".join(parts[1:-1]),
                        "size": stat.st_size,
                        "mtime": stat.st_mtime,
                        "duration": self.duration(rel, full, stat),
                    }
                )
        return videos

    def duration(self, rel: str, full: Path, stat: os.stat_result) -> float | None:
        """Laufzeit per ffprobe ermitteln; Ergebnis wird zwischengespeichert."""
        key = f"{rel}:{stat.st_size}"
        with self._lock:
            if key in self._durations:
                return self._durations[key]
        if not self._ffprobe:
            return None
        try:
            out = subprocess.run(
                [
                    self._ffprobe,
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    str(full),
                ],
                capture_output=True,
                text=True,
                timeout=20,
            )
            value = float(out.stdout.strip())
        except (OSError, ValueError, subprocess.SubprocessError):
            value = None
        with self._lock:
            self._durations[key] = value
            self._save_cache()
        return value

    def frame_rate(self, full: Path) -> float:
        """Bildrate einer Datei; fuer Debugvideos die Detection Cadence.

        Das Debugvideo hat genau ein Bild je ausgewertetem Bild. Aus der
        Bildrate und der Abspielposition laesst sich deshalb die Bildnummer
        berechnen -- und nur ueber die Bildnummer passen Video und
        Beobachtungen zusammen. Die Zeitstempel tun es nicht: sie gehoeren zur
        Quelle, nicht zum Debugvideo.
        """
        key = f"fps:{full}"
        with self._lock:
            if key in self._durations:
                return self._durations[key] or 0.0
        if not self._ffprobe:
            return 0.0
        try:
            out = subprocess.run(
                [
                    self._ffprobe, "-v", "error",
                    "-select_streams", "v:0",
                    "-show_entries", "stream=r_frame_rate",
                    "-of", "default=noprint_wrappers=1:nokey=1",
                    str(full),
                ],
                capture_output=True, text=True, timeout=20,
            )
            text = out.stdout.strip()
            if "/" in text:
                num, _, den = text.partition("/")
                value = float(num) / float(den) if float(den) else 0.0
            else:
                value = float(text)
        except (OSError, ValueError, subprocess.SubprocessError, ZeroDivisionError):
            value = 0.0
        with self._lock:
            self._durations[key] = value
            self._save_cache()
        return value

    def _is_output(self, rel: str) -> bool:
        """Ist dieses Video selbst eine Ausgabe des Trackers?

        Erkennbar an einer gleichnamigen Datei daneben. ``.tracks.jsonl``
        allein reicht dafuer **nicht**: aeltere Laeufe aus M1 und den ersten
        M2-Versuchen haben nur die Beobachtungen geschrieben. Genau daran ist
        ``guess_source`` frueher vorbeigelaufen und hat Debugvideos wie
        ``debug/rollski-1200s.mp4`` als Quelle vorgeschlagen.
        """
        stem = str((self.root / rel).with_suffix(""))
        return any(
            Path(stem + suffix).is_file()
            for suffix in (".tracks.jsonl", ".jsonl", ".dedup.log")
        )

    def guess_source(self, rel: str) -> str:
        """Raet das Quellvideo zu einem Debugvideo anhand des Dateinamens.

        Nur ein Vorschlag: in der Oberflaeche laesst er sich ueberschreiben.
        Die Trackdateien selbst wissen nicht, aus welcher Aufnahme sie
        stammen, und die automatischen Ausgaben werden dafuer nicht
        nachtraeglich veraendert.

        **Bei Gleichstand wird nicht geraten.** Frueher gewann der erste
        Treffer in der Verzeichnisreihenfolge -- und weil ``debug`` vor
        ``rollski`` kommt, wurde aus "m2-B-rollski-sport" der Vorschlag
        ``debug/rollski-1200s.mp4`` statt der echten Aufnahme. Der Vorschlag
        wanderte dann beim ersten Urteil in die gespeicherte Sitzung. Ein
        leeres Feld ist besser als ein falsches: es faellt auf.
        """
        stem = Path(rel).stem.lower()
        words = {w for w in re.split(r"[^a-z0-9]+", stem) if len(w) > 3}
        if not words:
            return ""
        ranked: dict[int, list[str]] = {}
        for video in self.scan():
            if video["path"] == rel or self._is_output(video["path"]):
                continue
            hits = sum(1 for w in words if w in video["path"].lower())
            if hits > 0:
                ranked.setdefault(hits, []).append(video["path"])
        if not ranked:
            return ""
        best = ranked[max(ranked)]
        return best[0] if len(best) == 1 else ""

    def resolve(self, rel: str) -> Path | None:
        """Relativen Pfad auf eine Datei innerhalb der Wurzel abbilden."""
        if not rel:
            return None
        candidate = (self.root / rel).resolve()
        try:
            candidate.relative_to(self.root)
        except ValueError:
            return None
        if not candidate.is_file():
            return None
        if candidate.suffix.lower() not in VIDEO_SUFFIXES:
            return None
        return candidate


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------


class Handler(BaseHTTPRequestHandler):
    server_version = "race-vision-review/1.0"
    protocol_version = "HTTP/1.1"

    library: Library
    store: Store
    ground_truth: groundtruth.GroundTruthStore
    bib: bibresults.BibLibrary
    loc_smoke: localization_review.SmokeLibrary
    loc_store: localization_review.LocalizationStore
    worklist: annotation.Worklist
    box_store: annotation.BibBoxStore
    # Additional annotation sets: name -> (worklist, store). The original
    # worklist above stays the default set without a name.
    annotation_sets: dict
    holdout: holdout_review.ReviewSet
    holdout_store: holdout_review.JudgementStore | None
    e2e: e2e_view.E2ELibrary

    # -- Hilfsfunktionen ---------------------------------------------------

    def log_message(self, fmt: str, *args) -> None:  # leiseres Log
        if self.path.startswith("/media/"):
            return
        super().log_message(fmt, *args)

    def send_json(self, payload, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_error_json(self, status: HTTPStatus, message: str) -> None:
        self.send_json({"error": message}, status)

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except ValueError:
            return {}

    # -- Routen ------------------------------------------------------------

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            self.serve_static("index.html")
        elif path == "/annotate":
            self.serve_static("annotate.html")
        elif path == "/holdout-review":
            self.serve_static("holdout_review.html")
        elif path == "/e2e":
            self.serve_static("e2e.html")
        elif path.startswith("/api/e2e/"):
            self.api_e2e(path[len("/api/e2e/"):], urlparse(self.path).query)
        elif path == "/api/holdout-review":
            self.api_holdout_review()
        elif path.startswith("/media-holdout-review/"):
            self.serve_holdout_review_file(unquote(path[len("/media-holdout-review/") :]))
        elif path.startswith("/static/"):
            self.serve_static(path[len("/static/") :])
        elif path == "/api/annotation/worklist":
            self.api_annotation_worklist(urlparse(self.path).query)
        elif path.startswith("/media-annotation/"):
            self.serve_annotation_file(unquote(path[len("/media-annotation/") :]))
        elif path == "/api/videos":
            self.api_videos()
        elif path == "/api/state":
            self.send_json({"videos": self.store.snapshot()})
        elif path == "/api/tracks":
            self.api_tracks(urlparse(self.path).query)
        elif path == "/api/tracks/frame":
            self.api_track_frame(urlparse(self.path).query)
        elif path == "/api/ground-truth":
            self.send_json({"sessions": self.ground_truth.snapshot()})
        elif path == "/api/ground-truth/report":
            self.api_report()
        elif path == "/api/localization":
            self.api_localization(urlparse(self.path).query)
        elif path.startswith("/media/"):
            self.serve_media(unquote(path[len("/media/") :]), body=True)
        elif path.startswith("/media-m3a/"):
            self.serve_m3a_file(unquote(path[len("/media-m3a/") :]))
        else:
            self.send_error_json(HTTPStatus.NOT_FOUND, "unbekannter Pfad")

    def do_HEAD(self) -> None:
        path = urlparse(self.path).path
        if path.startswith("/media/"):
            self.serve_media(unquote(path[len("/media/") :]), body=False)
        else:
            self.send_error_json(HTTPStatus.NOT_FOUND, "unbekannter Pfad")

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        payload = self.read_json()

        # Annotation ist an kein Video gebunden, sondern an ein einzelnes
        # M3-Crop-Bild -- die Video-Aufloesung unten passt hier nicht.
        if path == "/api/annotation/box":
            self.api_annotation_box(payload)
            return
        if path == "/api/annotation/clear":
            self.api_annotation_clear(payload)
            return
        # Ebenso der Holdout-Review: gebunden an einen Track der Stichprobe.
        if path == "/api/holdout-review/judge":
            self.api_holdout_review_judge(payload)
            return
        if path == "/api/holdout-review/clear":
            self.api_holdout_review_clear(payload)
            return

        rel = (payload.get("path") or "").strip()
        if self.library.resolve(rel) is None:
            self.send_error_json(HTTPStatus.NOT_FOUND, "Video nicht gefunden")
            return

        if path == "/api/review":
            status = payload.get("status")
            if status is not None and status not in STATUSES:
                self.send_error_json(HTTPStatus.BAD_REQUEST, "unbekannter Status")
                return
            note = payload.get("note")
            if note is not None:
                note = str(note)
            entry = self.store.set_review(rel, status, note)
            self.send_json({"path": rel, "entry": entry})

        elif path == "/api/marks/add":
            try:
                t = float(payload.get("t"))
            except (TypeError, ValueError):
                self.send_error_json(HTTPStatus.BAD_REQUEST, "t fehlt oder ist ungültig")
                return
            entry = self.store.add_mark(rel, max(0.0, t), str(payload.get("note") or ""))
            self.send_json({"path": rel, "entry": entry})

        elif path == "/api/marks/update":
            try:
                t = float(payload.get("t"))
            except (TypeError, ValueError):
                self.send_error_json(HTTPStatus.BAD_REQUEST, "t fehlt oder ist ungültig")
                return
            entry = self.store.update_mark(rel, t, str(payload.get("note") or ""))
            self.send_json({"path": rel, "entry": entry})

        elif path == "/api/marks/delete":
            try:
                t = float(payload.get("t"))
            except (TypeError, ValueError):
                self.send_error_json(HTTPStatus.BAD_REQUEST, "t fehlt oder ist ungültig")
                return
            entry = self.store.delete_mark(rel, t)
            self.send_json({"path": rel, "entry": entry})

        elif path.startswith("/api/ground-truth/"):
            self.api_ground_truth(path, payload, rel)

        elif path == "/api/localization/review":
            self.api_localization_review(payload, rel)

        else:
            self.send_error_json(HTTPStatus.NOT_FOUND, "unbekannter Pfad")

    # -- Track Review ------------------------------------------------------

    # Geparste Trackdaten je Datei. Ohne das liest der Server bei *jeder*
    # Bildabfrage die ganze Beobachtungsdatei neu ein -- bei einem Volllauf
    # sind das 16 MB und rund anderthalb Sekunden. Die Oberflaeche fragt im
    # Takt der Wiedergabe, und die Liste der aktiven Tracks hinkt dann dem
    # Video um Sekunden hinterher.
    _cache: dict[str, tuple[tuple, "groundtruth.TrackData"]] = {}
    _cache_lock = threading.Lock()
    _CACHE_SIZE = 3

    def _track_data(self, rel: str) -> groundtruth.TrackData | None:
        target = self.library.resolve(rel)
        if target is None:
            return None
        # Aendert sich eine der drei Dateien -- etwa weil ein neuer Lauf sie
        # ueberschreibt --, wird neu eingelesen. Alle drei, nicht nur das
        # Video: ein Lauf kann dieselbe Bildfolge mit anderen Rollen
        # herausschreiben.
        stem = str(target.with_suffix(""))
        token = []
        for path in (target, Path(stem + ".jsonl"), Path(stem + ".tracks.jsonl")):
            try:
                info = path.stat()
                token.append((info.st_mtime_ns, info.st_size))
            except OSError:
                token.append((0, 0))
        token = tuple(token)
        with Handler._cache_lock:
            cached = Handler._cache.get(rel)
            if cached and cached[0] == token:
                return cached[1]

        data = groundtruth.TrackData(target, self.library.root)
        if not data.available():
            return data
        data.load()
        data.fps = self.library.frame_rate(target)

        with Handler._cache_lock:
            Handler._cache[rel] = (token, data)
            while len(Handler._cache) > Handler._CACHE_SIZE:
                Handler._cache.pop(next(iter(Handler._cache)))
        return data

    def api_tracks(self, query: str) -> None:
        """Alles, was die Oberflaeche ueber einen Lauf wissen muss.

        Ohne die Beobachtungen selbst -- ein Volllauf hat davon
        hunderttausende. Die holt die Oberflaeche bildweise nach.
        """
        rel = (parse_qs(query).get("path") or [""])[0]
        if self.library.resolve(rel) is None:
            self.send_error_json(HTTPStatus.NOT_FOUND, "Video nicht gefunden")
            return
        data = self._track_data(rel)
        payload = data.to_payload() if data else {"has_tracks": False}
        results = self.bib.results(Path(rel).stem)
        payload["has_bib"] = bool(results and results.tracks)
        session = self.ground_truth.session(rel)
        if payload.get("has_tracks") and not session.get("source_video"):
            payload["source_hint"] = self.library.guess_source(rel)
        self.send_json(
            {
                "path": rel,
                **payload,
                "session": session,
                # Eine Quelle fuer den Sichtungsgrad, damit Seitenleiste,
                # Knoepfe und Auswertung nicht auseinanderlaufen koennen.
                "coverage": groundtruth.effective_coverage(session),
                "evaluation": groundtruth.evaluate(session, payload.get("tracks", {})),
            }
        )

    def _bib_view(self, rel: str, timestamp: float | None, active_ids) -> dict:
        """M3a-Eignung, wie sie zum Quellzeitpunkt bereits vorlag.

        Gefiltert wird im Server, damit die Regel -- nichts Späteres zeigen --
        an einer Stelle steht und geprüft werden kann. Die Oberfläche stellt
        nur dar, was sie bekommt.

        Das ist die Eignung für einen späteren Leseversuch, **keine** gelesene
        Startnummer: BIB Localization und Recognition gibt es noch nicht.
        """
        results = self.bib.results(Path(rel).stem)
        if results is None or not results.tracks:
            return {"available": False, "active": {}, "history": []}
        if timestamp is None:
            return {"available": True, "timestamp": None, "active": {}, "history": []}
        return {
            "available": True,
            "timestamp": timestamp,
            **results.view(timestamp, active_ids),
        }

    def api_track_frame(self, query: str) -> None:
        params = parse_qs(query)
        rel = (params.get("path") or [""])[0]
        if self.library.resolve(rel) is None:
            self.send_error_json(HTTPStatus.NOT_FOUND, "Video nicht gefunden")
            return
        try:
            frame = int((params.get("frame") or ["0"])[0])
        except ValueError:
            self.send_error_json(HTTPStatus.BAD_REQUEST, "frame ist ungueltig")
            return
        data = self._track_data(rel)
        rows = data.observations_at(frame) if data else []
        # Fuer die M3a-Anzeige auch in einer Luecke ohne Beobachtung ein
        # Quellzeitpunkt; das gemeldete "timestamp" bleibt unveraendert.
        at = rows[0]["timestamp"] if rows else (data.time_of(frame) if data else None)
        self.send_json(
            {
                "path": rel,
                "frame": frame,
                "timestamp": rows[0]["timestamp"] if rows else None,
                "observations": rows,
                "bib": self._bib_view(rel, at, [row["track_id"] for row in rows]),
            }
        )

    # -- BIB Localization (Smoke-Test) --------------------------------------

    def _migrated_labels_path(self, scene: str) -> Path | None:
        """Geschwisterverzeichnis von ``--m3a``, keine neue Option dafuer.

        In beiden vorhandenen Checkouts liegt ``m3a-labels`` neben
        ``m3a-candidates`` unter demselben ``debug/``. Fehlt die Datei, gibt
        es schlicht keine migrierten Zusatzurteile -- kein Fehler.
        """
        if self.loc_smoke.root is None:
            return None
        return self.loc_smoke.root.parent / "m3a-labels" / f"{scene}.labels.json"

    def api_localization(self, query: str) -> None:
        """Effektive Athlete-Population, Localization-Smoke-Ausgabe und
        vorhandene manuelle Reviews -- fuer genau ein gesichtetes Debugvideo.

        Die Population ist die *Vereinigung* aus automatischer Rolle und
        menschlichem Urteil (live-Sitzung plus migrierte M2-Labels); ein
        fehlender M3-Kandidat ist dabei ausdruecklich kein Localization-Fehler,
        sondern Ergebnis der vorgelagerten Kandidatenauswahl -- beides bleibt
        getrennt (siehe ``localization_review.evaluate``).
        """
        rel = (parse_qs(query).get("path") or [""])[0]
        if self.library.resolve(rel) is None:
            self.send_error_json(HTTPStatus.NOT_FOUND, "Video nicht gefunden")
            return
        scene = Path(rel).stem
        data = self._track_data(rel)
        if data is None or not data.available():
            self.send_json({"path": rel, "available": False})
            return
        data.load()

        automatic_roles = {tid: row.get("role") for tid, row in data.tracks.items()}
        session = self.ground_truth.session(rel)
        human_roles = localization_review.load_human_roles(
            session, self._migrated_labels_path(scene)
        )
        effective = localization_review.merge_athlete_population(automatic_roles, human_roles)

        smoke = self.loc_smoke.results(scene)
        review_session = self.loc_store.session(rel)
        reviewed = {int(k): v for k, v in (review_session.get("tracks") or {}).items()}

        population = []
        for track_id in sorted(effective):
            info = effective[track_id]
            auto = data.tracks.get(track_id, {})
            smoke_row = smoke.tracks.get(track_id) if smoke else None
            row = {
                "track_id": track_id,
                "automatic_role": info["automatic_role"],
                "automatic_role_score": auto.get("role_score"),
                "track_state": auto.get("state"),
                "human_role": info["human_role"],
                "origin": info["origin"],
                "review": reviewed.get(track_id),
            }
            if smoke_row and smoke_row.get("tier") == "candidate":
                row["tier"] = "candidate"
                row["frames_considered"] = smoke_row.get("frames_considered", 0)
                row["frames_with_region"] = smoke_row.get("frames_with_region", 0)
                # Nur Bilder mit gespeichertem Crop -- das sind genau die mit
                # gefundener Region oder die urspruenglichen M3-Kandidaten.
                # Alle 781 gepruefte Bilder einzeln anzuzeigen, wuerde die
                # Sichtung erschlagen; die Zaehlung oben bleibt vollstaendig.
                row["frames"] = [
                    f for f in smoke_row.get("frames", []) if f.get("crop")
                ]
            elif smoke_row:
                row["tier"] = "none"
                row["bib_reason"] = smoke_row.get("bib_reason", "")
                row["max_person_height_px"] = smoke_row.get("max_person_height_px", 0.0)
                row["peak_timestamp"] = smoke_row.get("peak_timestamp")
                row["peak_frame"] = smoke_row.get("peak_frame")
            else:
                row["tier"] = "none"
            population.append(row)

        evaluation = localization_review.evaluate(effective, smoke, review_session)
        self.send_json(
            {
                "path": rel,
                "scene": scene,
                "available": bool(smoke and smoke.available()),
                "population": population,
                "evaluation": evaluation,
            }
        )

    def api_localization_review(self, payload: dict, rel: str) -> None:
        try:
            track_id = int(payload.get("track_id"))
            state = str(payload.get("state") or "")
            hit_timestamp = payload.get("hit_timestamp")
            hit_frame = payload.get("hit_frame")
            hit_region_index = payload.get("hit_region_index")
            entry = self.loc_store.set_track_review(
                rel,
                track_id,
                state,
                hit_timestamp=None if hit_timestamp is None else float(hit_timestamp),
                hit_frame=None if hit_frame is None else int(hit_frame),
                hit_region_index=None if hit_region_index is None else int(hit_region_index),
                better_timing_available=payload.get("better_timing_available"),
                note=str(payload.get("note") or ""),
            )
        except (TypeError, ValueError) as exc:
            self.send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return
        self.send_json({"path": rel, "entry": entry})

    def serve_m3a_file(self, rel: str) -> None:
        """Liefert eine Bilddatei aus einem M3a-Szenenverzeichnis aus.

        Eigene, enge Route statt ``/media/``: die Crops liegen im M3a-
        Verzeichnis, nicht unter der Video-Wurzel, und sind kleine
        Einzelbilder ohne Range-Bedarf. Deckt sowohl die regulaeren
        M3-Kandidaten-Crops (``track-0047/03_t....jpg``) als auch die
        Localization-Smoke-Crops (``localization_crops/track-0047/t....jpg``)
        ab -- beides liegt unter demselben Szenenverzeichnis.
        """
        parts = rel.split("/", 1)
        if len(parts) != 2 or not parts[0] or not parts[1]:
            self.send_error_json(HTTPStatus.NOT_FOUND, "ungueltiger Pfad")
            return
        scene, sub = parts
        scene_root = self.loc_smoke.scene_root(scene)
        if scene_root is None:
            self.send_error_json(HTTPStatus.NOT_FOUND, "keine M3a-Daten")
            return
        target = (scene_root / sub).resolve()
        try:
            target.relative_to(scene_root.resolve())
        except ValueError:
            self.send_error_json(HTTPStatus.FORBIDDEN, "ungueltiger Pfad")
            return
        if not target.is_file():
            self.send_error_json(HTTPStatus.NOT_FOUND, "Datei nicht gefunden")
            return
        body = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "image/jpeg")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    # -- BIB-Box-Annotation --------------------------------------------------

    def _annotation_set(self, name: str | None):
        """(worklist, store) of an annotation set; empty name is the original list."""
        if not name:
            return self.worklist, self.box_store
        found = self.annotation_sets.get(name)
        if found is None:
            raise KeyError(name)
        return found

    def api_annotation_worklist(self, query: str = "") -> None:
        """Die vorbereitete Bildliste plus vorhandene menschliche Boxen.

        Automatische docTR-Regionen aus dem Localization-Smoke-Test werden
        hier bewusst **nicht** mitgeschickt -- die menschliche Annotation darf
        von der nachweislich schwachen Baseline nicht beeinflusst werden.
        """
        name = (parse_qs(query).get("set") or [""])[0]
        try:
            worklist, store = self._annotation_set(name)
        except KeyError:
            self.send_error_json(HTTPStatus.NOT_FOUND, "unbekannter Annotationssatz")
            return
        if not worklist.available():
            self.send_json({"available": False})
            return
        snapshot = store.snapshot()
        schema = worklist.schema
        images = []
        for image in worklist.images:
            key = annotation.image_key(image["scene"], image["crop"])
            entry = snapshot.get(key)
            if entry is not None and any(schema.values()):
                # Recomputed under the current rule; the stored flag dates from the last save.
                entry = {**entry, "complete": annotation.is_complete(
                    entry, schema, annotation.is_pair(image, schema))}
            images.append({**image, "key": key, "annotation": entry})
        self.send_json({
            "available": True,
            "set": name,
            "sets": sorted(self.annotation_sets),
            "meta": worklist.meta,
            "schema": worklist.schema,
            # The original list serves its crops from the M3a directory.
            "image_prefix": f"/media-annotation/{name}/" if name else "/media-m3a/",
            "images": images,
            "progress": annotation.progress(worklist, store),
            # Progress of every set for the set bar; "" is the original list.
            "set_progress": {
                set_name: annotation.progress(*self._annotation_set(set_name))
                for set_name in ["", *sorted(self.annotation_sets)]
                if self._annotation_set(set_name)[0].available()
            },
        })

    def api_annotation_box(self, payload: dict) -> None:
        try:
            worklist, store = self._annotation_set(str(payload.get("set") or ""))
        except KeyError:
            self.send_error_json(HTTPStatus.NOT_FOUND, "unbekannter Annotationssatz")
            return
        try:
            key = str(payload.get("key") or "")
            if not key:
                raise ValueError("key fehlt")
            image = worklist.image(key)
            box_error = payload.get("box_error")
            if box_error is not None and not isinstance(box_error, bool):
                raise ValueError("box_error must be true, false or null")
            entry = store.save(
                key,
                scene=str(payload.get("scene") or ""),
                track_id=int(payload.get("track_id")),
                timestamp=float(payload.get("timestamp")),
                frame=payload.get("frame"),
                state=str(payload.get("state") or ""),
                boxes=payload.get("boxes") or [],
                note=str(payload.get("note") or ""),
                box_error=box_error,
                schema=worklist.schema,
                pair=image is not None and annotation.is_pair(image, worklist.schema),
            )
        except (TypeError, ValueError) as exc:
            self.send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return
        self.send_json({"key": key, "entry": entry})

    def api_annotation_clear(self, payload: dict) -> None:
        try:
            _, store = self._annotation_set(str(payload.get("set") or ""))
        except KeyError:
            self.send_error_json(HTTPStatus.NOT_FOUND, "unbekannter Annotationssatz")
            return
        key = str(payload.get("key") or "")
        if not key:
            self.send_error_json(HTTPStatus.BAD_REQUEST, "key fehlt")
            return
        store.clear(key)
        self.send_json({"key": key, "entry": None})

    def serve_annotation_file(self, rel: str) -> None:
        """Crop of an annotation set, restricted to the set's image root."""
        name, _, sub = rel.partition("/")
        found = self.annotation_sets.get(name)
        root = found[0].image_root if found else None
        if not root or not sub:
            self.send_error_json(HTTPStatus.NOT_FOUND, "Datei nicht gefunden")
            return
        base = (HERE.parent / root).resolve()
        target = (base / sub).resolve()
        try:
            target.relative_to(base)
        except ValueError:
            self.send_error_json(HTTPStatus.FORBIDDEN, "ungueltiger Pfad")
            return
        if target.suffix.lower() not in (".jpg", ".jpeg", ".png") or not target.is_file():
            self.send_error_json(HTTPStatus.NOT_FOUND, "Datei nicht gefunden")
            return
        body = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "image/jpeg")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    # -- Holdout-Review ------------------------------------------------------

    def _holdout_ready(self) -> bool:
        if self.holdout_store is None or not self.holdout.available():
            self.send_error_json(HTTPStatus.NOT_FOUND, "keine Holdout-Stichprobe vorhanden")
            return False
        return True

    def api_e2e(self, action: str, query: str) -> None:
        """Read-only view of stored end-to-end BIB runs (review/e2e_view.py)."""
        params = {k: v[0] for k, v in parse_qs(query).items()}
        if action == "runs":
            self.send_json({"runs": self.e2e.runs()})
            return
        try:
            run = self.e2e.get(params.get("name", ""), params.get("extractor", "doctr"))
            missing = run.missing()
            if missing:
                self.send_error_json(HTTPStatus.NOT_FOUND, "Laufdaten fehlen: " + ", ".join(missing))
                return
            known_at = float(params["known_at"]) if params.get("known_at") else None
            if action == "run":
                self.send_json(run.summary())
            elif action == "frame":
                self.send_json(run.frame(float(params["t"]), known_at))
            elif action == "track":
                self.send_json(run.track(int(params["id"]), known_at))
            else:
                self.send_error_json(HTTPStatus.NOT_FOUND, "unbekannter Pfad")
        except KeyError:
            self.send_error_json(HTTPStatus.NOT_FOUND, "Lauf oder Track nicht gefunden")
        except ValueError:
            self.send_error_json(HTTPStatus.BAD_REQUEST, "ungültiger Parameter")

    def api_holdout_review(self) -> None:
        """Stichprobe plus vorhandene Urteile -- verblindet.

        Schicht, automatische Rolle und Lifecycle-Zustand bleiben im Manifest
        und werden erst in der Auswertung verwendet, nicht angezeigt.
        """
        if self.holdout_store is None or not self.holdout.available():
            self.send_json({"available": False, "directory": str(self.holdout.directory)})
            return
        snapshot = self.holdout_store.snapshot()
        items = []
        for item in self.holdout.items:
            judgement = snapshot.get(item["item_id"])
            if judgement is not None:
                # Vollstaendigkeit nach der aktuellen Regel, nicht nach dem
                # beim Speichern abgelegten Flag.
                judgement["complete"] = holdout_review.is_complete(
                    judgement["answers"], holdout_review.ladder_ids(item))
            items.append({**holdout_review.blinded(item), "judgement": judgement})
        self.send_json({
            "available": True,
            "review_id": self.holdout.data.get("review_id"),
            "questions": holdout_review.QUESTIONS,
            "ladder_options": holdout_review.LADDER_OPTIONS,
            "usable_bib": holdout_review.USABLE_BIB,
            "items": items,
            "progress": holdout_review.progress(self.holdout, self.holdout_store),
        })

    def api_holdout_review_judge(self, payload: dict) -> None:
        if not self._holdout_ready():
            return
        item = self.holdout.item(str(payload.get("item_id") or ""))
        if item is None:
            self.send_error_json(HTTPStatus.NOT_FOUND, "Track nicht in der Stichprobe")
            return
        try:
            entry = self.holdout_store.save(
                item["item_id"], payload.get("answers") or {}, holdout_review.ladder_ids(item),
                note=str(payload.get("note") or ""),
            )
        except (TypeError, ValueError) as exc:
            self.send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return
        self.send_json({
            "item_id": item["item_id"], "judgement": entry,
            "progress": holdout_review.progress(self.holdout, self.holdout_store),
        })

    def api_holdout_review_clear(self, payload: dict) -> None:
        if not self._holdout_ready():
            return
        item = self.holdout.item(str(payload.get("item_id") or ""))
        if item is None:
            self.send_error_json(HTTPStatus.NOT_FOUND, "Track nicht in der Stichprobe")
            return
        self.holdout_store.clear(item["item_id"])
        self.send_json({
            "item_id": item["item_id"], "judgement": None,
            "progress": holdout_review.progress(self.holdout, self.holdout_store),
        })

    def serve_holdout_review_file(self, rel: str) -> None:
        """Bildausschnitte der Stichprobe, eng auf deren Verzeichnis begrenzt."""
        root = self.holdout.directory.resolve()
        target = (root / rel).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            self.send_error_json(HTTPStatus.FORBIDDEN, "ungueltiger Pfad")
            return
        if target.suffix.lower() not in (".jpg", ".jpeg", ".png") or not target.is_file():
            self.send_error_json(HTTPStatus.NOT_FOUND, "Datei nicht gefunden")
            return
        body = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "image/jpeg")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def api_report(self) -> None:
        """Auswertung ueber alle Sitzungen, je Video getrennt.

        Bewusst keine gemeinsame Kennzahl ueber alle Videos: Benchmark- und
        Stressmaterial gehoeren nicht in denselben Topf, und ein zu zehn
        Prozent gesichtetes Video sagt etwas anderes als ein vollstaendig
        gesichtetes.
        """
        sessions = self.ground_truth.snapshot()
        report = []
        for rel, session in sorted(sessions.items()):
            data = self._track_data(rel)
            tracks = data.to_payload().get("tracks", {}) if data else {}
            report.append(
                {
                    "path": rel,
                    "source_video": session.get("source_video", ""),
                    "evaluation": groundtruth.evaluate(session, tracks),
                }
            )
        self.send_json({"videos": report})

    def api_ground_truth(self, path: str, payload: dict, rel: str) -> None:
        action = path[len("/api/ground-truth/") :]
        try:
            if action == "track":
                self._gt_track(payload, rel)
            elif action == "track/delete":
                self.send_json(
                    {
                        "path": rel,
                        "session": self.ground_truth.delete_track(
                            rel, int(payload.get("track_id"))
                        ),
                    }
                )
            elif action == "missing":
                self._gt_missing(payload, rel)
            elif action == "missing/delete":
                self.send_json(
                    {
                        "path": rel,
                        "session": self.ground_truth.delete_missing_athlete(
                            rel, float(payload.get("t"))
                        ),
                    }
                )
            elif action == "coverage":
                session = self.ground_truth.set_coverage(
                    rel,
                    coverage=payload.get("coverage"),
                    note=payload.get("note"),
                    source_video=str(payload.get("source_video") or ""),
                )
                self.send_json({"path": rel, "session": session})
            elif action == "range":
                session = self.ground_truth.add_reviewed_range(
                    rel, float(payload.get("from")), float(payload.get("to"))
                )
                self.send_json({"path": rel, "session": session})
            else:
                self.send_error_json(HTTPStatus.NOT_FOUND, "unbekannter Pfad")
        except (TypeError, ValueError) as exc:
            self.send_error_json(HTTPStatus.BAD_REQUEST, str(exc))

    def _gt_track(self, payload: dict, rel: str) -> None:
        track_id = int(payload.get("track_id"))
        data = self._track_data(rel)
        observation = None
        automatic = None
        if data is not None:
            frame = payload.get("frame")
            if frame is not None:
                observation = data.observation_for(track_id, int(frame))
            summary = data.tracks.get(track_id)
            if summary:
                automatic = {
                    "role": summary.get("role"),
                    "role_score": summary.get("role_score"),
                    "state": summary.get("state"),
                }
        entry = self.ground_truth.set_track(
            rel,
            track_id,
            str(payload.get("human_role") or ""),
            track_error=payload.get("track_error") or None,
            note=str(payload.get("note") or ""),
            observation=observation,
            automatic=automatic,
            source_video=str(payload.get("source_video") or ""),
        )
        self.send_json(
            {"path": rel, "entry": entry, "session": self.ground_truth.session(rel)}
        )

    def _gt_missing(self, payload: dict, rel: str) -> None:
        t = float(payload.get("t"))
        position = None
        if payload.get("x") is not None and payload.get("y") is not None:
            position = (float(payload["x"]), float(payload["y"]))
        source_t = payload.get("source_t")
        session = self.ground_truth.add_missing_athlete(
            rel,
            t,
            note=str(payload.get("note") or ""),
            position=position,
            source_video=str(payload.get("source_video") or ""),
            source_t=None if source_t is None else float(source_t),
        )
        self.send_json({"path": rel, "session": session})

    # -- Auslieferung ------------------------------------------------------

    def api_videos(self) -> None:
        reviews = self.store.snapshot()
        sessions = self.ground_truth.snapshot()
        videos = self.library.scan()
        for video in videos:
            entry = reviews.get(video["path"], {})
            video["status"] = entry.get("status", DEFAULT_STATUS)
            video["note"] = entry.get("note", "")
            video["marks"] = entry.get("marks", [])

            # Der Sichtungsgrad ist etwas anderes als der Videostatus. Er kommt
            # allein aus dem gespeicherten coverage-Wert -- niemals aus der Zahl
            # bewerteter Tracks: ein Video kann vollstaendig gesichtet sein und
            # trotzdem unbewertete Tracks enthalten.
            video["coverage"] = groundtruth.effective_coverage(
                sessions.get(video["path"])
            )
        groups: dict[str, list] = {}
        for video in videos:
            groups.setdefault(video["group"], []).append(video)
        self.send_json(
            {
                "root": str(self.library.root),
                "groups": [
                    {"name": name, "videos": groups[name]} for name in sorted(groups)
                ],
            }
        )

    def serve_static(self, name: str) -> None:
        target = (STATIC_DIR / name).resolve()
        try:
            target.relative_to(STATIC_DIR)
        except ValueError:
            self.send_error_json(HTTPStatus.FORBIDDEN, "ungültiger Pfad")
            return
        if not target.is_file():
            self.send_error_json(HTTPStatus.NOT_FOUND, "Datei nicht gefunden")
            return
        body = target.read_bytes()
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype == "application/javascript":
            ctype += "; charset=utf-8"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def serve_media(self, rel: str, body: bool) -> None:
        """Videodatei ausliefern, inklusive Unterstützung für Range Requests."""
        target = self.library.resolve(rel)
        if target is None:
            self.send_error_json(HTTPStatus.NOT_FOUND, "Video nicht gefunden")
            return

        size = target.stat().st_size
        ctype = mimetypes.guess_type(target.name)[0] or "video/mp4"
        range_header = self.headers.get("Range")
        start, end = 0, size - 1
        partial = False

        if range_header:
            match = RANGE_RE.match(range_header.strip())
            if not match:
                self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            first, last = match.group(1), match.group(2)
            if first == "":
                # Suffix-Form: die letzten N Bytes.
                if last == "":
                    self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                length = min(int(last), size)
                start, end = size - length, size - 1
            else:
                start = int(first)
                end = int(last) if last else size - 1
            end = min(end, size - 1)
            if start > end or start >= size:
                self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            partial = True

        length = end - start + 1
        self.send_response(
            HTTPStatus.PARTIAL_CONTENT if partial else HTTPStatus.OK
        )
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if partial:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()

        if not body:
            return
        with target.open("rb") as handle:
            handle.seek(start)
            remaining = length
            while remaining > 0:
                chunk = handle.read(min(256 * 1024, remaining))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    # Browser springt weiter und verwirft die laufende Antwort.
                    return
                remaining -= len(chunk)


def lan_address() -> str | None:
    """Adresse dieser Maschine im lokalen Netz, nur zur Anzeige beim Start.

    Der UDP-Socket verschickt nichts; er dient allein dazu, die Route und damit
    die zugehörige lokale Adresse zu ermitteln.
    """
    import socket

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(0.2)
            sock.connect(("10.255.255.255", 1))
            return sock.getsockname()[0]
    except OSError:
        return None


def build_server(
    root: Path,
    reviews: Path,
    host: str,
    port: int,
    ground_truth: Path | None = None,
    m3a: Path | None = None,
    holdout: Path | None = None,
) -> ThreadingHTTPServer:
    library = Library(root, cache_path=reviews.parent / ".durations.json")
    store = Store(reviews)
    truth = groundtruth.GroundTruthStore(
        ground_truth or reviews.parent / "track_ground_truth.json"
    )
    bib = bibresults.BibLibrary(m3a)
    loc_smoke = localization_review.SmokeLibrary(m3a)
    loc_store = localization_review.LocalizationStore(
        reviews.parent / "localization_ground_truth.json"
    )
    worklist = annotation.Worklist(reviews.parent / "annotation_worklist.json")
    box_store = annotation.BibBoxStore(reviews.parent / "bib_box_ground_truth.json")
    # Further annotation sets: review/annotation_sets/<name>/worklist.json with
    # the human boxes next to it in ground_truth.json.
    annotation_sets = {}
    for worklist_path in sorted((reviews.parent / "annotation_sets").glob("*/worklist.json")):
        annotation_sets[worklist_path.parent.name] = (
            annotation.Worklist(worklist_path),
            annotation.BibBoxStore(worklist_path.parent / "ground_truth.json"),
        )
    holdout_set = holdout_review.ReviewSet(
        holdout or reviews.parent / "holdout_reviews" / "holdout_v1_review"
    )
    # Ohne Manifest keine Urteilsdatei anlegen -- die Seite meldet dann nur,
    # dass es noch keine Stichprobe gibt.
    holdout_store = (
        holdout_review.JudgementStore(
            holdout_set.directory / "judgements.json", holdout_set.data.get("review_id")
        )
        if holdout_set.available() else None
    )

    handler = type(
        "BoundHandler",
        (Handler,),
        {
            "library": library, "store": store, "ground_truth": truth, "bib": bib,
            "loc_smoke": loc_smoke, "loc_store": loc_store,
            "worklist": worklist, "box_store": box_store,
            "annotation_sets": annotation_sets,
            "holdout": holdout_set, "holdout_store": holdout_store,
            "e2e": e2e_view.E2ELibrary(HERE / "e2e_runs"),
        },
    )
    httpd = ThreadingHTTPServer((host, port), handler)
    httpd.daemon_threads = True
    return httpd


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--root",
        type=Path,
        default=HERE.parent,
        help="Verzeichnis, das nach Videos durchsucht wird (Standard: Repository-Wurzel)",
    )
    parser.add_argument(
        "--reviews",
        type=Path,
        default=HERE / "reviews.json",
        help="Datei für die Bewertungen (Standard: review/reviews.json)",
    )
    parser.add_argument(
        "--host",
        default="0.0.0.0",
        help="Adresse, auf der gelauscht wird; 127.0.0.1 beschränkt auf diese "
        "Maschine (Standard: 0.0.0.0, also auch aus dem internen Netz erreichbar)",
    )
    parser.add_argument(
        "--ground-truth",
        type=Path,
        default=HERE / "track_ground_truth.json",
        help="Datei fuer die menschliche Ground Truth "
        "(Standard: review/track_ground_truth.json)",
    )
    parser.add_argument(
        "--m3a",
        type=Path,
        default=HERE.parent / "debug" / "m3a-candidates",
        help="Verzeichnis mit der M3a-Ausgabe, also <verzeichnis>/<szene>/tracks.jsonl "
        "(Standard: debug/m3a-candidates). Liegt der M3a-Lauf in einem anderen "
        "Checkout, wird der Pfad hier angegeben; gesucht wird nirgendwo sonst.",
    )
    parser.add_argument(
        "--holdout-review",
        type=Path,
        default=HERE / "holdout_reviews" / "holdout_v1_review",
        help="Verzeichnis einer Holdout-Stichprobe mit manifest.json "
        "(Standard: review/holdout_reviews/holdout_v1_review)",
    )
    parser.add_argument("--port", type=int, default=8770, help="Standard: 8770")
    args = parser.parse_args()

    root = args.root.resolve()
    if not root.is_dir():
        raise SystemExit(f"{root} ist kein Verzeichnis")

    m3a = args.m3a.resolve() if args.m3a else None
    httpd = build_server(
        root, args.reviews.resolve(), args.host, args.port,
        ground_truth=args.ground_truth.resolve(),
        m3a=m3a,
        holdout=args.holdout_review.resolve(),
    )

    print("race-vision review")
    if args.host == "0.0.0.0":
        print(f"  lokal       : http://127.0.0.1:{args.port}")
        lan = lan_address()
        if lan:
            print(f"  im Netz     : http://{lan}:{args.port}")
        print("  Hinweis     : keine Authentifizierung – nur für vertrauenswürdige")
        print("                interne Netze. Mit --host 127.0.0.1 einschränken.")
    else:
        print(f"  erreichbar  : http://{args.host}:{args.port}")
    print(f"  Videos aus  : {root}")
    print(f"  Bewertungen : {args.reviews.resolve()}")
    print(f"  Ground Truth: {args.ground_truth.resolve()}")
    print(f"  Holdout     : {args.holdout_review.resolve()} (/holdout-review)")
    if m3a and m3a.is_dir():
        print(f"  M3a-Eignung : {m3a}")
    else:
        print(f"  M3a-Eignung : keine Ausgabe unter {m3a} – Bereich bleibt verborgen")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nbeendet")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
