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
import subprocess
import threading
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
STATUSES = ("ungeprueft", "geeignet", "ungeeignet")
DEFAULT_STATUS = "ungeprueft"

# Verzeichnisse, die beim Suchen nach Videos übersprungen werden.
SKIP_DIRS = {".git", "__pycache__", "node_modules", "review"}

RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")

HERE = Path(__file__).resolve().parent
STATIC_DIR = HERE / "static"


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
        elif path.startswith("/static/"):
            self.serve_static(path[len("/static/") :])
        elif path == "/api/videos":
            self.api_videos()
        elif path == "/api/state":
            self.send_json({"videos": self.store.snapshot()})
        elif path.startswith("/media/"):
            self.serve_media(unquote(path[len("/media/") :]), body=True)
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

        else:
            self.send_error_json(HTTPStatus.NOT_FOUND, "unbekannter Pfad")

    # -- Auslieferung ------------------------------------------------------

    def api_videos(self) -> None:
        reviews = self.store.snapshot()
        videos = self.library.scan()
        for video in videos:
            entry = reviews.get(video["path"], {})
            video["status"] = entry.get("status", DEFAULT_STATUS)
            video["note"] = entry.get("note", "")
            video["marks"] = entry.get("marks", [])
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


def build_server(root: Path, reviews: Path, host: str, port: int) -> ThreadingHTTPServer:
    library = Library(root, cache_path=reviews.parent / ".durations.json")
    store = Store(reviews)

    handler = type("BoundHandler", (Handler,), {"library": library, "store": store})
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
    parser.add_argument("--port", type=int, default=8770, help="Standard: 8770")
    args = parser.parse_args()

    root = args.root.resolve()
    if not root.is_dir():
        raise SystemExit(f"{root} ist kein Verzeichnis")

    httpd = build_server(root, args.reviews.resolve(), args.host, args.port)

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
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nbeendet")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
