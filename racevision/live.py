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
import uuid
import hashlib
import logging
import os
import signal
import subprocess
import sys
import threading
import time
from collections import deque
from dataclasses import asdict, replace
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .bib_flow import BibFlow
from .bib_attribution import TorsoAttributor
from .bib_track import PLAUSIBLE, UNRESOLVED, Aggregation
from .live_config import AUTO, ConfigError, LiveConfig, load, monitoring_url, redact
from .live_state import EventLog, LiveState, utc_now
from .moments import CapturePolicy, MomentStore
from .resources import ResourceUsage
from .scene import Scene
from .scheduler import Scheduler
from .stream import LatestFrame, StreamSource, frames_from
from .context import SourceContext
from .video import VideoError

log = logging.getLogger("racevision.live")

ROOT = Path(__file__).resolve().parent.parent
EXIT_CONFIG = 2                            # invalid configuration; systemd: RestartPreventExitStatus=2
# Waiting base jobs per track under overload; a more promising view replaces the least promising one
# (racevision/scheduler.py, measured in docs/OVERLOAD_V1.md).
BASE_JOBS_PER_TRACK = 2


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
    NAMES = ("events", "jobs", "attempts", "telemetry", "tracks", "tracks_final", "capture")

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
        from .doctr_reader import FastDoctrSpotter

        return FastDoctrSpotter()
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
        self.start_ages: deque[float] = deque(maxlen=30)       # media seconds from image to start of evaluation
        self._job_service: dict[int, float] = {}
        self._rates: deque[tuple[float, int, int, int, int]] = deque(maxlen=11)
        self.worker_state = "idle"
        self.resource_usage = ResourceUsage()
        self.resource_status = self.resource_usage.sample()
        from .workbench import Workbench
        self.workbench = Workbench(self)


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

    def monitor_frame(self):
        """Expose only a rendered frame of the currently connected run."""
        if self.workbench.capture_mode!='production' or not self.workbench.capture_enabled:return None
        snapshot = self.monitor.snapshot() if self.monitor is not None else None
        if (snapshot is None or not self.state.source_status["connected"]
                or snapshot[1] != self.state.current_run):
            return None
        return snapshot

    def status(self) -> dict:
        slot, run = self.slot, self.state.runs.get(self.state.current_run or "")
        selected=self.workbench.selected_source
        address = urlsplit(selected['value'])
        views = [view for (run_id, _), view in self.state.tracks.items() if run_id == self.state.current_run]
        source = {"id": selected["id"], "url": redact(selected["value"]), "kind":selected["kind"],
                  "server": address.hostname, "port": address.port or 554,
                  "stream": unquote(address.path.lstrip("/")), "rtsp_transport": self.config.source.rtsp_transport,
                  **self.state.source_status, "run_id": self.state.current_run,
                  "width": run.width if run else None, "height": run.height if run else None,
                  "live_edge": None if slot is None or slot.edge is None else round(slot.edge, 3),
                  "frames_received": slot.received if slot else 0}
        return {
            "service": "race-vision", **{k: v for k, v in self.version.items()},
            "profile": self.config.profile or None,
            "configuration": {"path": str(Path(self.config.path).resolve()) if self.config.path else None,
                              "api": asdict(self.config.api), "analysis": asdict(self.config.analysis),
                              "bib": asdict(self.config.bib), "scene": asdict(self.config.scene),
                              "storage": asdict(self.config.storage)},
            "bib_counts": {"scope": "retained tracks of current run",
                           "readings": sum(len(view.readings) for view in views),
                           "plausible_tracks": sum((view.bib or {}).get("status") == PLAUSIBLE for view in views)},
            "resources": self.resource_status,
            "started_at": utc_now(self.state.started_wall), "now": utc_now(),
            "pipeline": {"running": not self.stop.is_set(), "analysis_frames": self.analysed_frames,
                         "extractor": self.config.bib.extractor if self.extractor is not None else "none",
                         "reader": type(self.extractor).__name__ if self.extractor is not None else None,
                         "worker": self.worker_state},
            "source": source,
            "monitoring": {"enabled": self.config.monitoring.enabled,
                           "publish_url": redact(monitoring_url(self.config)) if self.config.monitoring.enabled else None,
                           "publish_url_derived": self.config.monitoring.publish_url.strip() in ("", AUTO),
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
        mean_age = sum(self.start_ages) / len(self.start_ages) if self.start_ages else None
        submitted_rate = (submitted - first[4]) / span
        row = {
            "time": utc_now(), "run_id": self.run_id, "live_edge": None if edge is None else round(edge, 3),
            "resources": self.resource_status,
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
            row["jobs"] = {"pending": snap["pending"], "pending_tracks": snap["pending_tracks"], "backlog_s": snap["backlog_s"],
                           "oldest_pending_s": max(backlogs) if backlogs else None,
                           "deadline_margin_s": snap["deadline_margin_s"], "outcomes": outcomes,
                           "done_per_s": round((done - first[3]) / span, 3),
                           "submitted_per_s": round(submitted_rate, 3),
                           "service_s": None if mean_service is None else round(mean_service, 3),
                           # How old evaluated moments are when their turn comes; backlog_s is the oldest waiting one.
                           "age_at_start_s": None if mean_age is None else round(mean_age, 3),
                           # Offered load: arrivals x service time. Above 1 the backlog grows.
                           "load": None if mean_service is None else round(submitted_rate * mean_service, 3)}
        if self.monitor is not None:
            row["monitoring"] = {k: v for k, v in self.monitor.status().items() if k != "error"}
        return row

    @staticmethod
    def _pending(flow: BibFlow) -> dict:
        return flow.scheduler.pending()

    def _ticker(self) -> None:
        last_log = 0.0
        while not self.stop.wait(1.0):
            try:
                resources = self.resource_usage.sample()
                with self.state.lock:
                    self.resource_status = resources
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
                            self.flow.forget(track_id, self.slot.edge)
                    if self.flow is not None and self.slot.edge is not None:
                        self.flow.attributor.prune(self.slot.edge)
                if time.monotonic() - last_log >= 30:
                    last_log = time.monotonic()
                    jobs = row.get("jobs", {})
                    log.info("edge=%s fps=%.1f/%.1f tracks=%d unresolved=%d pending=%s backlog=%s margin=%s load=%s",
                             row["live_edge"], row["analysis"]["fps"], row["source"]["fps_received"],
                             row["tracks"]["active"], row["tracks"]["unresolved"], jobs.get("pending"),
                             jobs.get("oldest_pending_s"), jobs.get("deadline_margin_s"), jobs.get("load"))
            except Exception:
                log.exception("telemetry tick failed; retrying on next tick")

    # -- worker ------------------------------------------------------------------------

    def _worker(self, run_stop: threading.Event, generation=None) -> None:
        flow, slot, run_id = self.flow, self.slot, self.run_id
        while not run_stop.is_set():
            with self.state.lock:
                allowed=generation is None or (generation==self.workbench.capture_generation and self.workbench.capture_enabled)
                job = flow.scheduler.next(slot.edge) if slot.edge is not None and allowed else None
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
                self.start_ages.append(job.started_at - job.moment.media_time)
                self._job_service[job._seq] = round(service, 3)
                if generation is not None and (generation!=self.workbench.capture_generation or not self.workbench.capture_enabled):
                    flow.skip(job,'capture_section_changed')
                    self.run_files.write('attempts',{**attempt.to_dict(),'discarded':'capture_section_changed'})
                    self._drain_jobs()
                    continue
                applied = flow.apply(job, attempt, edge)
                self.state.bib_applied(run_id, applied, edge)
                self.run_files.write("attempts", applied.attempt.to_dict())
                self._drain_jobs()
        self.worker_state = "stopped"

    # -- one acquisition section ------------------------------------------------------

    def _labels(self, observations, t: float):
        from .monitor import TrackLabel, track_label

        labels = []
        for obs in observations:
            view = self.state.tracks.get((self.run_id, obs.track_id))
            labels.append(track_label(view, obs.bbox, obs.state, t, bool(self.scene and self.scene.lines)) if view is not None else
                          TrackLabel(obs.track_id, tuple(obs.bbox), obs.state))
        return labels

    def _header(self) -> str:
        row = self.state.telemetry[-1] if self.state.telemetry else None
        profile = self.config.profile or self.config.source.id
        if row is None:
            return f"profile: {profile}  starting"
        jobs = row.get("jobs") or {}
        pending = sum(jobs.get("pending", {}).values())
        text = (f"{profile.upper()} | {row['analysis']['fps']} fps"
                f" | Tracks {row['tracks']['active']} | ? {row['tracks']['unresolved']}"
                f" | Q {pending} jobs/{jobs.get('pending_tracks', 0)} tracks")
        text += (f"\nrun {self.run_id or '—'} | v{self.version.get('version', '?')}"
                 f" {self.version.get('commit') or 'unknown'}"
                 f"{'*' if self.version.get('dirty') else ''}")
        if self.config.monitoring.details and jobs:
            age = jobs.get('oldest_pending_s') or 0
            text += f"\noldest: {age:.1f}s"
            for delay, margin in jobs.get('deadline_margin_s', {}).items():
                text += f"  margin({delay}s): {margin:+.1f}s"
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

    def _section_frames(self, frames, context, generation):
        for frame in frames:
            if self.stop.is_set() or generation!=self.workbench.capture_generation or not self.workbench.capture_enabled:
                return
            yield replace(frame,context=context)

    def run_once(self, info) -> str:
        """Keep one decoder connected across multiple immutable acquisition sections."""
        connection, slot, reader=self.source.start(info)
        self.slot=slot;self.workbench.connection_id=connection.run_id
        self.workbench.view_cache=None;self.workbench.analysis_packet=None
        frames=iter(frames_from(slot,self.config.analysis.max_rate_hz,self.stop))
        first=True;reason='end of stream'
        with self.state.lock:self.state.source_status.update(connected=True,state='connected',error=None)
        try:
            while not self.stop.is_set():
                if not self.workbench.capture_enabled:
                    item=slot.take(timeout=.1)
                    if item:
                        with self.state.lock:self.state.source_status['last_frame_at']=utc_now(item.wall)
                    if slot.closed:break
                    continue
                if slot.closed and not first:break
                with self.state.lock:
                    generation=self.workbench.capture_generation
                    context=connection if first else SourceContext(connection.source_id,uuid.uuid4().hex)
                    if self.workbench.config_version is None:
                        self.workbench.config_version=hashlib.sha256(json.dumps(self.workbench.active,sort_keys=True).encode()).hexdigest()
                first=False
                reason=self._run_section(info,context,slot,frames,generation)
                if reason.startswith('analysis error:'):break
                if slot.closed:break
            return slot.error or reason
        finally:
            slot.close('stopped');frames.close();reader.join()
            with self.state.lock:self.state.source_status.update(connected=False,state='disconnected',error=slot.error or reason)

    def _run_section(self, info, context, slot, frames, generation) -> str:
        from .pipeline import TrackingPipeline

        run_stop = threading.Event()
        with self.state.lock:
            self.slot, self.run_id = slot, context.run_id
            self.analysed_frames, self.last_analysed = 0, None
            self._rates.clear()
            self.service_times.clear()
            self.start_ages.clear()
            self.run_files = RunFiles(self.storage / "runs" / context.run_id, {
                "run_id": context.run_id, "source_id": context.source_id,
                "source_url": redact(self.workbench.selected_source["value"]), "source_kind":self.workbench.selected_source["kind"], "started_at": utc_now(),
                "width": info.width, "height": info.height, "source_fps": info.fps,
                "version": self.version, "extractor": self.config.bib.extractor,
                "scene": self.config.scene.file or None, "near_zone": self.config.scene.near_zone or None,
                "capture_regions": self.workbench.active, "connection_id":self.workbench.connection_id,
                "mode":self.workbench.capture_mode,"config_version":self.workbench.config_version})
            self.pipeline = TrackingPipeline(self.detector, self.tracker_factory(), width=info.width,
                                             height=info.height, context=context, retain_history=False)
            self.flow = None
            from .capture_regions import RegionEvaluator
            self.region_observer = RegionEvaluator(self.workbench.active) if any(a['enabled'] for a in self.workbench.active['areas']) else None
            self.workbench.raw_frame = None
            self.workbench.live_decisions = {}
            if self.extractor is not None:
                # A result later than the slowest consumer is too late for all of them; without any
                # consumer delay the scheduler's own default applies.
                delays = self.config.telemetry.consumer_delays_s
                scheduler = Scheduler(**({"stale_after": max(delays)} if delays else {}),
                                      per_track=BASE_JOBS_PER_TRACK, order="promise")
                regions = self.region_observer
                self.flow = BibFlow(CapturePolicy(near_zone=self.near_zone), MomentStore(), scheduler,
                                    attributor=TorsoAttributor(history_s=120.0), aggregation=self.aggregation, regions=regions)
            if self.monitor:self.monitor.set_enabled(self.workbench.capture_mode=='production')
            self.state.source_id=context.source_id
            self.state.start_run(context.run_id, info.width, info.height, info.fps,
                                 mode=self.workbench.capture_mode,config_version=self.workbench.config_version,
                                 connection_id=self.workbench.connection_id)
        log.info("run %s started: %s %dx%d %.2f fps", context.run_id, redact(self.workbench.selected_source["value"]),
                 info.width, info.height, info.fps)
        worker = None
        if self.flow is not None:
            worker = threading.Thread(target=self._worker, args=(run_stop,generation), name="worker", daemon=True)
            worker.start()
        reason = "stopped"
        try:
            for frame, observations in self.pipeline.run(self._section_frames(frames,context,generation)):
                with self.state.lock:
                    if generation!=self.workbench.capture_generation or not self.workbench.capture_enabled:
                        continue  # A detector call already in flight is not a new observation after pause.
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
                        for tid in self.flow.identity_resets:
                            self.state.identity_reset(self.run_id, tid, frame.timestamp, edge)
                        self.workbench.live_decisions = {str(o.track_id): {
                            "track_id": o.track_id, "bbox": list(o.bbox),
                            "decision": self.flow.region_decisions.get(o.track_id),
                        } for o in observations}
                        self.flow.store.release_older_than(edge)
                        self._drain_jobs()
                    if self.region_observer is not None:
                        if self.flow is None:
                            persons = [(o.track_id, tuple(o.bbox), o.frame_context) for o in observations]
                            decisions = self.region_observer.evaluate(frame.timestamp, persons)
                        else:
                            decisions = self.flow.region_decisions
                        self.run_files.write("capture", {"media_time": frame.timestamp, "decisions": decisions,
                                                        "avoided_base": self.flow.avoided_base if self.flow else 0})
                        for tid, decision in decisions.items():
                            view = self.state.tracks.get((self.run_id, tid))
                            if view is not None:
                                view.capture = decision
                                for a in decision["areas"]:
                                    if a["crossed_at"] is not None:
                                        event = {"kind": "cross", "name": a["area_id"], "media_time": a["crossed_at"], "known_at": edge}
                                        view.scene_events.append(event)
                                        self.state.emit("line_crossed", source_id=self.config.source.id, run_id=self.run_id,
                                                               track_id=tid, media_time=a["crossed_at"], known_at=edge,
                                                               line=a["area_id"], origin="capture_regions")
                        self.workbench.live_decisions = {str(o.track_id): {"track_id": o.track_id, "bbox": list(o.bbox),
                            "decision": decisions[o.track_id], "bib": (self.state.tracks.get((self.run_id,o.track_id)).bib or {})}
                            for o in observations}
                    self.workbench.analysis_packet={'generation':generation,'frame':frame,'run_id':self.run_id,
                        'tracks':[{'track_id':o.track_id,'bbox':list(o.bbox),
                                   'decision':self.workbench.live_decisions.get(str(o.track_id),{}).get('decision')} for o in observations]}
                    if time.monotonic() < self.workbench.preview_until and time.monotonic()-self.workbench.preview_at>.5:
                        from .moments import encode_pixels
                        self.workbench.raw_frame=encode_pixels(frame.image);self.workbench.preview_at=time.monotonic()
                    labels = self._labels(observations, frame.timestamp) if self.monitor is not None else None
                    header = self._header() if self.monitor is not None else None
                if self.monitor is not None and self.workbench.capture_mode=='production':
                    with self.state.lock:
                        if generation==self.workbench.capture_generation and self.workbench.capture_enabled:
                            self.monitor.offer(frame.image, labels, header, self.run_id, frame.timestamp)
            reason = "capture_section_changed" if generation!=self.workbench.capture_generation else slot.error or ("stopped" if self.stop.is_set() else "end of stream")
        except Exception as exc:
            reason = f"analysis error: {type(exc).__name__}: {exc}"
            log.exception("analysis failed")
        finally:
            reason = reason.replace(self.config.source.url, redact(self.config.source.url))
            run_stop.set()
            self.workbench.raw_frame = None
            if worker is not None:
                worker.join()  # never start another source while old OCR still owns the models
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
                if not slot.closed:self.state.source_status.update(connected=True,state='connected',error=None)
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
        self.storage.mkdir(parents=True, exist_ok=True)
        if config.api.enabled:
            self.api_server = serve(LiveApi(self.state, self.status, self.monitor_frame, self.workbench),
                                    config.api.listen, config.api.port)
            log.info("API on http://%s:%d/api/v1/status", config.api.listen, config.api.port)
        if config.monitoring.enabled:
            from .monitor import MonitorPublisher

            target = monitoring_url(config)
            self.monitor = MonitorPublisher(target, config.monitoring.fps, config.monitoring.width)
            self.monitor.scene = self.scene
            self.monitor.details = config.monitoring.details
            self.monitor.background_opacity = config.monitoring.background_opacity
            self.monitor.font_size = config.monitoring.font_size
            self.monitor.start()
            log.info("monitoring to %s", redact(target))
        threading.Thread(target=self._ticker, name="ticker", daemon=True).start()
        try:
            if self.detector is None:
                log.info("loading detector ...")
                self.detector, self.tracker_factory = default_tracking(config.analysis.device, config.analysis.threads)
            if self.extractor is None and config.bib.extractor != "none":
                log.info("loading extractor %s ...", config.bib.extractor)
                self.extractor = build_extractor(config.bib.extractor)
            self._source_loop()
        finally:
            self.stop.set()
            if self.monitor is not None:
                self.monitor.stop()
            if self.api_server is not None:
                self.api_server.shutdown()
                self.api_server.server_close()
        return 0

    def _source_loop(self) -> None:
        config = self.config
        backoff = 1.0
        last_source_warning = None
        while not self.stop.is_set():
            if self.workbench.source_request is not None:
                with self.workbench.lock:
                    request=self.workbench.source_request;self.workbench.source_request=None
                self.source=StreamSource(request['value'],request['id'],config.source.rtsp_transport,
                                         kind=request['kind'],start=request.get('start',0),pts_offset=request.get('pts_offset',0))
                if request.get('media_paused'):self.source.media_paused.set()
                self.workbench.analysis_packet=None;self.workbench.view_cache=None
            if self.workbench.pending is not None:
                self.workbench.execute_pending()
                continue
            if self.workbench.paused.is_set():
                self.stop.wait(.1)
                continue
            try:
                info = self.source.probe()
            except VideoError as exc:
                message = str(exc).strip().splitlines()[-1] if str(exc).strip() else "unreachable"
                message = message.replace(self.workbench.selected_source["value"], redact(self.workbench.selected_source["value"]))
                with self.state.lock:
                    self.state.source_status.update(connected=False, state="unreachable", error=message)
                now = time.monotonic()
                if backoff < 30.0 or last_source_warning is None:
                    log.warning("source %s not available (%s); retrying in %.0f s",
                                redact(self.workbench.selected_source["value"]), message, backoff)
                    last_source_warning = now
                elif now - last_source_warning >= 300.0:
                    log.warning("source still unavailable %s (%s); retrying in %.0f s",
                                redact(self.workbench.selected_source["value"]), message, backoff)
                    last_source_warning = now
                else:
                    log.debug("source %s not available (%s); retrying in %.0f s",
                              redact(self.workbench.selected_source["value"]), message, backoff)
                self.stop.wait(backoff)
                backoff = min(backoff * 2, 30.0)
                continue
            backoff = 1.0
            last_source_warning = None
            log.info("source connected %s", redact(self.workbench.selected_source["value"]))
            if self.workbench.paused.is_set() or self.workbench.source_request is not None:
                continue
            reason = self.run_once(info)
            if getattr(self.source,'kind','rtsp')=='file' and self.workbench.source_request is None:
                self.workbench.paused.set()
                self.workbench.capture_enabled=False
            if self.workbench.source_request is not None or self.workbench.paused.is_set():continue
            if not self.stop.is_set():
                if not reason.startswith("analysis error:"):
                    log.warning("source lost %s (%s)", redact(self.workbench.selected_source["value"]), reason)
                    last_source_warning = time.monotonic()
                with self.state.lock:
                    self.state.source_status["reconnects"] += 1
                self.stop.wait(1.0)


# -- entry -----------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="race-vision", description="Race Vision live service")
    parser.add_argument("command", choices=("run", "check"))
    parser.add_argument("--config", default=os.environ.get("RACE_VISION_CONFIG", "/etc/race-vision/race-vision.yml"))
    parser.add_argument("--paused", action="store_true", help="start GUI without connecting live source; select local replay in /monitor")
    parser.add_argument("--profile", default=None, help="select a stream profile (overrides config profile)")
    parser.add_argument("--config-only", action="store_true",
                        help="check: only the file, local permissions and the device, no network checks")
    args = parser.parse_args(argv)
    if args.command == "check":
        from .live_check import run_check

        return run_check(args.config, config_only=args.config_only, profile=args.profile)

    # An invalid operator configuration exits with EXIT_CONFIG; the systemd unit does not restart on
    # it (RestartPreventExitStatus), because retrying cannot help. Runtime failures exit otherwise and
    # are restarted.
    try:
        config = load(args.config, profile=args.profile)
    except ConfigError as exc:
        print(f"race-vision: configuration error: {exc} (check with: sudo race-vision check)", file=sys.stderr)
        return EXIT_CONFIG
    from .live_check import device_problem

    problem = device_problem(config.analysis.device)
    if problem:
        print(f"race-vision: configuration error: analysis.device: {problem}", file=sys.stderr)
        return EXIT_CONFIG

    logging.basicConfig(level=config.logging.level.upper(), format="%(levelname)s %(name)s: %(message)s")
    # Model downloads log every HTTP request at INFO; keep the journal to Race Vision's own lines.
    for noisy in ("httpx", "huggingface_hub"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    try:
        service = LiveService(config)
        if args.paused:
            service.workbench.paused.set()
    except (ConfigError, OSError, ValueError) as exc:
        print(f"race-vision: configuration error: {exc} (check with: sudo race-vision check)", file=sys.stderr)
        return EXIT_CONFIG

    def terminate(signum, _frame):
        log.info("signal %d: stopping", signum)
        service.stop.set()

    signal.signal(signal.SIGTERM, terminate)
    signal.signal(signal.SIGINT, terminate)
    return service.serve()


if __name__ == "__main__":
    raise SystemExit(main())
