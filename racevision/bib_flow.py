"""Secured moments -> scheduled evaluation -> attribution -> track evidence, causally.

docs/BIB_EVIDENCE.md ("Momente sichern, Inferenz einteilen"). This is the
domain logic of the scheduler path, shared by the offline replay
(``review/sched_run.py``) and the live service (``racevision/live.py``); they
differ only in where frames come from, how time advances and who runs the
extractor.

* ``capture`` secures moments from the persons of one frame: ``base``
  moments become jobs at once, ``reserve`` moments go to the bounded store --
  or straight into a follow-up job while a track's follow-up window is open.
* ``query`` builds the extractor input of a job; the extractor call itself is
  the caller's (live: a worker thread, offline: a replay).
* ``apply`` takes the attempt of a job: outcome, attribution, readings, and
  the two reactions of the track state -- a numeric reading pulls reserve
  moments around it into follow-up jobs; ``plausible`` cancels only waiting
  follow-up work (``cancel_kinds``). Base work continues, so later independent
  base evidence can still overturn an early repeated misreading (PR #15).

Not thread-safe: the caller serialises ``capture``, ``apply`` and the
scheduler calls.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field, replace

import numpy as np

from .bib import BibConfig, crop_box
from .bib_attribution import PersonBox, TorsoAttributor
from .bib_evidence import BibAttempt, BibQuery
from .bib_track import PLAUSIBLE, Aggregation, NumberReading, number_of
from .context import FrameContext
from .moments import CapturePolicy, MomentStore, TrackMoment, decode_pixels, encode_pixels
from .scheduler import Job, Scheduler

Box = tuple[float, float, float, float]
Person = tuple[int, Box, FrameContext]      # track id, person box (full-frame pixels), frame


@dataclass
class Applied:
    """What one evaluated job changed."""

    attempt: BibAttempt
    readings: list[NumberReading] = field(default_factory=list)
    touched: list[int] = field(default_factory=list)        # tracks that received readings
    became_plausible: list[int] = field(default_factory=list)
    follow_up_jobs: int = 0
    cancelled: int = 0


def cut_off(bbox: Box, width: int, height: int, margin: float = 2.0) -> bool:
    """The person box touches the frame border: part of the person, possibly the BIB, is outside."""
    x1, y1, x2, y2 = bbox
    return bool(x1 <= margin or y1 <= margin or x2 >= width - margin or y2 >= height - margin)


class BibFlow:
    def __init__(self, policy: CapturePolicy, store: MomentStore, scheduler: Scheduler,
                 attributor: TorsoAttributor | None = None, aggregation: Aggregation | None = None,
                 window: float = 1.0, cancel_kinds: tuple[str, ...] = ("follow_up",),
                 crop_config: BibConfig | None = None, regions=None) -> None:
        self.regions = regions
        self.region_decisions = {}
        self.avoided_base = 0
        self.identity_resets = []
        self.policy = policy
        self.store = store
        self.scheduler = scheduler
        self.attributor = attributor or TorsoAttributor()
        self.aggregation = aggregation or Aggregation()
        self.window = window
        # What "plausible" cancels: only the extra follow-up work (default), or all waiting work
        # of the track -- the latter froze early misreadings in PR #15 and is kept for comparison.
        self.cancel_kinds = cancel_kinds
        self.crop_config = crop_config or BibConfig()
        # Follow-up window per track: reserve moments secured until this media time become
        # follow-up jobs at once (causal counterpart of "the frames around a reading").
        self.follow_until: dict[int, float] = {}
        self.readings: dict[int, list[NumberReading]] = defaultdict(list)
        self.asked: dict[int, list[tuple[float, bool]]] = defaultdict(list)
        self.plausible: set[int] = set()
        self.base_moments = 0
        self.reserve_moments = 0

    # -- capture -----------------------------------------------------------

    def capture(self, t: float, persons: list[Person], image: np.ndarray | None = None,
                captured_at: float | None = None) -> list[TrackMoment]:
        """Secure the moments of the frame at media time ``t``.

        ``captured_at`` is the live edge when the moment is secured (default
        ``t``: the offline replay secures instantly; live, analysis lags the
        edge). ``image`` is the full frame (RGB); when given, each moment
        keeps its crop (JPEG) so it can be evaluated later without the frame.
        Offline replays pass no image.
        """
        captured_at = t if captured_at is None else captured_at
        boxes = tuple((track_id, box) for track_id, box, _ in persons)
        self.identity_resets = []
        if self.regions is not None:
            self.region_decisions = self.regions.evaluate(t, persons)
            for track_id in self.regions.resets:
                self.scheduler.cancel_track(track_id, "identity_discontinuity", ("base", "follow_up"))
                self.store.discard(track_id)
                self.forget(track_id, t)
                self.identity_resets.append(track_id)
        secured = []
        for track_id, bbox, frame in persons:
            purpose = self.policy.purpose(track_id, t, tuple(bbox))
            if purpose is None:
                continue
            if self.regions is not None and self.region_decisions[track_id]["relevance"] == "irrelevant":
                self.avoided_base += int(purpose == "base")
                continue
            box = crop_box(bbox, frame.width, frame.height, self.crop_config)
            if box is None:
                continue
            pixels = None
            if image is not None:
                x1, y1, x2, y2 = box
                pixels = encode_pixels(image[y1:y2, x1:x2])
            moment = TrackMoment(
                moment_id=f"{track_id}@{t:.3f}", frame=frame, track_id=track_id,
                person_bbox=tuple(bbox), crop_bbox=tuple(box), persons=boxes, captured_at=captured_at,
                purpose=purpose, quality={"height_px": round(bbox[3] - bbox[1], 1),
                                          "cut_off": cut_off(bbox, frame.width, frame.height)}, pixels=pixels)
            if self.regions is not None:
                moment.quality["capture_allowed"] = [k for k,v in self.region_decisions.items() if v["relevance"] != "irrelevant"]
                moment.quality["identity_epochs"] = dict(self.regions.epochs)
            secured.append(moment)
            if purpose == "base":
                self.base_moments += 1
                self.scheduler.submit(Job(moment, "base", created_at=captured_at))
                if track_id in self.plausible and "base" in self.cancel_kinds:
                    # Enough evidence already: the moment is secured, but its job is cancelled at once.
                    self.scheduler.cancel_track(track_id, "plausible", self.cancel_kinds)
            else:
                self.reserve_moments += 1
                if track_id not in self.plausible and self.follow_until.get(track_id, -1.0) >= t:
                    self.scheduler.submit(Job(moment, "follow_up", created_at=captured_at))
                else:
                    self.store.add(moment)
        return secured

    # -- evaluation --------------------------------------------------------

    @staticmethod
    def query(job: Job) -> BibQuery:
        moment = job.moment
        x1, y1, x2, y2 = moment.crop_bbox
        pixels = decode_pixels(moment.pixels) if moment.pixels is not None else \
            np.zeros((y2 - y1, x2 - x1, 3), np.uint8)       # a replay ignores pixels
        return BibQuery(moment.frame, moment.track_id, moment.person_bbox, moment.crop_bbox, pixels)

    def apply(self, job: Job, attempt: BibAttempt, finish: float) -> Applied:
        """Record the attempt of ``job``, known at live-edge media time ``finish``."""
        moment = job.moment
        if self.regions is not None and moment.quality.get("identity_epochs", {}).get(moment.track_id, 0) != self.regions.epochs.get(moment.track_id, 0):
            self.scheduler.skip(job, "identity_discontinuity")
            return Applied(replace(attempt, evidence=(), known_at=finish))
        attempt = replace(attempt, known_at=finish)
        self.scheduler.complete(job, finish, bool(attempt.evidence))
        result = Applied(attempt)
        self.asked[moment.track_id].append((finish, bool(attempt.evidence)))
        persons = [PersonBox(t, box) for t, box in moment.persons]
        touched: dict[int, list[float]] = defaultdict(list)
        for assignment, evidence in zip(self.attributor.assign(attempt, persons), attempt.evidence):
            if assignment.track_id is None:
                continue
            if self.regions is not None:
                if assignment.track_id not in moment.quality.get("capture_allowed", []):
                    continue
                if moment.quality.get("identity_epochs", {}).get(assignment.track_id, 0) != self.regions.epochs.get(assignment.track_id, 0):
                    continue
            for h in evidence.hypotheses:
                number = number_of(h.text)
                if number is None or h.score < self.aggregation.min_score:
                    continue
                reading = NumberReading(
                    assignment.track_id, number, h.score, moment.media_time, finish, moment.track_id,
                    assignment.evidence_index, assignment.reason, attempt.producer.name, evidence.region)
                self.readings[assignment.track_id].append(reading)
                result.readings.append(reading)
                touched[assignment.track_id].append(moment.media_time)
        result.touched = list(touched)
        for track_id, times in touched.items():
            if track_id in self.plausible:
                continue
            state = self.aggregation.state(track_id, self.readings[track_id], self.asked[track_id], finish)
            if state.status == PLAUSIBLE:
                self.plausible.add(track_id)
                result.became_plausible.append(track_id)
                result.cancelled += self.scheduler.cancel_track(track_id, "plausible", self.cancel_kinds)
                continue
            for media_time in times:
                for m in self.store.take_around(track_id, media_time, self.window):
                    self.scheduler.submit(Job(m, "follow_up", created_at=finish))
                    result.follow_up_jobs += 1
                self.follow_until[track_id] = max(self.follow_until.get(track_id, -1.0), media_time + self.window)
        return result

    def skip(self, job: Job, reason: str) -> None:
        """A started job that could not be evaluated (e.g. extractor error, not in a replay)."""
        self.scheduler.skip(job, reason)

    def forget(self, track_id: int, now: float | None = None) -> None:
        """Drop all per-track working state of a track that ended long ago (live: bounded memory).

        The caller keeps what it wants to publish. A job still waiting for
        the track may be evaluated later; its readings then start afresh.
        """
        for table in (self.follow_until, self.readings, self.asked):
            table.pop(track_id, None)
        self.plausible.discard(track_id)
        self.policy.forget(track_id)
        if now is not None:
            self.attributor.prune(now)
