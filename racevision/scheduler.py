"""Scheduling the evaluation of secured moments (docs/BIB_EVIDENCE.md).

Two priority classes: ``base`` jobs always before ``follow_up`` jobs, so
regular planning and new tracks never starve behind follow-up work; within a
class the oldest media time first. Every job ends in exactly one outcome:

* ``executed`` -- evaluated, the extractor returned evidence,
* ``no_hit`` -- evaluated, the extractor returned nothing (a technical outcome),
* ``skipped`` -- not evaluated: older than ``stale_after`` s when its turn came, or the
  caller could not evaluate it (reason given, e.g. no stored result in a replay),
* ``cancelled`` -- not evaluated: its track had enough evidence meanwhile,
* ``dropped`` -- not evaluated: more than ``max_pending`` jobs were waiting, or (with
  ``per_track``) a more promising base moment of the same track replaced it (``superseded``).

Two orders within a class: ``media_time`` (oldest first; the offline default) and
``promise`` (the live service): the most promising moment first, by ``promise``
-- an observable proxy for a readable BIB: the person's size in the frame, lower
when the person is cut off at the frame border. With
``per_track`` at most that many base jobs of one track wait; a more promising
moment replaces the least promising one. Under sustained overload this keeps
the queue short and spends the extractor on the late, large views of a track
instead of on old, small ones (docs/OVERLOAD_V1.md).

No threads, no queue service: the caller owns the clock and the worker loop.
"""

from __future__ import annotations

import heapq
from collections import Counter
from dataclasses import dataclass, field

from .moments import TrackMoment

KINDS = ("base", "follow_up")
OUTCOMES = ("executed", "no_hit", "skipped", "cancelled", "dropped")
ORDERS = ("media_time", "promise")


CUT_OFF_WEIGHT = 0.75


def promise(moment: TrackMoment) -> float:
    """How promising a moment is for reading a BIB: the person's height in pixels, lower when the person
    is cut off at the frame border. Measured on one camera and one video (docs/OVERLOAD_V1.md): numbers
    came almost only from persons of 400 px and more, cut-off persons gave them less often at the same height."""
    height = float(moment.quality.get("height_px", 0.0))
    return height * CUT_OFF_WEIGHT if moment.quality.get("cut_off") else height


@dataclass
class Job:
    moment: TrackMoment
    kind: str
    created_at: float                    # live-edge media time when the job was created
    outcome: str | None = None
    reason: str | None = None
    started_at: float | None = None
    processed_at: float | None = None
    _seq: int = field(default=0, repr=False)

    def to_dict(self) -> dict:
        r = lambda v: None if v is None else round(v, 3)
        return {"moment_id": self.moment.moment_id, "track_id": self.moment.track_id, "kind": self.kind,
                "media_time": r(self.moment.media_time), "captured_at": r(self.moment.captured_at),
                "created_at": r(self.created_at), "started_at": r(self.started_at),
                "processed_at": r(self.processed_at), "outcome": self.outcome, "reason": self.reason}


class Scheduler:
    def __init__(self, max_pending: int = 2000, stale_after: float | None = 300.0,
                 per_track: int | None = None, order: str = "media_time") -> None:
        if order not in ORDERS:
            raise ValueError(f"unknown order {order!r}")
        self.max_pending = max_pending
        self.stale_after = stale_after
        self.per_track = per_track
        self.order = order
        self._heap: list[tuple[int, float, float, int, Job]] = []
        self._seq = 0
        self.finished: list[Job] = []
        self.outcomes: Counter = Counter()

    # -- queue -------------------------------------------------------------

    def _live(self) -> list[Job]:
        return [entry[-1] for entry in self._heap if entry[-1].outcome is None]

    def pending(self) -> dict[str, int]:
        """Waiting jobs per kind."""
        live = self._live()
        return {kind: sum(1 for j in live if j.kind == kind) for kind in KINDS}

    def _rank(self, job: Job) -> float:
        return job.moment.media_time if self.order == "media_time" else -promise(job.moment)

    def submit(self, job: Job) -> None:
        self._seq += 1
        job._seq = self._seq
        if self.per_track and job.kind == "base":
            waiting = [j for j in self._live() if j.kind == "base" and j.moment.track_id == job.moment.track_id]
            if len(waiting) >= self.per_track:
                # Keep the most promising views of the track; ties go to the newer one.
                least = min((*waiting, job), key=lambda j: (promise(j.moment), j.moment.media_time))
                self._finish(least, "dropped", "superseded")
                if least is job:
                    return
        heapq.heappush(self._heap, (KINDS.index(job.kind), self._rank(job), job.moment.media_time, self._seq, job))
        live = self._live()
        if len(live) > self.max_pending:
            # Drop the least valuable waiting job: a follow-up before a base job, the oldest first.
            victim = min(live, key=lambda j: (-KINDS.index(j.kind), j.moment.media_time))
            self._finish(victim, "dropped", "max_pending")

    def cancel_track(self, track_id: int, reason: str, kinds: tuple[str, ...] = KINDS) -> int:
        count = 0
        for job in self._live():
            if job.moment.track_id == track_id and job.kind in kinds:
                self._finish(job, "cancelled", reason)
                count += 1
        return count

    def next(self, now: float) -> Job | None:
        """The next job to evaluate; stale jobs on the way are skipped."""
        if self.order == "promise" and self.stale_after is not None:
            # Not oldest-first: a stale job may never come up on its own, so it leaves the queue here.
            for job in self._live():
                if now - job.moment.media_time > self.stale_after:
                    self._finish(job, "skipped", "stale")
        while self._heap:
            job = heapq.heappop(self._heap)[-1]
            if job.outcome is not None:
                continue
            if self.stale_after is not None and now - job.moment.media_time > self.stale_after:
                self._finish(job, "skipped", "stale")
                continue
            job.started_at = now
            return job
        return None

    def skip(self, job: Job, reason: str) -> None:
        """A started job the caller could not evaluate."""
        self._finish(job, "skipped", reason)

    def complete(self, job: Job, processed_at: float, had_evidence: bool) -> None:
        job.processed_at = processed_at
        self._finish(job, "executed" if had_evidence else "no_hit", None)

    def _finish(self, job: Job, outcome: str, reason: str | None) -> None:
        job.outcome, job.reason = outcome, reason
        self.outcomes[outcome] += 1
        self.finished.append(job)

    # -- telemetry ---------------------------------------------------------

    def snapshot(self, now: float, delays: tuple[float, ...] = ()) -> dict:
        """Pending work and how far behind it is, in media seconds."""
        live = self._live()
        oldest = {kind: min((j.moment.media_time for j in live if j.kind == kind), default=None) for kind in KINDS}
        backlog = {kind: None if oldest[kind] is None else round(now - oldest[kind], 3) for kind in KINDS}
        base_backlog = backlog["base"] or 0.0
        return {"now": round(now, 3),
                "pending": self.pending(),
                "pending_tracks": len({j.moment.track_id for j in live}),
                "backlog_s": backlog,
                # Reserve for a consumer delayed by D: D minus how far the oldest base job is behind.
                "deadline_margin_s": {str(int(d)): round(d - base_backlog, 3) for d in delays},
                "outcomes": dict(self.outcomes)}
