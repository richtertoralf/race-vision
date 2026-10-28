"""Secured moments: image regions of a track, kept cheaply until someone evaluates them.

docs/BIB_EVIDENCE.md ("Momente sichern, Inferenz einteilen"). Securing runs
with tracking and never waits for a model; evaluating runs later, as fast as
the hardware allows. A moment belongs to a track, not to BIB recognition:
it carries everything a later evaluation needs -- media time, when it was
secured, the region, the person box and every person box of the frame (for
attribution without keeping the observation stream).

Two purposes:

* ``base`` -- the regular planning; evaluated as soon as possible,
* ``reserve`` -- secured densely where evidence is likely (near range), but
  evaluated only on demand (follow-up around a first reading).
"""

from __future__ import annotations

import io
from collections import OrderedDict, defaultdict
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .context import FrameContext

Box = tuple[float, float, float, float]
PURPOSES = ("base", "reserve")


@dataclass(frozen=True)
class TrackMoment:
    moment_id: str
    frame: FrameContext
    track_id: int
    person_bbox: Box
    crop_bbox: tuple[int, int, int, int]
    persons: tuple[tuple[int, Box], ...]     # every person of the frame: (track_id, box)
    captured_at: float                       # live-edge media time when secured
    purpose: str
    quality: dict[str, Any] = field(default_factory=dict)
    image_ref: str | None = None             # stored crop; None when the source can be replayed
    # The crop itself (``encode_pixels``), held in memory while the moment waits; never serialised.
    pixels: bytes | None = field(default=None, repr=False, compare=False)

    def __post_init__(self):
        if self.purpose not in PURPOSES:
            raise ValueError(f"unknown moment purpose: {self.purpose}")

    @property
    def media_time(self) -> float:
        return self.frame.timestamp

    def to_dict(self) -> dict:
        return {"moment_id": self.moment_id, "frame": self.frame.to_dict(), "track_id": self.track_id,
                "person_bbox": [round(v, 1) for v in self.person_bbox], "crop_bbox": list(self.crop_bbox),
                "persons": [[t, [round(v, 1) for v in b]] for t, b in self.persons],
                "captured_at": round(self.captured_at, 3), "purpose": self.purpose, "quality": self.quality,
                "image_ref": self.image_ref}


@dataclass
class CapturePolicy:
    """Which observations become moments (causal: sees only the past of the track).

    ``base``: at most every ``interval`` s while the person is at least
    ``min_height`` px tall; an unchanged view (centre and height within
    ``change`` of the height) again only after ``keepalive`` s -- the planning
    of the end-to-end run. ``reserve``: every other observation in the near
    range (``near_height`` px and, if given, inside ``near_zone``).
    """

    interval: float = 0.5
    min_height: float = 90.0
    change: float = 0.10
    keepalive: float = 10.0
    near_height: float = 150.0
    near_zone: Any = None                    # racevision.scene.Zone or None
    _last: dict[int, tuple[float, Box]] = field(default_factory=dict, repr=False)

    def forget(self, track_id: int) -> None:
        """Release capture history after a track leaves the live retention window."""
        self._last.pop(track_id, None)

    def settings(self) -> dict:
        return {"interval": self.interval, "min_height": self.min_height, "change": self.change,
                "keepalive": self.keepalive, "near_height": self.near_height,
                "near_zone": None if self.near_zone is None else self.near_zone.name}

    def _is_base(self, track_id: int, t: float, box: Box) -> bool:
        height = box[3] - box[1]
        if height < self.min_height:
            return False
        last = self._last.get(track_id)
        if last is None:
            return True
        last_t, last_box = last
        if t - last_t < self.interval - 1e-6:
            return False
        if t - last_t < self.keepalive:
            last_h = last_box[3] - last_box[1]
            shift = max(abs((box[0] + box[2]) - (last_box[0] + last_box[2])) / 2,
                        abs((box[1] + box[3]) - (last_box[1] + last_box[3])) / 2)
            if shift < self.change * last_h and abs(height - last_h) < self.change * last_h:
                return False
        return True

    def _is_near(self, box: Box) -> bool:
        if box[3] - box[1] < self.near_height:
            return False
        return self.near_zone is None or self.near_zone.contains(((box[0] + box[2]) / 2, box[3]))

    def purpose(self, track_id: int, t: float, box: Box) -> str | None:
        """``base``, ``reserve`` or None (not secured)."""
        if self._is_base(track_id, t, box):
            self._last[track_id] = (t, box)
            return "base"
        return "reserve" if self._is_near(box) else None


def encode_pixels(crop: np.ndarray, quality: int = 95) -> bytes:
    """A secured crop as JPEG: about a tenth of the raw size, so a bounded store stays small."""
    from PIL import Image

    buffer = io.BytesIO()
    Image.fromarray(np.ascontiguousarray(crop)).save(buffer, format="JPEG", quality=quality)
    return buffer.getvalue()


def decode_pixels(data: bytes) -> np.ndarray:
    from PIL import Image

    return np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))


class MomentStore:
    """Reserve moments per track, bounded; base moments go straight to the scheduler.

    Per track at most ``reserve_per_track`` reserve moments (oldest evicted
    first); moments older than ``retention`` s of media time are released.
    Evictions and releases are counted -- nothing disappears silently.
    """

    def __init__(self, reserve_per_track: int = 40, retention: float = 120.0) -> None:
        self.reserve_per_track = reserve_per_track
        self.retention = retention
        self._reserve: dict[int, OrderedDict[str, TrackMoment]] = defaultdict(OrderedDict)
        self.evicted = 0          # pushed out by the per-track bound
        self.released = 0         # retention ended without being needed
        self.taken = 0            # handed to the scheduler

    def add(self, moment: TrackMoment) -> None:
        stock = self._reserve[moment.track_id]
        stock[moment.moment_id] = moment
        while len(stock) > self.reserve_per_track:
            stock.popitem(last=False)
            self.evicted += 1

    def discard(self, track_id: int) -> None:
        """Release reserves after an observed identity discontinuity."""
        self.released += len(self._reserve.pop(track_id, {}))

    def take_around(self, track_id: int, media_time: float, window: float) -> list[TrackMoment]:
        """Remove and return the reserve moments of a track within ``window`` s of ``media_time``."""
        stock = self._reserve.get(track_id)
        if not stock:
            return []
        chosen = [m for m in stock.values() if abs(m.media_time - media_time) <= window]
        for m in chosen:
            del stock[m.moment_id]
        self.taken += len(chosen)
        return chosen

    def release_older_than(self, now: float) -> None:
        for track_id in list(self._reserve):
            stock = self._reserve[track_id]
            for moment_id in [k for k, m in stock.items() if m.media_time < now - self.retention]:
                del stock[moment_id]
                self.released += 1
            if not stock:
                del self._reserve[track_id]

    @property
    def held(self) -> int:
        return sum(len(s) for s in self._reserve.values())
