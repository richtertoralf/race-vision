"""Live Pipeline v1: one RTSP source analysed continuously (docs/LIVE.md).

    python -m racevision.live run   --config race-vision.yml
    python -m racevision.live check --config race-vision.yml

Same domain code as the offline runs -- ``TrackingPipeline`` for persons and
tracks, ``BibFlow`` (secured moments, scheduler, attribution, track
evidence) for start numbers. Live differs only in where frames come from
(``stream.StreamSource``, newest frame first) and how time advances (the live
edge instead of a simulated clock). Threads:

    reader     decodes the stream, keeps the newest frame (stream.LatestFrame)
    analysis   detection + tracking + securing moments         (this module)
    worker     one extractor call at a time, then attribution and evidence
    ticker     one telemetry row per second
    api        REST (live_api), monitor (monitor), both never block analysis

One lock (``LiveState.lock``) serialises every change of the shared state;
the model calls run outside it.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from collections import deque
from pathlib import Path
from urllib.parse import urlsplit

from .bib_flow import BibFlow
from .bib_track import PLAUSIBLE, UNRESOLVED, Aggregation
from .live_config import ConfigError, LiveConfig, api_status_url, load, redact
from .live_state import EventLog, LiveState, utc_now
from .moments import CapturePolicy, MomentStore
from .scene import Scene
from .scheduler import Scheduler
from .stream import LatestFrame, StreamSource, frames_from
from .video import VideoError

log = logging.getLogger("racevision.live")

ROOT = Path(__file__).resolve().parent.parent
MIN_MEDIAMTX_VERSION = (1, 21, 0)          # same minimum as live-production-engine and mediamtx-monitor
RECENT_READING_S = 1.0                     # BIB regions shown on the monitoring frame


# -- version -----------------------------------------------------------------

def version_info() -> dict:
    """VERSION plus build provenance: BUILD (written by install/upgrade) or the git checkout."""
    try:
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        version = "unknown"
    info = {"version": version}
    build = ROOT / "BUILD"
    if build.is_file():
        try:
            info.update(json.loads(build.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            info["build"] = "unreadable"
    elif (ROOT / ".git").exists():
        def git(*args):
            try:
                return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                                      timeout=5).stdout.strip()
            except (OSError, subprocess.TimeoutExpired):
                return ""
        info.update(commit=git("rev-parse", "--short", "HEAD") or None, branch=git("branch", "--show-current") or None,
                    dirty=bool(git("status", "--porcelain", "--untracked-files=no")), source="checkout")
    return info


# -- per-run files -------------------------------------------------------------

class RunFiles:
    """Append-only records of one run under ``<storage>/runs/<run_id>/`` (JSON Lines)."""

    # tracks: summary when the tracker gives a track up (BIB state as known then);
    # tracks_final: the final state, written when the track is forgotten or the run ends.
    NAMES = ("events", "jobs", "attempts", "telemetry", "tracks", "tracks_final")

    def __init__(self, directory: Path, run: dict) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "run.json").write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
        self.directory = directory
        self._files = {name: (directory / f"{name}.jsonl").open("a", encoding="utf-8", buffering=1)
                       for name in self.NAMES}

    def write(self, name: str, row: dict) -> None:
        self._files[name].write(json.dumps(row, ensure_ascii=False) + "\n")

    def close(self) -> None:
        for handle in self._files.values():
            handle.close()


# -- service -------------------------------------------------------------------

def default_tracking(device: str, threads: int):
    """Detector and tracker with the defaults of ``python -m racevision`` (the measured E2E setup)."""
    from .detection import PersonDetector
    from .tracking import ByteTrackConfig, ByteTracker

    detector = PersonDetector(confidence=0.25, device=device, input_size=640, threads=threads or None)
    return detector, lambda: ByteTracker(ByteTrackConfig(low_thresh=0.25))


def build_extractor(name: str):
    if name == "none":
        return None
    if name == "doctr":
        from .doctr_reader import DoctrSpotter

        return DoctrSpotter()
    raise ConfigError(f"unknown extractor {name}")


class LiveService:
    def __init__(self, config: LiveConfig, detector=None, tracker_factory=None, extractor=None,
                 source: StreamSource | None = None) -> None:
        self.config = config
        self.stop = threading.Event()
        self.source = source or StreamSource(config.source.url, config.source.id, config.source.rtsp_transport)
        self.scene = Scene.load(config.scene.file) if config.scene.file else None
        self.near_zone = None
        if config.scene.near_zone:
            self.near_zone = next((z for z in self.scene.zones if z.name == config.scene.near_zone), None)
            if self.near_zone is None:
                raise ConfigError(f"scene.near_zone: no zone {config.scene.near_zone!r} in {config.scene.file}")
        self.detector, self.tracker_factory = detector, tracker_factory
        self.extractor = extractor
        self.aggregation = Aggregation()
        self.storage = Path(config.storage.dir)
        self.run_files: RunFiles | None = None
        self.state = LiveState(config.source.id, self.aggregation, self.scene,
                               EventLog(sink=self._sink_event))
        self.monitor = None
        self.api_server = None
        self.version = version_info()
        # Per-run working objects, replaced at every connection.
        self.slot: LatestFrame | None = None
        self.flow: BibFlow | None = None
        self.pipeline = None
        self.run_id: str | None = None
        self.work = threading.Event()
        self.last_analysed: float | None = None
        self.analysed_frames = 0
        self.service_times: deque[float] = deque(maxlen=30)
        self._job_service: dict[int, float] = {}
        self._rates: deque[tuple[float, int, int, int, int]] = deque(maxlen=11)
        self.worker_state = "idle"

    # -- event / job records ---------------------------------------------------

    def _sink_event(self, event: dict) -> None:
        if self.run_files is not None:
            self.run_files.write("events", event)

    def _drain_jobs(self) -> None:
        scheduler = self.flow.scheduler
        for job in scheduler.finished:
            row = job.to_dict()
            row["service_s"] = self._job_service.pop(job._seq, None)
            self.run_files.write("jobs", row)
        scheduler.finished.clear()

    # -- status (API) --------------------------------------------------------------

    def status(self) -> dict:
        slot, run = self.slot, self.state.runs.get(self.state.current_run or "")
        source = {"id": self.config.source.id, "url": redact(self.config.source.url),
                  **self.state.source_status, "run_id": self.state.current_run,
                  "width": run.width if run else None, "height": run.height if run else None,
                  "live_edge": None if slot is None or slot.edge is None else round(slot.edge, 3),
                  "frames_received": slot.received if slot else 0}
        return {
            "service": "race-vision", **{k: v for k, v in self.version.items()},
            "started_at": utc_now(self.state.started_wall), "now": utc_now(),
            "pipeline": {"running": not self.stop.is_set(), "analysis_frames": self.analysed_frames,
                         "extractor": self.config.bib.extractor if self.extractor is not None else "none",
                         "worker": self.worker_state},
            "source": source,
            "monitoring": {"enabled": self.config.monitoring.enabled,
                           "publish_url": redact(self.config.monitoring.publish_url) or None,
                           **(self.monitor.status() if self.monitor is not None else {})},
            "events": {"epoch": self.state.events.epoch, "latest_sequence": self.state.events.sequence},
        }

    # -- telemetry -------------------------------------------------------------------

    def telemetry_row(self) -> dict:
        """One telemetry row (docs/LIVE.md#telemetrie); caller holds the state lock."""
        slot, flow = self.slot, self.flow
        edge = slot.edge if slot is not None else None
        now = time.monotonic()
        outcomes = dict(flow.scheduler.outcomes) if flow is not None else {}
        done = outcomes.get("executed", 0) + outcomes.get("no_hit", 0)
        submitted = sum(outcomes.values()) + (sum(self._pending(flow).values()) if flow else 0)
        self._rates.append((now, slot.received if slot else 0, self.analysed_frames, done, submitted))
        first = self._rates[0]
        span = max(1e-6, now - first[0])
        active = [v for v in self.state.tracks.values() if not v.ended and v.run_id == self.run_id]
        statuses = [(v.bib or {}).get("status", "no_attempt") for v in active]
        mean_service = sum(self.service_times) / len(self.service_times) if self.service_times else None
        submitted_rate = (submitted - first[4]) / span
        row = {
            "time": utc_now(), "run_id": self.run_id, "live_edge": None if edge is None else round(edge, 3),
            "source": {"connected": bool(self.state.source_status.get("connected")),
                       "frames_received": slot.received if slot else 0,
                       "fps_received": round((slot.received - first[1]) / span, 2) if slot else 0.0,
                       "frames_replaced": slot.replaced if slot else 0},
            "analysis": {"frames": self.analysed_frames, "fps": round((self.analysed_frames - first[2]) / span, 2),
                         "lag_s": None if edge is None or self.last_analysed is None
                         else round(edge - self.last_analysed, 3),
                         "rate_skipped": slot.rate_skipped if slot else 0},
            "tracks": {"active": len(active),
                       "confirmed": sum(1 for v in active if v.lifecycle == "confirmed"),
                       "plausible": statuses.count(PLAUSIBLE), "unresolved": statuses.count(UNRESOLVED),
                       "retained": len(self.state.tracks)},
        }
        if flow is not None:
            snap = flow.scheduler.snapshot(edge if edge is not None else 0.0, self.config.telemetry.consumer_delays_s)
            store = flow.store
            backlogs = [b for b in snap["backlog_s"].values() if b is not None]
            row["moments"] = {"base": flow.base_moments, "reserve": flow.reserve_moments,
                              "reserve_held": store.held, "reserve_taken": store.taken,
                              "reserve_evicted": store.evicted, "reserve_released": store.released}
            row["jobs"] = {"pending": snap["pending"], "backlog_s": snap["backlog_s"],
                           "oldest_pending_s": max(backlogs) if backlogs else None,
                           "deadline_margin_s": snap["deadline_margin_s"], "outcomes": outcomes,
                           "done_per_s": round((done - first[3]) / span, 3),
                           "submitted_per_s": round(submitted_rate, 3),
                           "service_s": None if mean_service is None else round(mean_service, 3),
                           # Offered load: arrivals x service time. Above 1 the backlog grows.
                           "load": None if mean_service is None else round(submitted_rate * mean_service, 3)}
        if self.monitor is not None:
            row["monitoring"] = {k: v for k, v in self.monitor.status().items() if k != "error"}
        return row

    @staticmethod
    def _pending(flow: BibFlow) -> dict:
        return {kind: sum(1 for entry in flow.scheduler._heap if entry[3].outcome is None and entry[3].kind == kind)
                for kind in ("base", "follow_up")}

    def _ticker(self) -> None:
        last_log = 0.0
        while not self.stop.wait(1.0):
            with self.state.lock:
                if self.run_id is None:
                    continue
                row = self.telemetry_row()
                self.state.telemetry.append(row)
                if self.run_files is not None:
                    self.run_files.write("telemetry", row)
                for (run_id, track_id), detail in self.state.prune():
                    if run_id != self.run_id:
                        continue                  # recorded when its run ended
                    if self.run_files is not None:
                        self.run_files.write("tracks_final", detail)
                    if self.flow is not None:
                        self.flow.forget(track_id)
            if time.monotonic() - last_log >= 30:
                last_log = time.monotonic()
                jobs = row.get("jobs", {})
                log.info("edge=%s fps=%.1f/%.1f tracks=%d unresolved=%d pending=%s backlog=%s margin=%s load=%s",
                         row["live_edge"], row["analysis"]["fps"], row["source"]["fps_received"],
                         row["tracks"]["active"], row["tracks"]["unresolved"], jobs.get("pending"),
                         jobs.get("oldest_pending_s"), jobs.get("deadline_margin_s"), jobs.get("load"))

    # -- worker ------------------------------------------------------------------------

    def _worker(self, run_stop: threading.Event) -> None:
        flow, slot, run_id = self.flow, self.slot, self.run_id
        while not run_stop.is_set():
            with self.state.lock:
                job = flow.scheduler.next(slot.edge) if slot.edge is not None else None
                if job is None:
                    self.work.clear()
            if job is None:
                self.worker_state = "idle"
                self.work.wait(0.5)
                continue
            self.worker_state = "busy"
            started = time.monotonic()
            try:
                attempt, = self.extractor.extract([BibFlow.query(job)])
            except Exception as exc:
                log.warning("extractor failed on %s: %s", job.moment.moment_id, exc)
                with self.state.lock:
                    flow.skip(job, f"extractor_error: {type(exc).__name__}")
                    self._drain_jobs()
                continue
            service = time.monotonic() - started
            with self.state.lock:
                edge = slot.edge
                self.service_times.append(service)
                self._job_service[job._seq] = round(service, 3)
                applied = flow.apply(job, attempt, edge)
                self.state.bib_applied(run_id, applied, edge)
                self.run_files.write("attempts", applied.attempt.to_dict())
                self._drain_jobs()
        self.worker_state = "stopped"

    # -- one run (one connection) ------------------------------------------------------

    def _labels(self, observations, t: float):
        from .monitor import TrackLabel

        labels = []
        for obs in observations:
            view = self.state.tracks.get((self.run_id, obs.track_id))
            bib = (view.bib if view is not None else None) or {}
            regions = [r.region for r in (view.readings[-5:] if view is not None else [])
                       if r.region is not None and abs(r.media_time - t) <= RECENT_READING_S]
            labels.append(TrackLabel(obs.track_id, tuple(obs.bbox), obs.state, bib.get("leader"),
                                     bib.get("status", "no_attempt"), regions))
        return labels

    def _header(self) -> str:
        row = self.state.telemetry[-1] if self.state.telemetry else None
        if row is None:
            return f"{self.config.source.id}  starting"
        text = (f"{self.config.source.id}  t={row['live_edge']}  tracks={row['tracks']['active']}"
                f"  unresolved={row['tracks']['unresolved']}  fps={row['analysis']['fps']}")
        jobs = row.get("jobs")
        if jobs:
            pending = sum(jobs["pending"].values())
            backlog = jobs["oldest_pending_s"]
            text += f"\npending={pending}  backlog={0.0 if backlog is None else backlog:.1f}s"
            for delay, margin in jobs["deadline_margin_s"].items():
                text += f"  margin({delay}s)={margin:+.1f}s"
        return text

    def _flush_summaries(self, edge: float) -> None:
        for track_id in list(self.pipeline.summaries):
            summary = self.pipeline.summaries.pop(track_id)
            self.state.track_ended(self.run_id, summary, edge)
            view = self.state.tracks.get((self.run_id, track_id))
            row = summary.to_dict()
            if view is not None:
                row["bib"] = {k: v for k, v in (view.bib or {}).items() if k != "_key"}
                row["bib_timeline"] = view.bib_timeline
                row["scene_events"] = view.scene_events
            self.run_files.write("tracks", row)

    def run_once(self, info) -> str:
        from .pipeline import TrackingPipeline

        context, slot, reader = self.source.start(info)
        run_stop = threading.Event()
        with self.state.lock:
            self.slot, self.run_id = slot, context.run_id
            self.analysed_frames, self.last_analysed = 0, None
            self._rates.clear()
            self.service_times.clear()
            self.run_files = RunFiles(self.storage / "runs" / context.run_id, {
                "run_id": context.run_id, "source_id": context.source_id,
                "source_url": redact(self.config.source.url), "started_at": utc_now(),
                "width": info.width, "height": info.height, "source_fps": info.fps,
                "version": self.version, "extractor": self.config.bib.extractor,
                "scene": self.config.scene.file or None, "near_zone": self.config.scene.near_zone or None})
            self.pipeline = TrackingPipeline(self.detector, self.tracker_factory(), width=info.width,
                                             height=info.height, context=context, retain_history=False)
            self.flow = None
            if self.extractor is not None:
                self.flow = BibFlow(CapturePolicy(near_zone=self.near_zone), MomentStore(), Scheduler(),
                                    aggregation=self.aggregation)
            self.state.start_run(context.run_id, info.width, info.height, info.fps)
        log.info("run %s started: %s %dx%d %.2f fps", context.run_id, redact(self.config.source.url),
                 info.width, info.height, info.fps)
        worker = None
        if self.flow is not None:
            worker = threading.Thread(target=self._worker, args=(run_stop,), name="worker", daemon=True)
            worker.start()
        reason = "stopped"
        try:
            for frame, observations in self.pipeline.run(frames_from(slot, self.config.analysis.max_rate_hz,
                                                                     self.stop)):
                with self.state.lock:
                    edge = slot.edge
                    self.analysed_frames += 1
                    self.last_analysed = frame.timestamp
                    self.state.frame_received(self.run_id, edge, slot.edge_wall)
                    self.state.observe(self.run_id, frame.timestamp, observations, edge)
                    self._flush_summaries(edge)
                    if self.flow is not None:
                        persons = [(o.track_id, tuple(o.bbox), o.frame_context) for o in observations]
                        if self.flow.capture(frame.timestamp, persons, frame.image, captured_at=edge):
                            self.work.set()
                        self.flow.store.release_older_than(edge)
                        self._drain_jobs()
                    labels = self._labels(observations, frame.timestamp) if self.monitor is not None else None
                    header = self._header() if self.monitor is not None else None
                if self.monitor is not None:
                    self.monitor.offer(frame.image, labels, header)
            reason = slot.error or ("stopped" if self.stop.is_set() else "end of stream")
        except Exception as exc:
            reason = f"analysis error: {type(exc).__name__}: {exc}"
            log.exception("analysis failed")
        finally:
            slot.close("stopped")
            run_stop.set()
            if worker is not None:
                worker.join(timeout=120)
            with self.state.lock:
                edge = slot.edge if slot.edge is not None else 0.0
                if self.pipeline is not None:
                    self._flush_summaries(edge)
                if self.flow is not None:
                    # Waiting work of this run cannot be evaluated any more: its track ids end with the run.
                    while (job := self.flow.scheduler.next(edge)) is not None:
                        self.flow.skip(job, "run_ended")
                    self._drain_jobs()
                self.state.end_run(self.run_id, reason)
                for run_id, track_id in [k for k in self.state.tracks if k[0] == self.run_id]:
                    self.run_files.write("tracks_final", self.state.track_detail(track_id, run_id))
                row = self.telemetry_row()
                self.state.telemetry.append(row)
                self.run_files.write("telemetry", row)
                self.run_files.close()
                self.run_files = None
        log.info("run %s ended: %s", context.run_id, reason)
        return reason

    # -- service loop --------------------------------------------------------------------

    def serve(self) -> int:
        from .live_api import LiveApi, serve

        config = self.config
        if self.detector is None:
            log.info("loading detector ...")
            self.detector, self.tracker_factory = default_tracking(config.analysis.device, config.analysis.threads)
        if self.extractor is None and config.bib.extractor != "none":
            log.info("loading extractor %s ...", config.bib.extractor)
            self.extractor = build_extractor(config.bib.extractor)
        self.storage.mkdir(parents=True, exist_ok=True)
        if config.api.enabled:
            self.api_server = serve(LiveApi(self.state, self.status), config.api.listen, config.api.port)
            log.info("API on http://%s:%d/api/v1/status", config.api.listen, config.api.port)
        if config.monitoring.enabled:
            from .monitor import MonitorPublisher

            self.monitor = MonitorPublisher(config.monitoring.publish_url, config.monitoring.fps,
                                            config.monitoring.width)
            self.monitor.start()
            log.info("monitoring to %s", redact(config.monitoring.publish_url))
        threading.Thread(target=self._ticker, name="ticker", daemon=True).start()

        backoff = 1.0
        while not self.stop.is_set():
            try:
                info = self.source.probe()
            except VideoError as exc:
                message = str(exc).strip().splitlines()[-1] if str(exc).strip() else "unreachable"
                with self.state.lock:
                    self.state.source_status.update(connected=False, state="unreachable", error=message)
                log.warning("source %s not available (%s); retrying in %.0f s",
                            redact(config.source.url), message, backoff)
                self.stop.wait(backoff)
                backoff = min(backoff * 2, 30.0)
                continue
            backoff = 1.0
            self.run_once(info)
            if not self.stop.is_set():
                with self.state.lock:
                    self.state.source_status["reconnects"] += 1
                self.stop.wait(1.0)
        if self.monitor is not None:
            self.monitor.stop()
        if self.api_server is not None:
            self.api_server.shutdown()
        return 0


# -- check ---------------------------------------------------------------------------

def _version_tuple(text: str):
    digits = text.strip().lstrip("v").split("-")[0].split(".")
    try:
        return tuple(int(d) for d in digits[:3])
    except ValueError:
        return None


def _mediamtx_api_version(api: str) -> str:
    with urllib.request.urlopen(api.rstrip("/") + "/v3/info", timeout=5) as response:
        return json.loads(response.read().decode("utf-8")).get("version", "")


def check(config: LiveConfig) -> int:
    """Dependency and reachability check; exit code 1 when something required fails."""
    results: list[tuple[str, str, str]] = []

    def report(level: str, what: str, detail: str) -> None:
        results.append((level, what, detail))
        print(f"{level:5s} {what}: {detail}")

    report("OK", "config", config.path or "(in memory)")
    report("OK", "version", " ".join(f"{k}={v}" for k, v in version_info().items()))
    for tool in ("ffmpeg", "ffprobe"):
        path = shutil.which(tool)
        report("OK" if path else "FAIL", tool, path or "not found (apt install ffmpeg)")

    def mediamtx(label: str, url: str, api: str) -> None:
        minimum = ".".join(map(str, MIN_MEDIAMTX_VERSION))
        if api:
            try:
                version = _mediamtx_api_version(api)
            except Exception as exc:
                report("WARN", f"{label} MediaMTX", f"API {api} not reachable ({exc}); version unknown")
                return
            parsed = _version_tuple(version)
            level = "OK" if parsed is not None and parsed >= MIN_MEDIAMTX_VERSION else "FAIL"
            report(level, f"{label} MediaMTX", f"{version} via {api} (minimum {minimum})")
            return
        host = urlsplit(url).hostname or ""
        local_binary = "/usr/local/bin/mediamtx"
        if host in ("127.0.0.1", "localhost", "::1") and os.access(local_binary, os.X_OK):
            output = subprocess.run([local_binary, "--version"], capture_output=True, text=True).stdout
            parsed = _version_tuple(output)
            level = "OK" if parsed is not None and parsed >= MIN_MEDIAMTX_VERSION else "FAIL"
            report(level, f"{label} MediaMTX", f"{output.strip()} (local binary; minimum {minimum})")
        else:
            report("INFO", f"{label} MediaMTX", f"version not checked: remote host without mediamtx_api "
                                                f"(minimum {minimum})")

    source = StreamSource(config.source.url, config.source.id, config.source.rtsp_transport, probe_timeout=10)
    try:
        info = source.probe()
        report("OK", "source", f"{redact(config.source.url)}: {info.width}x{info.height}, {info.fps:.2f} fps")
    except VideoError as exc:
        # A camera that is not publishing yet is normal before an event; the service keeps retrying.
        report("WARN", "source", f"{redact(config.source.url)} not readable now: {str(exc).strip().splitlines()[-1]}")
    mediamtx("source", config.source.url, config.source.mediamtx_api)

    if config.monitoring.enabled:
        target = urlsplit(config.monitoring.publish_url)
        port = target.port or (322 if target.scheme == "rtsps" else 8554)
        try:
            socket.create_connection((target.hostname, port), timeout=5).close()
            report("OK", "monitoring target", f"{target.hostname}:{port} reachable")
        except OSError as exc:
            report("WARN", "monitoring target", f"{target.hostname}:{port} not reachable ({exc.strerror or exc})")
        mediamtx("monitoring", config.monitoring.publish_url, config.monitoring.mediamtx_api)
    else:
        report("INFO", "monitoring", "disabled")

    if config.bib.extractor == "doctr":
        try:
            import doctr  # noqa: F401

            report("OK", "extractor", f"doctr {getattr(doctr, '__version__', '?')}")
        except ImportError:
            report("FAIL", "extractor", "doctr not installed (requirements-ocr.txt) -- or set bib.extractor: none")
    else:
        report("INFO", "extractor", "none: tracking only, no BIB evidence")
    if config.scene.file:
        try:
            scene = Scene.load(config.scene.file)
            zones = [z.name for z in scene.zones]
            ok = not config.scene.near_zone or config.scene.near_zone in zones
            report("OK" if ok else "FAIL", "scene",
                   f"{config.scene.file}: zones {zones}, lines {[l.name for l in scene.lines]}")
        except (OSError, ValueError, KeyError) as exc:
            report("FAIL", "scene", f"{config.scene.file}: {exc}")
    storage = Path(config.storage.dir)
    probe = storage if storage.exists() else storage.parent
    report("OK" if os.access(probe, os.W_OK) else "WARN", "storage",
           f"{storage} {'writable' if os.access(probe, os.W_OK) else 'not writable for this user'}")
    if config.api.enabled:
        url = api_status_url(config)
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                running = json.loads(response.read().decode("utf-8")).get("service") == "race-vision"
            report("INFO", "api", f"{url}: {'answers (service running)' if running else 'answers, not Race Vision'}")
        except OSError:
            report("INFO", "api", f"{url}: no answer (service not running, or port used by something else)")
    else:
        report("INFO", "api", "disabled")
    return 1 if any(level == "FAIL" for level, _, _ in results) else 0


# -- entry -----------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="race-vision", description="Race Vision live service")
    parser.add_argument("command", choices=("run", "check"))
    parser.add_argument("--config", default=os.environ.get("RACE_VISION_CONFIG", "/etc/race-vision/race-vision.yml"))
    args = parser.parse_args(argv)
    try:
        config = load(args.config)
    except ConfigError as exc:
        print(f"race-vision: configuration error: {exc}", file=sys.stderr)
        return 2
    if args.command == "check":
        return check(config)

    logging.basicConfig(level=config.logging.level.upper(), format="%(levelname)s %(name)s: %(message)s")
    # Model downloads log every HTTP request at INFO; keep the journal to Race Vision's own lines.
    for noisy in ("httpx", "huggingface_hub"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    try:
        service = LiveService(config)
    except (ConfigError, OSError, ValueError) as exc:
        print(f"race-vision: {exc}", file=sys.stderr)
        return 2

    def terminate(signum, _frame):
        log.info("signal %d: stopping", signum)
        service.stop.set()

    signal.signal(signal.SIGTERM, terminate)
    signal.signal(signal.SIGINT, terminate)
    return service.serve()


if __name__ == "__main__":
    raise SystemExit(main())
