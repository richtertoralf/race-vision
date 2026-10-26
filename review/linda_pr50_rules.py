# Archived PR50 rules (29c3c97); only relative Producer import adapted.
# Used exclusively by offline review comparisons; production v3 remains separate.
"""Track evidence: number hypotheses of a track from attributed readings, as known at a time.

docs/BIB_EVIDENCE.md. ``Aggregation.state`` is a pure function of the readings and
attempts known up to a knowledge time; nothing is overwritten, so every
earlier state can be recomputed. Race Vision ranks hypotheses and reports
their support; it does not declare a number confirmed -- ``plausible`` is a
named, documented rule a consumer may use or ignore.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from racevision.bib_evidence import Producer

NAME = "track_evidence"
VERSION = "3"
NUMBER = re.compile(r"^\d{1,5}$")

NO_ATTEMPT = "no_attempt"          # nothing was ever asked for this track
NO_READING = "no_reading"          # attempts, but no number attributed to the track
UNRESOLVED = "unresolved"          # numbers, but the plausibility rule does not hold
PLAUSIBLE = "plausible"            # the leading number satisfies the rule


@dataclass(frozen=True)
class NumberReading:
    """A number read in evidence attributed to a track."""

    track_id: int
    number: str
    score: float
    media_time: float
    known_at: float
    query_track_id: int | None
    evidence_index: int
    reason: str
    producer: str
    region: tuple[float, float, float, float] | None = None

    def to_dict(self) -> dict:
        row = asdict(self)
        row["score"] = round(self.score, 4)
        row["media_time"] = round(self.media_time, 3)
        row["known_at"] = round(self.known_at, 3)
        row["region"] = None if self.region is None else [round(v, 1) for v in self.region]
        return row


def number_of(text: str) -> str | None:
    """The reading as a start number candidate: digits only, 1-5 characters."""
    text = text.strip()
    return text if NUMBER.match(text) else None


@dataclass
class NumberCandidate:
    number: str
    frames: int                      # distinct media times with this reading, or with a partial reading of it
    score_sum: float
    best_score: float
    best_media_time: float
    first_media_time: float
    last_media_time: float
    first_known_at: float
    partial_of: list[str] = field(default_factory=list)   # longer candidates containing it
    support: float = 0.0             # score_sum plus unique partial support

    def to_dict(self) -> dict:
        row = asdict(self)
        for key in ("score_sum", "best_score", "support"):
            row[key] = round(row[key], 4)
        for key in ("best_media_time", "first_media_time", "last_media_time", "first_known_at"):
            row[key] = round(row[key], 3)
        return row


@dataclass
class TrackBibState:
    track_id: int
    as_of: float                     # knowledge time of this state
    attempts: int
    attempts_with_evidence: int
    readings: int
    candidates: list[NumberCandidate]
    leader: str | None
    status: str
    first_reading: dict | None       # media time and knowledge time of the first attributed reading

    def to_dict(self) -> dict:
        return {"track_id": self.track_id, "as_of": round(self.as_of, 3), "attempts": self.attempts,
                "attempts_with_evidence": self.attempts_with_evidence, "readings": self.readings,
                "candidates": [c.to_dict() for c in self.candidates], "leader": self.leader,
                "status": self.status, "first_reading": self.first_reading}


@dataclass(frozen=True)
class Aggregation:
    """Rule v3: readings below ``min_score`` are ignored; scores are summed per
    number; a shorter number counts as a partial reading of a longer one only
    if the longer one was read in at least as many frames (v1 let a single
    reading with an extra digit swallow a well-supported number); a partial
    reading of exactly one longer candidate supports it with its score and --
    since v3 -- with its frames, because it is another view of the same start
    number (e.g. 513 read once, '13' once: two frames); the leader needs
    ``min_frames`` distinct frames and ``margin`` times the support of the
    best competitor."""

    min_score: float = 0.5
    min_frames: int = 2
    margin: float = 2.0
    # Readings closer than this count as one frame for ``min_frames`` (0 = every distinct frame).
    # Dense sampling repeats the same misread in consecutive frames; they are not independent views.
    min_separation: float = 0.0

    @property
    def producer(self) -> Producer:
        return Producer(NAME, VERSION, settings={"min_score": self.min_score, "min_frames": self.min_frames,
                                                 "margin": self.margin, "min_separation": self.min_separation})

    def _separated(self, times: set[float]) -> int:
        """Number of frames at least ``min_separation`` apart (greedy in time)."""
        count, last = 0, None
        for t in sorted(times):
            if last is None or t - last >= self.min_separation - 1e-9:
                count, last = count + 1, t
        return count

    def _score_sum(self, rows: list[NumberReading]) -> float:
        return sum(r.score for r in rows)

    def _support_candidates(self, candidates: list[NumberCandidate],
                            by_number: dict[str, list[NumberReading]]) -> list[NumberCandidate]:
        """Apply v3 partial support and return eligible leaders in ranked order."""
        for candidate in candidates:
            candidate.partial_of = sorted(c.number for c in candidates
                                          if len(c.number) > len(candidate.number) and candidate.number in c.number
                                          and c.frames >= candidate.frames)
        own_times = {number: {r.media_time for r in rows} for number, rows in by_number.items()}
        for candidate in candidates:
            partials = [c for c in candidates if c.partial_of == [candidate.number]]
            candidate.support = candidate.score_sum + sum(c.score_sum for c in partials)
            candidate.frames = self._separated(own_times[candidate.number].union(*(own_times[c.number] for c in partials)))
        candidates.sort(key=lambda c: (-c.support, c.number))
        return [c for c in candidates if not c.partial_of] or candidates

    def _plausible(self, leader: NumberCandidate, full: list[NumberCandidate]) -> bool:
        return leader.frames >= self.min_frames and \
            leader.support >= self.margin * max((c.support for c in full[1:]), default=0.0)

    def state(self, track_id: int, readings: list[NumberReading], attempts: list[tuple[float, bool]],
              as_of: float) -> TrackBibState:
        """``attempts``: (known_at, had_evidence) of every attempt for this track."""
        known = [r for r in readings if r.known_at <= as_of and r.score >= self.min_score]
        asked = [a for a in attempts if a[0] <= as_of]
        by_number: dict[str, list[NumberReading]] = {}
        for reading in known:
            by_number.setdefault(reading.number, []).append(reading)
        candidates = []
        for number, rows in by_number.items():
            best = max(rows, key=lambda r: r.score)
            candidates.append(NumberCandidate(
                number=number, frames=self._separated({r.media_time for r in rows}), score_sum=self._score_sum(rows),
                best_score=best.score, best_media_time=best.media_time,
                first_media_time=min(r.media_time for r in rows), last_media_time=max(r.media_time for r in rows),
                first_known_at=min(r.known_at for r in rows)))
        full = self._support_candidates(candidates, by_number)
        leader = full[0] if full else None
        if leader is not None and len(full) > 1 and full[1].support == leader.support:
            leader = None
        if not asked:
            status = NO_ATTEMPT
        elif not candidates:
            status = NO_READING
        elif leader is not None and self._plausible(leader, full):
            status = PLAUSIBLE
        else:
            status = UNRESOLVED
        first = min(known, key=lambda r: (r.known_at, r.media_time)) if known else None
        return TrackBibState(
            track_id=track_id, as_of=as_of, attempts=len(asked),
            attempts_with_evidence=sum(1 for _, had in asked if had), readings=len(known),
            candidates=candidates, leader=None if leader is None else leader.number, status=status,
            first_reading=None if first is None else {"number": first.number, "media_time": round(first.media_time, 3),
                                                      "known_at": round(first.known_at, 3)})

    def timeline(self, track_id: int, readings: list[NumberReading],
                 attempts: list[tuple[float, bool]]) -> list[dict]:
        """A snapshot at every change of leader, status or candidates, in knowledge-time order.

        The state as known at any time k is the last snapshot with
        ``known_at <= k`` -- a consumer needs no aggregation code for that.
        Attempt counts are not repeated here; they follow from the attempt
        history.
        """
        changes, previous = [], None
        for moment in sorted({r.known_at for r in readings} | {a[0] for a in attempts}):
            state = self.state(track_id, readings, attempts, moment)
            candidates = [[c.number, c.frames, round(c.support, 3)] for c in state.candidates]
            key = (state.leader, state.status, str(candidates))
            if key != previous:
                changes.append({"known_at": round(moment, 3), "leader": state.leader, "status": state.status,
                                "readings": state.readings, "candidates": candidates})
                previous = key
        return changes


@dataclass(frozen=True)
class ExactAggregation(Aggregation):
    """Offline candidate v4: exact frames only, substring conflicts remain rivals.

    This is not the live default. A substring rival needs at least two extra
    exact frames to be overcome; score alone must not choose a length at a
    two-versus-one boundary. This is a conservative development hypothesis,
    not proof that the source is a bib or that the owner is correct.
    """

    @property
    def producer(self) -> Producer:
        return Producer(NAME, "4-experimental", settings={
            "min_score": self.min_score, "min_frames": self.min_frames,
            "margin": self.margin, "min_separation": self.min_separation,
            "support": "max_exact_score_per_media_frame", "substring_frame_advantage": 2})

    def _score_sum(self, rows: list[NumberReading]) -> float:
        scores = {}
        for row in rows:
            scores[row.media_time] = max(scores.get(row.media_time, 0.0), row.score)
        return sum(scores.values())

    def _support_candidates(self, candidates: list[NumberCandidate],
                            by_number: dict[str, list[NumberReading]]) -> list[NumberCandidate]:
        for candidate in candidates:
            # Descriptive relationship only: never borrow a frame or score.
            candidate.partial_of = sorted(c.number for c in candidates
                                          if len(c.number) > len(candidate.number) and candidate.number in c.number)
            candidate.support = candidate.score_sum
        candidates.sort(key=lambda c: (-c.support, c.number))
        return candidates

    def _plausible(self, leader: NumberCandidate, full: list[NumberCandidate]) -> bool:
        if not super()._plausible(leader, full):
            return False
        return all(leader.frames >= other.frames + 2 for other in full[1:]
                   if leader.number in other.number or other.number in leader.number)


@dataclass(frozen=True)
class Presence:
    """Where a track was: its observed span in media time (from tracking, not from BIBs)."""

    track_id: int
    first_seen: float
    last_seen: float


def lookup(media_time: float, known_at: float, presences: list[Presence], aggregation: Aggregation,
           readings: dict[int, list[NumberReading]], attempts: dict[int, list[tuple[float, bool]]]) -> list[dict]:
    """Time-machine query: tracks present at ``media_time`` and what was known about them at ``known_at``.

    ``projected`` is true when ``media_time`` lies outside the media times of
    the leader's own readings: the number is then carried over by track
    identity alone -- valid only as far as the track is one person.
    """
    out = []
    for presence in presences:
        if not presence.first_seen <= media_time <= presence.last_seen:
            continue
        state = aggregation.state(presence.track_id, readings.get(presence.track_id, []),
                                  attempts.get(presence.track_id, []), known_at)
        leader = next((c for c in state.candidates if c.number == state.leader), None)
        out.append({
            "track_id": presence.track_id, "first_seen": presence.first_seen, "last_seen": presence.last_seen,
            "leader": state.leader, "status": state.status,
            "leader_evidence_span": None if leader is None else [leader.first_media_time, leader.last_media_time],
            "projected": leader is not None and not leader.first_media_time <= media_time <= leader.last_media_time,
        })
    return out
