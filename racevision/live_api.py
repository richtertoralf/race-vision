"""REST API v1 of the live service (docs/API.md): read-only JSON over HTTP, standard library only.

Consumers poll. ``/api/v1/events?since=<cursor>`` gives every change in
knowledge order; the other endpoints give the current state. No
authentication: bind to a trusted network or put a proxy in front
(docs/INSTALLATION.md).
"""

from __future__ import annotations

import json
import logging
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs, urlsplit

from .live_state import LiveState

log = logging.getLogger("racevision.api")
API_VERSION = "1"
STATIC = Path(__file__).resolve().parent / "static"
MONITOR_FILES = {"/": ("monitor.html", "text/html; charset=utf-8"),
                 "/monitor": ("monitor.html", "text/html; charset=utf-8"),
                 "/capture": ("capture.html", "text/html; charset=utf-8"),
                 "/capture/": ("capture.html", "text/html; charset=utf-8"),
                 "/capture/capture.js": ("capture.js", "text/javascript; charset=utf-8"),
                 "/capture/capture.css": ("capture.css", "text/css; charset=utf-8"),
                 "/monitor/monitor.css": ("monitor.css", "text/css; charset=utf-8"),
                 "/monitor/monitor.js": ("monitor.js", "text/javascript; charset=utf-8")}


class ApiError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def bib_tracks(rows: list[dict], mode: str) -> list[dict]:
    """Select attributed numbers; plausible remains a model decision, not ground truth."""
    if mode not in ("read", "plausible"):
        raise ApiError(400, "bib: read or plausible")
    return [row for row in rows if (row.get("bib") or {}).get("leader") is not None
            and (row["bib"].get("status") == "plausible" if mode == "plausible"
                 else row["bib"].get("status") in ("unresolved", "plausible"))]


def _number(query: dict, name: str, cast=float, default=None, minimum=None, maximum=None):
    if name not in query:
        return default
    try:
        value = cast(query[name][0])
    except ValueError:
        raise ApiError(400, f"{name}: expected a number") from None
    if minimum is not None and value < minimum or maximum is not None and value > maximum:
        raise ApiError(400, f"{name}: out of range")
    return value


class LiveApi:
    """Routes over a ``LiveState``; ``status_extra`` adds service facts (source, workers, monitoring)."""

    def __init__(self, state: LiveState, status_extra: Callable[[], dict], monitor_frame=None, workbench=None) -> None:
        self.state = state
        self.status_extra = status_extra
        self.monitor_frame = monitor_frame
        self.workbench = workbench

    def handle(self, path: str, query: dict) -> dict:
        parts = [p for p in path.split("/") if p]
        if parts[:2] != ["api", "v1"]:
            raise ApiError(404, "not found; the API lives under /api/v1/")
        route = parts[2:]
        state = self.state
        with state.lock:
            if route == ["status"]:
                return {"api_version": API_VERSION, **self.status_extra(),
                        "telemetry": state.telemetry[-1] if state.telemetry else None}
            if route == ["sources"]:
                return {"sources": [self.status_extra()["source"]]}
            if route == ["runs"]:
                return {"current_run": state.current_run, "runs": [r.to_dict() for r in state.runs.values()]}
            if route in (["tracks"], ["bibs"]):
                which = query.get("state", ["all"])[0]
                if which not in ("all", "active", "ended"):
                    raise ApiError(400, "state: all, active or ended")
                run_id = query.get("run_id", [None])[0]
                rows = state.track_list(which, run_id)
                if route == ["bibs"]:
                    rows = bib_tracks(rows, query.get("bib", ["plausible"])[0])
                return {"current_run": state.current_run, "tracks": rows}
            if len(route) == 2 and route[0] == "tracks":
                try:
                    track_id = int(route[1])
                except ValueError:
                    raise ApiError(400, "track id must be an integer") from None
                detail = state.track_detail(track_id, query.get("run_id", [None])[0])
                if detail is None:
                    raise ApiError(404, "unknown track in this run (or no longer retained)")
                return detail
            if route == ["events"]:
                limit = _number(query, "limit", int, 1000, 1, 10000)
                return state.events.since(query.get("since", [None])[0], limit)
            if route == ["telemetry"]:
                seconds = _number(query, "seconds", int, 300, 1, state.telemetry.maxlen or 3600)
                return {"rows": list(state.telemetry)[-seconds:]}
            if route == ["lookup"]:
                media_time = _number(query, "media_time")
                if media_time is None:
                    raise ApiError(400, "media_time is required")
                return state.lookup(media_time, _number(query, "known_at"), query.get("run_id", [None])[0])
        raise ApiError(404, "unknown endpoint")


def serve(api: LiveApi, host: str, port: int) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        server_version = "race-vision"

        def do_GET(self):  # noqa: N802 - http.server naming
            url = urlsplit(self.path)
            if url.path in MONITOR_FILES:
                filename, content_type = MONITOR_FILES[url.path]
                self.send_body((STATIC / filename).read_bytes(), content_type)
                return
            if url.path.startswith("/api/v1/capture/"):
                if api.workbench is None:
                    self.send_body(b'{"error":"capture workbench unavailable"}', "application/json", 503)
                    return
                try:
                    route=url.path.removeprefix("/api/v1/capture/")
                    query=parse_qs(url.query)
                    if route=="frame.jpg":
                        data=api.workbench.preview(query.get("path",[""])[0], float(query.get("time",["0"])[0]))
                        self.send_body(data,"image/jpeg")
                    elif route=="live.jpg":
                        with api.state.lock:
                            api.workbench.preview_until=time.monotonic()+5
                            data=api.workbench.raw_frame
                        if data is None: raise ValueError("no live image yet")
                        self.send_body(data,"image/jpeg")
                    else:
                        data=api.workbench.get(route,query)
                        self.send_body(json.dumps(data,ensure_ascii=False,allow_nan=False).encode(),"application/json")
                except (ValueError, KeyError, OSError, TimeoutError) as exc:
                    self.send_body(json.dumps({"error":str(exc)}).encode(),"application/json",400)
                except Exception as exc:
                    log.exception("capture request failed")
                    self.send_body(json.dumps({"error":str(exc)}).encode(),"application/json",500)
                return
            if url.path == "/api/v1/monitor/frame.jpg":
                with api.state.lock:
                    snapshot = api.monitor_frame() if api.monitor_frame is not None else None
                if snapshot is not None:
                    data, run_id, media_time, rendered_at = snapshot
                    self.send_body(data, "image/jpeg", headers={
                        "X-Race-Vision-Run": run_id or "",
                        "X-Race-Vision-Media-Time": str(media_time),
                        "X-Race-Vision-Rendered-At": str(rendered_at)})
                else:
                    self.send_body(b'{"error":"no current monitor frame; enable monitoring and wait for source"}',
                                   "application/json", status=503)
                return
            # Serialise under the state lock: the answer may share lists with the live state.
            with api.state.lock:
                try:
                    body, status = api.handle(url.path, parse_qs(url.query)), 200
                except ApiError as exc:
                    body, status = {"error": str(exc)}, exc.status
                except Exception as exc:  # pragma: no cover - report, keep serving
                    log.exception("api: %s failed", url.path)
                    body, status = {"error": f"internal error: {type(exc).__name__}"}, 500
                data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_body(data, "application/json; charset=utf-8", status)

        def do_POST(self):
            url=urlsplit(self.path)
            if not url.path.startswith("/api/v1/capture/") or api.workbench is None:
                self.send_body(b'{"error":"unknown endpoint"}',"application/json",404);return
            # Existing service is trusted-network only. Reject cross-origin browser writes.
            origin=self.headers.get("Origin")
            if origin and urlsplit(origin).netloc != self.headers.get("Host"):
                self.send_body(b'{"error":"cross-origin write rejected"}',"application/json",403);return
            if self.headers.get("Content-Type","").split(";")[0] != "application/json":
                self.send_body(b'{"error":"application/json required"}',"application/json",415);return
            try:
                length=int(self.headers.get("Content-Length","0"))
                if not 0<length<=262144:raise ValueError("body size must be 1..262144 bytes")
                data=json.loads(self.rfile.read(length))
                if not isinstance(data,dict):raise ValueError("JSON object required")
                result=api.workbench.post(url.path.removeprefix("/api/v1/capture/"),data)
                self.send_body(json.dumps(result,ensure_ascii=False,allow_nan=False).encode(),"application/json")
            except (ValueError,KeyError,TypeError,OSError) as exc:
                self.send_body(json.dumps({"error":str(exc)}).encode(),"application/json",400)

        def send_body(self, data, content_type, status=200, headers=None):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass  # A browser may navigate away during a response.

        def log_message(self, fmt, *args):
            log.debug("api: " + fmt, *args)

    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, name="api", daemon=True).start()
    return server
