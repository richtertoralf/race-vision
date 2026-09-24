"""Scene knowledge of a fixed camera: zones and lines in image coordinates.

docs/BIB_EVIDENCE.md. A scene describes a camera position (e.g. a finish
chute and the finish line), not a run. From a track's person observations it
derives zone events -- entered a zone, crossed a line -- that are attached to
the track like any other evidence. Nothing is filtered: a track keeps its
whole history; whether it matters to a consumer (e.g. it crossed the finish
line) becomes a fact about the track with a media time.

The reference point of a person is the foot point: bottom centre of the box.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

Point = tuple[float, float]


@dataclass(frozen=True)
class Zone:
    name: str
    polygon: tuple[Point, ...]

    def contains(self, point: Point) -> bool:
        """Even-odd rule."""
        x, y = point
        inside = False
        pts = self.polygon
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                inside = not inside
        return inside


@dataclass(frozen=True)
class Line:
    name: str
    a: Point
    b: Point

    def crossing(self, p: Point, q: Point) -> float | None:
        """Fraction along p->q where the segment crosses this line, or None."""
        (x1, y1), (x2, y2) = self.a, self.b
        dx, dy = q[0] - p[0], q[1] - p[1]
        ex, ey = x2 - x1, y2 - y1
        denom = dx * ey - dy * ex
        if denom == 0:
            return None
        s = ((x1 - p[0]) * ey - (y1 - p[1]) * ex) / denom     # along p->q
        u = ((x1 - p[0]) * dy - (y1 - p[1]) * dx) / denom     # along the line
        return s if 0.0 <= s <= 1.0 and 0.0 <= u <= 1.0 else None


@dataclass(frozen=True)
class Scene:
    name: str
    zones: tuple[Zone, ...]
    lines: tuple[Line, ...]

    @classmethod
    def load(cls, path: str | Path) -> "Scene":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            name=data["name"],
            zones=tuple(Zone(z["name"], tuple(tuple(p) for p in z["polygon"])) for z in data.get("zones", [])),
            lines=tuple(Line(l["name"], tuple(l["a"]), tuple(l["b"])) for l in data.get("lines", [])),
        )


def foot_point(bbox) -> Point:
    return ((bbox[0] + bbox[2]) / 2, bbox[3])


def line_crossing(line: Line, before: tuple[float, tuple], after: tuple[float, tuple]) -> dict | None:
    """The crossing of ``line`` between two consecutive observations (media_time, bbox) of a track.

    The time is interpolated between the two observations; ``direction`` is
    +1 when the foot point moves to the right of a -> b.
    """
    (t1, b1), (t2, b2) = before, after
    p, q = foot_point(b1), foot_point(b2)
    s = line.crossing(p, q)
    if s is None:
        return None
    (x1, y1), (x2, y2) = line.a, line.b
    side = (x2 - x1) * (q[1] - y1) - (y2 - y1) * (q[0] - x1)
    return {"kind": "cross", "name": line.name, "media_time": round(t1 + s * (t2 - t1), 3),
            "direction": 1 if side > 0 else -1}


def zone_events(scene: Scene, observations: list[tuple[float, tuple]]) -> list[dict]:
    """Enter/leave events per zone and crossings per line, in media time.

    ``observations``: (media_time, bbox) of one track in any order. A
    crossing's time is interpolated between the two observations around it;
    ``direction`` is +1 when the foot point moves to the right of a -> b.
    """
    rows = sorted(observations, key=lambda o: o[0])
    events = []
    for zone in scene.zones:
        inside = False
        for t, bbox in rows:
            now = zone.contains(foot_point(bbox))
            if now != inside:
                events.append({"kind": "enter" if now else "leave", "name": zone.name, "media_time": round(t, 3)})
                inside = now
    for line in scene.lines:
        for before, after in zip(rows, rows[1:]):
            event = line_crossing(line, before, after)
            if event is not None:
                events.append(event)
    return sorted(events, key=lambda e: e["media_time"])
