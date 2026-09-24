"""Shared result types for BIB evidence, independent of the model that made them.

docs/BIB_EVIDENCE.md is the primary description. In short:

* ``BibQuery`` asks one extractor to look at one image region of one track.
* ``BibAttempt`` is the answer: which extractor looked (``Producer``), the
  ``BibEvidence`` it returned and when that answer became known
  (``known_at``). Geometry is always in pixels of the full frame.
* An extractor may only find regions (``hypotheses`` empty), only read text,
  or both; the types are the same, so callers need no special cases.
* An attempt without evidence is a technical outcome of that extractor on
  that query. It is not a statement that the person has no BIB, nor that the
  person is not an athlete.

Nothing here decides which track a BIB belongs to or which number a track
has; those are later stages working on these records.
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Protocol, Sequence

import numpy as np

from .context import FrameContext

Box = tuple[float, float, float, float]  # x1, y1, x2, y2 in pixels of the full frame

CLAIMS = ("bib", "text")


@dataclass(frozen=True)
class Producer:
    """Which implementation produced a result, precise enough to reproduce it.

    ``version`` belongs to the adapter and changes whenever its behaviour
    changes; ``weights_sha256`` identifies the model file; ``settings`` holds
    everything else that influences the output (thresholds, input size).
    """

    name: str
    version: str
    model: str | None = None
    weights_sha256: str | None = None
    settings: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, row: dict) -> "Producer":
        return cls(**row)


@dataclass(frozen=True)
class TextHypothesis:
    """One reading of a region; ``score`` is the producer's own, uncalibrated."""

    text: str
    score: float


@dataclass(frozen=True)
class BibEvidence:
    """One region found in a query image, optionally with readings.

    ``claim`` is what the producer asserts the region is -- ``bib`` (a start
    number area) or ``text`` (any text, e.g. from a general OCR model) -- not
    a verified property; later stages may overrule it. ``region`` is ``None``
    when the producer reads without giving geometry.
    """

    region: Box | None
    region_score: float | None
    claim: str = "bib"
    hypotheses: tuple[TextHypothesis, ...] = ()

    def __post_init__(self):
        if self.claim not in CLAIMS:
            raise ValueError(f"unknown evidence claim: {self.claim}")
        if self.region is not None and (self.region[2] <= self.region[0] or self.region[3] <= self.region[1]):
            raise ValueError("region must have a positive area")

    def to_dict(self) -> dict:
        return {
            "region": None if self.region is None else [round(float(v), 1) for v in self.region],
            "region_score": None if self.region_score is None else round(float(self.region_score), 4),
            "claim": self.claim,
            "hypotheses": [{"text": h.text, "score": round(float(h.score), 4)} for h in self.hypotheses],
        }

    @classmethod
    def from_dict(cls, row: dict) -> "BibEvidence":
        region = row.get("region")
        return cls(
            region=None if region is None else tuple(region),
            region_score=row.get("region_score"),
            claim=row.get("claim", "bib"),
            hypotheses=tuple(TextHypothesis(**h) for h in row.get("hypotheses", ())),
        )


@dataclass(frozen=True)
class BibQuery:
    """One image region of one track that an extractor should look at.

    ``pixels`` are the frame pixels inside ``crop_bbox`` (RGB, height x width x 3);
    they are never serialised. ``track_id`` is the track the region was cut
    for -- a prior for attribution, not a statement that every BIB in the
    region belongs to that track.
    """

    frame: FrameContext | None
    track_id: int | None
    person_bbox: Box
    crop_bbox: tuple[int, int, int, int]
    pixels: np.ndarray = field(repr=False, compare=False)

    def __post_init__(self):
        x1, y1, x2, y2 = self.crop_bbox
        if self.pixels.shape[:2] != (y2 - y1, x2 - x1):
            raise ValueError("pixels do not match crop_bbox")


@dataclass(frozen=True)
class BibAttempt:
    """The result of one extractor on one query.

    ``status`` is ``ok`` or ``error``; with ``ok`` and no evidence the
    extractor simply returned nothing for this region (see module docstring).

    ``known_at`` is the knowledge time: the position of the live edge, in
    media seconds of the same source/run, at which this result was
    available. Live, that is the frame's media time plus the real processing
    delay; in an offline replay it is modelled (see docs/BIB_EVIDENCE.md).
    ``None`` means not recorded. The media time of what was seen is
    ``frame.timestamp``.
    """

    frame: FrameContext | None
    track_id: int | None
    person_bbox: Box
    crop_bbox: tuple[int, int, int, int]
    producer: Producer
    evidence: tuple[BibEvidence, ...] = ()
    status: str = "ok"
    known_at: float | None = None

    def __post_init__(self):
        if self.status not in ("ok", "error"):
            raise ValueError(f"unknown attempt status: {self.status}")

    def to_dict(self) -> dict:
        return {
            "frame": None if self.frame is None else self.frame.to_dict(),
            "track_id": self.track_id,
            "person_bbox": [round(float(v), 1) for v in self.person_bbox],
            "crop_bbox": list(self.crop_bbox),
            "producer": self.producer.to_dict(),
            "evidence": [e.to_dict() for e in self.evidence],
            "status": self.status,
            "known_at": None if self.known_at is None else round(float(self.known_at), 3),
        }

    @classmethod
    def from_dict(cls, row: dict) -> "BibAttempt":
        return cls(
            frame=FrameContext.from_dict(row.get("frame")),
            track_id=row.get("track_id"),
            person_bbox=tuple(row["person_bbox"]),
            crop_bbox=tuple(row["crop_bbox"]),
            producer=Producer.from_dict(row["producer"]),
            evidence=tuple(BibEvidence.from_dict(e) for e in row.get("evidence", ())),
            status=row.get("status", "ok"),
            known_at=row.get("known_at"),
        )


class BibExtractor(Protocol):
    """Anything that turns queries into attempts: a localizer, a reader, a spotter."""

    producer: Producer

    def extract(self, queries: Sequence[BibQuery]) -> list[BibAttempt]: ...


def crop_to_frame(box: Sequence[float], crop_bbox: Sequence[int]) -> Box:
    """Crop-relative pixels to full-frame pixels."""
    return (float(box[0]) + crop_bbox[0], float(box[1]) + crop_bbox[1],
            float(box[2]) + crop_bbox[0], float(box[3]) + crop_bbox[1])


def frame_to_crop(box: Sequence[float], crop_bbox: Sequence[int]) -> Box:
    """Full-frame pixels to crop-relative pixels."""
    return (float(box[0]) - crop_bbox[0], float(box[1]) - crop_bbox[1],
            float(box[2]) - crop_bbox[0], float(box[3]) - crop_bbox[1])


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()
