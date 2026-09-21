"""Small immutable references at frame/result boundaries, not pipeline state.

Media times are seconds in one source/run time domain. They are neither UTC
nor integer PTS ticks. Local frame/track IDs only identify data within a run.
"""

from dataclasses import asdict, dataclass
import math


@dataclass(frozen=True)
class SourceContext:
    source_id: str
    run_id: str

    def __post_init__(self):
        if not self.source_id or not self.run_id:
            raise ValueError("source_id and run_id must be nonempty")

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class FrameContext:
    """Reference to an analysis frame, shared by its person observations.

    source_index is local to the reader/seek, not a global video frame number.
    None source means the caller supplied no identity; none is invented.
    timestamp_origin describes provenance, never consumer acceptance.
    """

    source: SourceContext | None
    timestamp: float
    frame: int
    source_index: int | None
    width: int
    height: int
    timestamp_origin: str = "unspecified"

    def __post_init__(self):
        if not math.isfinite(self.timestamp):
            raise ValueError("frame timestamp must be finite media seconds")
        if self.width <= 0 or self.height <= 0:
            raise ValueError("frame dimensions must be positive")
        if self.timestamp_origin not in ("source_pts", "estimated", "unspecified"):
            raise ValueError("unknown timestamp provenance")

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, row: dict | None):
        if row is None:
            return None
        values = dict(row)
        source = values.get("source")
        values["source"] = SourceContext(**source) if source is not None else None
        return cls(**values)
