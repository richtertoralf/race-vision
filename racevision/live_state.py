"""What the live service knows, and the order in which it came to know it.

docs/LIVE.md, docs/API.md. Two views of the same facts:

* **current state** -- runs, active and recently ended tracks, their BIB
  state and telemetry, for ``/api/v1/status``, ``/tracks`` ...
* **events** -- every change in knowledge order, numbered by a monotone
  ``sequence`` within one service instance (``epoch``), for polling consumers
  (``/api/v1/events?since=``). Nothing is overwritten: a track's number can
  become known long after the track ended (late binding); that is a new
  event with a later ``known_at`` about an earlier ``media_time``.

Times: ``media_time`` is when something was in the picture; ``known_at`` is
the live edge (media time of the newest received frame) when Race Vision knew
it; both in seconds of the run's media time domain. ``recorded_at`` is the
UTC wall clock of the service when it wrote the event. Track ids are unique
only within a run (``run_id``); a reconnect starts a new run.

Not thread-safe by itself: callers hold ``LiveState.lock``.
"""

from __future__ import annotations

import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

from .bib_flow import Applied
from .bib_track import PLAUSIBLE, Aggregation, NumberReading, Presence, lookup
from .scene import Scene, line_crossing

EVENT_TYPES = ("run_started", "run_ended", "track_started", "track_ended", "line_crossed",
               "bib_reading", "bib_candidates_changed", "bib_plausible", "track_identity_reset")


def utc_now(wall: float | None = None) -> str:
    return datetime.fromtimestamp(time.time() if wall is None else wall, timezone.utc) \
        .isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _r(value: float | None) -> float | None:
    return None if value is None else round(float(value), 3)


class EventLog:
    """Numbered events of one service instance, bounded in memory, optionally mirrored to a sink.

    A cursor is ``"<epoch>:<sequence>"``. A cursor of another epoch (service
    restarted) or older than the oldest retained event cannot be continued;
    the answer then says ``reset`` or ``gap`` and the consumer reloads the
    current state.
    """

    def __init__(self, epoch: str | None = None, maxlen: int = 100_000,
                 sink: Callable[[dict], None] | None = None) -> None:
        self.epoch = epoch or uuid.uuid4().hex[:12]
        self.sequence = 0
        self._events: deque[dict] = deque(maxlen=maxlen)
        self.sink = sink

    def emit(self, type_: str, **fields) -> dict:
        if type_ not in EVENT_TYPES:
            raise ValueError(f"unknown event type: {type_}")
        self.sequence += 1
        event = {"sequence": self.sequence, "type": type_, **fields, "recorded_at": utc_now()}
        self._events.append(event)
        if self.sink is not None:
            self.sink(event)
        return event

    def cursor(self, sequence: int | None = None) -> str:
        return f"{self.epoch}:{self.sequence if sequence is None else sequence}"

    def since(self, cursor: str | None, limit: int = 1000) -> dict:
        """Events after ``cursor`` in sequence order (at most ``limit``)."""
        oldest = self._events[0]["sequence"] if self._events else self.sequence + 1
        reset = gap = False
        after = 0
        if cursor:
            epoch, _, number = cursor.partition(":")
            if epoch != self.epoch or not number.isdigit():
                reset = True
            else:
                after = int(number)
                if after > self.sequence:
                    reset = True
                    after = 0
                elif after + 1 < oldest:
                    gap = True
        if reset:
            after = 0
        start = max(0, after + 1 - oldest)
        events = [self._events[i] for i in range(start, min(len(self._events), start + max(1, limit)))]
        last = events[-1]["sequence"] if events else max(after, oldest - 1)
        return {"epoch": self.epoch, "events": events, "next": self.cursor(last), "reset": reset, "gap": gap,
                "oldest_sequence": oldest if self._events else None, "latest_sequence": self.sequence,
                "more": bool(events) and last < self.sequence}


@dataclass
class TrackView:
    run_id: str
    track_id: int
    first_seen: float
    last_seen: float
    started_known_at: float
    lifecycle: str
    bbox: tuple[float, float, float, float]
    ended: bool = False
    ended_known_at: float | None = None
    ended_wall: float | None = None
    role: str | None = None
    scene_events: list[dict] = field(default_factory=list)
    readings: list[NumberReading] = field(default_factory=list)
    attempts: list[tuple[float, bool]] = field(default_factory=list)
    bib: dict | None = None                 # latest state (leader, status, candidates, known_at)
    bib_timeline: list[dict] = field(default_factory=list)
    plausible_leader: str | None = None     # leader of the last bib_plausible event
    _last: tuple[float, tuple] | None = None
    capture: dict | None = None

    def presence(self) -> Presence:
        return Presence(self.track_id, self.first_seen, self.last_seen)

    def summary(self) -> dict:
        bib = self.bib or {"leader": None, "status": "no_attempt", "known_at": None}
        return {"run_id": self.run_id, "track_id": self.track_id, "active": not self.ended,
                "first_seen": _r(self.first_seen), "last_seen": _r(self.last_seen),
                "started_known_at": _r(self.started_known_at), "ended_known_at": _r(self.ended_known_at),
                "lifecycle": self.lifecycle, "role": self.role, "bbox": [round(v, 1) for v in self.bbox],
                "bib": {"leader": bib["leader"], "status": bib["status"], "known_at": bib.get("known_at"),
                        "candidates": bib.get("candidates", [])[:3]},
                "attempts": len(self.attempts), "readings": len(self.readings), "capture": self.capture,
                "line_crossings": [e for e in self.scene_events if e["kind"] == "cross"]}


@dataclass
class RunView:
    run_id: str
    source_id: str
    started_wall: float
    width: int
    height: int
    source_fps: float
    first_media_time: float | None = None
    first_received_wall: float | None = None
    edge: float | None = None
    ended_wall: float | None = None
    end_reason: str | None = None
    mode: str = "production"
    config_version: str | None = None
    connection_id: str | None = None

    def to_dict(self) -> dict:
        return {"run_id": self.run_id, "source_id": self.source_id, "mode": self.mode,
                "config_version": self.config_version, "connection_id": self.connection_id, "started_at": utc_now(self.started_wall),
                "ended_at": None if self.ended_wall is None else utc_now(self.ended_wall),
                "end_reason": self.end_reason, "width": self.width, "height": self.height,
                "source_fps": round(self.source_fps, 3), "live_edge": _r(self.edge),
                # Receipt anchor: the first frame's media time and the wall clock when it was received.
                # Includes network and decoder latency; it is not a measured capture time.
                "clock_anchor": None if self.first_media_time is None else {
                    "media_time": _r(self.first_media_time), "received_at": utc_now(self.first_received_wall),
                    "origin": "receipt"}}


class LiveState:
    def __init__(self, source_id: str, aggregation: Aggregation, scene: Scene | None = None,
                 events: EventLog | None = None, recent_s: float = 900.0, telemetry_rows: int = 3600) -> None:
        self.lock = threading.RLock()
        self.source_id = source_id
        self.aggregation = aggregation
        self.scene = scene
        self.events = events or EventLog()
        self.recent_s = recent_s
        self.runs: dict[str, RunView] = {}
        self.current_run: str | None = None
        self.tracks: dict[tuple[str, int], TrackView] = {}
        self.telemetry: deque[dict] = deque(maxlen=telemetry_rows)
        self.source_status: dict = {"connected": False, "state": "starting", "error": None,
                                    "reconnects": 0, "last_frame_at": None, "last_connected_at": None}
        self.started_wall = time.time()

    def emit(self, kind, **fields):
        run=self.runs.get(fields.get('run_id'))
        if run:fields['source_id']=run.source_id
        return self.events.emit(kind, mode=run.mode if run else 'production', **fields)

    def is_production(self, run_id):
        run=self.runs.get(run_id)
        return run is not None and run.mode=='production'

    # -- runs --------------------------------------------------------------

    def start_run(self, run_id: str, width: int, height: int, source_fps: float, *,
                  mode="production", config_version=None, connection_id=None) -> None:
        run = RunView(run_id, self.source_id, time.time(), width, height, source_fps,
                      mode=mode, config_version=config_version, connection_id=connection_id)
        self.runs[run_id] = run
        self.current_run = run_id
        self.source_status.update(connected=True, state="connected", error=None,
                                  last_connected_at=utc_now(run.started_wall))
        self.emit("run_started", source_id=self.source_id, run_id=run_id, track_id=None,
                         media_time=None, known_at=None, width=width, height=height,
                         source_fps=round(source_fps, 3))

    def end_run(self, run_id: str, reason: str) -> None:
        run = self.runs.get(run_id)
        if run is None or run.ended_wall is not None:
            return
        run.ended_wall, run.end_reason = time.time(), reason
        self.source_status.update(connected=False, state="disconnected", error=reason)
        self.emit("run_ended", source_id=self.source_id, run_id=run_id, track_id=None,
                         media_time=_r(run.edge), known_at=_r(run.edge), reason=reason)

    def frame_received(self, run_id: str, media_time: float, wall: float) -> None:
        run = self.runs[run_id]
        if run.first_media_time is None:
            run.first_media_time, run.first_received_wall = media_time, wall
        run.edge = media_time
        self.source_status["last_frame_at"] = utc_now(wall)

    # -- tracking ------------------------------------------------------------

    def observe(self, run_id: str, t: float, observations, edge: float) -> None:
        """Person observations of one analysed frame (``observations``: racevision Observation)."""
        for obs in observations:
            key = (run_id, obs.track_id)
            view = self.tracks.get(key)
            bbox = tuple(float(v) for v in obs.bbox)
            if view is None:
                view = TrackView(run_id, obs.track_id, t, t, edge, obs.state, bbox)
                self.tracks[key] = view
                self.emit("track_started", source_id=self.source_id, run_id=run_id, track_id=obs.track_id,
                                 media_time=_r(t), known_at=_r(edge), lifecycle=obs.state,
                                 bbox=[round(v, 1) for v in bbox])
            view.last_seen, view.lifecycle, view.bbox = t, obs.state, bbox
            point = (t, bbox)
            if self.scene is not None and view._last is not None:
                for line in self.scene.lines:
                    crossing = line_crossing(line, view._last, point)
                    if crossing is None:
                        continue
                    crossing["known_at"] = _r(edge)
                    view.scene_events.append(crossing)
                    self.emit("line_crossed", source_id=self.source_id, run_id=run_id,
                                     track_id=obs.track_id, media_time=crossing["media_time"], known_at=_r(edge),
                                     line=line.name, direction=crossing["direction"])
            view._last = point

    def track_ended(self, run_id: str, summary, edge: float) -> None:
        """The tracker gave the track up (``summary``: racevision TrackSummary)."""
        view = self.tracks.get((run_id, summary.track_id))
        if view is None or view.ended:
            return
        view.ended, view.ended_known_at, view.ended_wall = True, edge, time.time()
        view.lifecycle = summary.state
        view.role = summary.role if summary.assessment is not None else None
        bib = view.bib or {"leader": None, "status": "no_attempt"}
        self.emit("track_ended", source_id=self.source_id, run_id=run_id, track_id=summary.track_id,
                         media_time=_r(view.last_seen), known_at=_r(edge), first_seen=_r(view.first_seen),
                         lifecycle=view.lifecycle, role=view.role,
                         bib={"leader": bib["leader"], "status": bib["status"]})

    # -- BIB evidence ------------------------------------------------------

    def bib_applied(self, run_id: str, applied: Applied, edge: float) -> None:
        """One evaluated job (racevision.bib_flow.Applied), known at live edge ``edge``."""
        attempt = applied.attempt
        query_track = attempt.track_id
        changed = [query_track] + [t for t in applied.touched if t != query_track]
        query_view = self.tracks.get((run_id, query_track))
        if query_view is not None:
            query_view.attempts.append((edge, bool(attempt.evidence)))
        for reading in applied.readings:
            view = self.tracks.get((run_id, reading.track_id))
            if view is not None:
                view.readings.append(reading)
            self.emit("bib_reading", source_id=self.source_id, run_id=run_id, track_id=reading.track_id,
                             media_time=_r(reading.media_time), known_at=_r(edge), number=reading.number,
                             score=round(reading.score, 4), query_track_id=reading.query_track_id,
                             reason=reading.reason, producer=reading.producer,
                             region=None if reading.region is None else [round(v, 1) for v in reading.region])
        for track_id in changed:
            view = self.tracks.get((run_id, track_id))
            if view is not None:
                self._update_bib(view, edge)

    def _update_bib(self, view: TrackView, edge: float) -> None:
        state = self.aggregation.state(view.track_id, view.readings, view.attempts, edge)
        candidates = [{"number": c.number, "frames": c.frames, "support": round(c.support, 3),
                       "first_media_time": _r(c.first_media_time), "last_media_time": _r(c.last_media_time),
                       "partial_of": c.partial_of} for c in state.candidates]
        key = (state.leader, state.status, [(c["number"], c["frames"], c["support"]) for c in candidates])
        previous = view.bib
        view.bib = {"leader": state.leader, "status": state.status, "known_at": _r(edge),
                    "attempts": state.attempts, "readings": state.readings, "candidates": candidates,
                    "_key": key}
        if previous is not None and previous["_key"] == key:
            return
        leader = next((c for c in candidates if c["number"] == state.leader), None)
        span = None if leader is None else [leader["first_media_time"], leader["last_media_time"]]
        entry = {"known_at": _r(edge), "leader": state.leader, "status": state.status, "readings": state.readings,
                 "candidates": [[c["number"], c["frames"], c["support"]] for c in candidates]}
        view.bib_timeline.append(entry)
        # media_time of a BIB state: the leader's evidence span; the state applies to the whole track
        # presence by track identity (``projected`` in the time machine).
        self.emit("bib_candidates_changed", source_id=self.source_id, run_id=view.run_id,
                         track_id=view.track_id, media_time=None if span is None else span[1], known_at=_r(edge),
                         leader=state.leader, status=state.status, leader_evidence_span=span,
                         candidates=entry["candidates"], track_first_seen=_r(view.first_seen),
                         track_last_seen=_r(view.last_seen))
        if state.status == PLAUSIBLE and state.leader != view.plausible_leader:
            view.plausible_leader = state.leader
            self.emit("bib_plausible", source_id=self.source_id, run_id=view.run_id, track_id=view.track_id,
                             media_time=span[1], known_at=_r(edge), bib=state.leader, leader_evidence_span=span,
                             track_first_seen=_r(view.first_seen), track_last_seen=_r(view.last_seen),
                             track_active=not view.ended)

    def identity_reset(self, run_id: str, track_id: int, media_time: float, known_at: float) -> None:
        """Keep the reset auditable; never display old BIB state on a new evidence phase."""
        view = self.tracks.get((run_id, track_id))
        if view is None:
            return
        self.emit("track_identity_reset", source_id=self.source_id, run_id=run_id,
                         track_id=track_id, media_time=media_time, known_at=known_at,
                         previous_bib=view.bib, reason="capture continuity gap/jump")
        view.readings.clear()
        view.attempts.clear()
        view.bib = None
        view.bib_timeline.clear()
        view.plausible_leader = None

    # -- retention -----------------------------------------------------------

    def prune(self, wall: float | None = None) -> list[tuple[tuple[str, int], dict]]:
        """Forget tracks that ended more than ``recent_s`` ago (wall clock).

        Returns ``(key, final detail)`` of each forgotten track, so the caller
        can record its final state. By then no further evidence can arrive:
        waiting work older than the scheduler's ``stale_after`` is skipped.
        """
        wall = time.time() if wall is None else wall
        gone = [key for key, view in self.tracks.items()
                if view.ended and view.ended_wall is not None and wall - view.ended_wall > self.recent_s]
        details = [(key, self.track_detail(key[1], key[0])) for key in gone]
        for key in gone:
            del self.tracks[key]
        live_runs = {key[0] for key in self.tracks} | ({self.current_run} if self.current_run else set())
        for run_id in [r for r in self.runs if r not in live_runs]:
            del self.runs[run_id]
        return details

    # -- queries -------------------------------------------------------------

    def track_list(self, which: str = "all", run_id: str | None = None) -> list[dict]:
        rows = []
        for view in self.tracks.values():
            if run_id is not None and view.run_id != run_id:
                continue
            if which == "active" and view.ended or which == "ended" and not view.ended:
                continue
            rows.append(view.summary())
        return sorted(rows, key=lambda r: (r["run_id"] != self.current_run, r["first_seen"]))

    def track_detail(self, track_id: int, run_id: str | None = None) -> dict | None:
        view = self.tracks.get((run_id or self.current_run, track_id))
        if view is None:
            return None
        row = view.summary()
        bib = dict(view.bib) if view.bib else None
        if bib is not None:
            bib.pop("_key", None)
        row.update(bib=bib, bib_timeline=view.bib_timeline, scene_events=view.scene_events,
                   readings=[r.to_dict() for r in sorted(view.readings, key=lambda r: r.media_time)],
                   attempt_history=[[_r(k), had] for k, had in view.attempts])
        return row

    def lookup(self, media_time: float, known_at: float | None = None, run_id: str | None = None) -> dict:
        """Time machine: tracks present at ``media_time`` and what was known about them at ``known_at``."""
        run_id = run_id or self.current_run
        run = self.runs.get(run_id)
        if known_at is None:
            known_at = run.edge if run is not None and run.edge is not None else media_time
        views = [v for (r, _), v in self.tracks.items() if r == run_id]
        rows = lookup(media_time, known_at, [v.presence() for v in views], self.aggregation,
                      {v.track_id: v.readings for v in views}, {v.track_id: v.attempts for v in views})
        for row in rows:
            row["first_seen"], row["last_seen"] = _r(row["first_seen"]), _r(row["last_seen"])
            if row["leader_evidence_span"] is not None:
                row["leader_evidence_span"] = [_r(t) for t in row["leader_evidence_span"]]
        return {"run_id": run_id, "media_time": media_time, "known_at": _r(known_at), "tracks": rows}
