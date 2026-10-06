"""Attribution: which person does a piece of BIB evidence belong to -- if any.

docs/BIB_EVIDENCE.md. Works in full-frame coordinates against every person
observed in the same frame, not only the track the query was cut for, and
filters text that stays at a fixed screen position (overlays, signs) using
only evidence known earlier (causal). A missing assignment is a technical
outcome, not a statement about the person.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .bib_evidence import BibAttempt, Box, Producer

NAME = "torso_attribution"
VERSION = "2"

QUERY_PERSON = "query_person"      # belongs to the track the query was cut for
OTHER_PERSON = "other_person"      # belongs to another person visible in the same frame
STATIC_TEXT = "static_text"        # fixed screen position across several tracks
NO_PERSON = "no_person"            # on no person's torso
AMBIGUOUS = "ambiguous"            # on several torsos, no clear front person
REASONS = (QUERY_PERSON, OTHER_PERSON, STATIC_TEXT, NO_PERSON, AMBIGUOUS)


@dataclass(frozen=True)
class PersonBox:
    """A person observed in the frame of an attempt (full-frame pixels)."""

    track_id: int
    bbox: Box


@dataclass(frozen=True)
class BibAssignment:
    """Attribution of one evidence item of one attempt.

    The evidence is referenced by the attempt's query track, media time and
    the evidence index. ``track_id`` is ``None`` unless ``reason`` is
    ``query_person`` or ``other_person``. ``candidates`` lists every track
    whose torso region contains the evidence.
    """

    query_track_id: int | None
    media_time: float
    evidence_index: int
    track_id: int | None
    reason: str
    candidates: tuple[int, ...]
    producer: Producer

    def __post_init__(self):
        if self.reason not in REASONS:
            raise ValueError(f"unknown attribution reason: {self.reason}")

    def to_dict(self) -> dict:
        return {"query_track_id": self.query_track_id, "media_time": round(self.media_time, 3),
                "evidence_index": self.evidence_index, "track_id": self.track_id, "reason": self.reason,
                "candidates": list(self.candidates), "producer": self.producer.name}


def _iou(a: Box, b: Box) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


@dataclass
class TorsoAttributor:
    """Evidence belongs to the front-most person whose body region contains its centre.

    Body region: ``torso_x``/``torso_y`` as fractions of the person box --
    below the head, down to the lower box edge, because start numbers sit on
    shorts too and close-up boxes are cut at the frame edge (v2; v1 stopped at
    70 %). Front-most: largest lower box edge (closest to a camera looking
    down the course); if the next person's lower edge is within
    ``front_margin`` of the front person's height, the evidence is ambiguous.
    Static text: at least ``static_tracks`` other query tracks produced
    evidence with the same text at the same screen position (IoU >=
    ``static_iou``) earlier. The same text matters (v2): with a fixed camera
    every runner passes the same spot, so position alone would discard real
    start numbers. Evidence without readings falls back to position.
    """

    torso_x: tuple[float, float] = (0.05, 0.95)
    torso_y: tuple[float, float] = (0.15, 1.0)
    front_margin: float = 0.05
    static_iou: float = 0.5
    static_tracks: int = 3
    history_s: float | None = None
    _seen: dict[str | None, list[tuple[Box, int | None, float]]] = field(default_factory=dict, repr=False)

    def prune(self, now: float) -> None:
        """Expire evidence by knowledge time; retain recent ended tracks for static-text detection."""
        if self.history_s is None:
            return
        for text in list(self._seen):
            rows = [row for row in self._seen[text] if now - row[2] <= self.history_s]
            if rows:
                self._seen[text] = rows
            else:
                del self._seen[text]

    @property
    def producer(self) -> Producer:
        return Producer(NAME, VERSION, settings={
            "torso_x": self.torso_x, "torso_y": self.torso_y, "front_margin": self.front_margin,
            "static_iou": self.static_iou, "static_tracks": self.static_tracks})

    def _in_torso(self, point: tuple[float, float], person: Box) -> bool:
        width, height = person[2] - person[0], person[3] - person[1]
        rx, ry = (point[0] - person[0]) / width, (point[1] - person[1]) / height
        return self.torso_x[0] <= rx <= self.torso_x[1] and self.torso_y[0] <= ry <= self.torso_y[1]

    def _static(self, region: Box, query_track: int | None, text: str | None) -> bool:
        others = {track for box, track, _ in self._seen.get(text, ())
                  if track != query_track and _iou(region, box) >= self.static_iou}
        return len(others) >= self.static_tracks

    def assign(self, attempt: BibAttempt, persons: list[PersonBox]) -> list[BibAssignment]:
        """Attribute every evidence item; call in knowledge-time order (static text is causal)."""
        producer = self.producer
        media_time = attempt.frame.timestamp if attempt.frame is not None else float("nan")
        known_at = attempt.known_at if attempt.known_at is not None else media_time
        self.prune(known_at)
        out = []
        for index, evidence in enumerate(attempt.evidence):
            def result(track, reason, candidates=()):
                return BibAssignment(attempt.track_id, media_time, index, track, reason, tuple(candidates), producer)

            if evidence.region is None:
                # No geometry: only the query person is a plausible owner.
                out.append(result(attempt.track_id, QUERY_PERSON))
                continue
            region = evidence.region
            text = evidence.hypotheses[0].text.strip().lower() if evidence.hypotheses else None
            static = self._static(region, attempt.track_id, text)
            self._seen.setdefault(text, []).append((region, attempt.track_id, known_at))
            if static:
                out.append(result(None, STATIC_TEXT))
                continue
            centre = ((region[0] + region[2]) / 2, (region[1] + region[3]) / 2)
            holders = sorted((p for p in persons if self._in_torso(centre, p.bbox)), key=lambda p: -p.bbox[3])
            ids = [p.track_id for p in holders]
            if not holders:
                out.append(result(None, NO_PERSON))
            elif len(holders) > 1 and holders[0].bbox[3] - holders[1].bbox[3] < \
                    self.front_margin * (holders[0].bbox[3] - holders[0].bbox[1]):
                out.append(result(None, AMBIGUOUS, ids))
            else:
                owner = holders[0].track_id
                out.append(result(owner, QUERY_PERSON if owner == attempt.track_id else OTHER_PERSON, ids))
        return out
