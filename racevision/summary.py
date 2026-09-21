"""Die Track-Zusammenfassung: was ein Track als Ganzes ueber eine Person sagt.

Ein einzelnes Bild zeigt eine Person an einer Stelle. Ein Track zeigt, was sie
getan hat: wie lange sie im Bild war, wie weit sie sich bewegt hat, ob sie auf
die Kamera zugekommen ist, ob sie das Bild verlassen hat oder eine Minute lang
am selben Fleck stand.

Der Offline-Aufrufer bewertet die Rolle am Trackende. Die Berechnung selbst
kann bereits die bis dahin verfuegbare Historie eines laufenden Tracks nutzen.

Alle Bewegungsmasse gibt es zweimal:

* in **Pixeln**, weil das die unmittelbare Beobachtung ist,
* in **Koerperhoehen**, weil nur das ueber die Bildtiefe vergleichbar ist. Eine
  Person 40 px hoch am Horizont legt in derselben Zeit viel weniger Pixel
  zurueck als dieselbe Person 400 px hoch vor der Kamera -- bei gleicher realer
  Geschwindigkeit.

Ausgegeben wird JSON Lines, eine Zeile je abgeschlossenem Track -- **auch fuer
vorlaeufige Tracks**. Ein Track, der nie bestaetigt wurde, verschwindet nicht
aus der Ausgabe, er traegt ``"state": "provisional"``. Dies ist technische
Tracking-Evidenz, keine Entscheidung ueber Consumer-Verwendbarkeit.
``first_seen`` bleibt der Beginn der ausgegebenen Personenobservations;
``tracking_first_seen`` erhaelt separat den frueheren internen Trackbeginn.

Keine Datenbank.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import IO

import numpy as np

from .roles import RoleAssessment
from .context import FrameContext

# Abstand zum Bildrand, ab dem eine Box als "am Rand" gilt.
EDGE_MARGIN_PX = 6.0

# Ab dieser Geschwindigkeit (Koerperhoehen je Sekunde) gilt eine Person als
# in Bewegung. Darunter ist es Zappeln der Box, nicht Fortbewegung.
MOVING_THRESHOLD_BH = 0.25


@dataclass
class TrackRecord:
    """Sammelt die Beobachtungen eines Tracks, solange er lebt."""

    track_id: int
    cls: str = "person"
    state: str = "provisional"
    confirmed_at: float | None = None
    confirmed_by: str | None = None
    evidence: dict = field(default_factory=dict)
    times: list[float] = field(default_factory=list)
    boxes: list[tuple[float, float, float, float]] = field(default_factory=list)
    confidences: list[float] = field(default_factory=list)
    crops: list = field(default_factory=list)   # CropCandidate, siehe visual.py
    tracking_first_seen: float | None = None
    first_frame_context: FrameContext | None = None
    last_frame_context: FrameContext | None = None

    def add(self, timestamp: float, bbox, confidence: float) -> None:
        self.times.append(float(timestamp))
        self.boxes.append(tuple(float(v) for v in bbox))
        self.confidences.append(float(confidence))

    def __len__(self) -> int:
        return len(self.times)


def _percentile(values: list[float], q: float) -> float:
    return float(np.percentile(values, q)) if values else 0.0


def motion_features(
    record: TrackRecord, width: int, height: int
) -> dict:
    """Berechnet die Bewegungsmerkmale eines Tracks.

    Die Merkmale sind bewusst einfach und einzeln nachvollziehbar. Keines ist
    fuer sich eine Rollenentscheidung -- es sind Beobachtungen.
    """
    times = record.times
    boxes = record.boxes
    count = len(times)
    if count == 0:
        return {"number_of_detections": 0, "duration": 0.0}

    xs = np.array([(b[0] + b[2]) / 2 for b in boxes], dtype=np.float64)
    ys = np.array([(b[1] + b[3]) / 2 for b in boxes], dtype=np.float64)
    ws = np.array([b[2] - b[0] for b in boxes], dtype=np.float64)
    hs = np.array([b[3] - b[1] for b in boxes], dtype=np.float64)
    ts = np.array(times, dtype=np.float64)

    duration = float(ts[-1] - ts[0])

    path_px = 0.0
    path_bh = 0.0
    speeds_px: list[float] = []
    speeds_bh: list[float] = []
    interval_weights: list[float] = []
    max_gap = 0.0

    for i in range(1, count):
        dt = float(ts[i] - ts[i - 1])
        max_gap = max(max_gap, dt)
        step = math.hypot(float(xs[i] - xs[i - 1]), float(ys[i] - ys[i - 1]))
        reference = max(1.0, float((hs[i] + hs[i - 1]) / 2))
        path_px += step
        path_bh += step / reference
        if dt > 1e-6:
            speeds_px.append(step / dt)
            speeds_bh.append((step / reference) / dt)
            interval_weights.append(dt)

    net_px = math.hypot(float(xs[-1] - xs[0]), float(ys[-1] - ys[0]))
    reference_all = max(1.0, float(np.mean(hs)))

    moving_time = sum(
        w for s, w in zip(speeds_bh, interval_weights) if s >= MOVING_THRESHOLD_BH
    )
    total_time = sum(interval_weights)

    def touches_edge(box) -> bool:
        x1, y1, x2, y2 = box
        return (
            x1 <= EDGE_MARGIN_PX
            or y1 <= EDGE_MARGIN_PX
            or x2 >= width - EDGE_MARGIN_PX
            or y2 >= height - EDGE_MARGIN_PX
        )

    edge_hits = sum(1 for b in boxes if touches_edge(b))

    height_start = float(hs[0])
    height_end = float(hs[-1])
    height_min = float(hs.min())
    height_max = float(hs.max())

    return {
        "number_of_detections": count,
        "first_seen": float(ts[0]),
        "last_seen": float(ts[-1]),
        "duration": duration,
        "detection_rate": count / duration if duration > 0 else 0.0,
        "max_gap": max_gap,

        "bbox_start": [round(v, 1) for v in boxes[0]],
        "bbox_end": [round(v, 1) for v in boxes[-1]],
        "min_bbox_size": [round(float(ws.min()), 1), round(height_min, 1)],
        "max_bbox_size": [round(float(ws.max()), 1), round(height_max, 1)],

        "distance_travelled_in_image": path_px,
        "net_displacement": net_px,
        "average_motion": path_px / duration if duration > 0 else 0.0,
        "max_motion": max(speeds_px) if speeds_px else 0.0,

        "path_body_heights": path_bh,
        "net_body_heights": net_px / reference_all,
        "average_speed_bh": path_bh / duration if duration > 0 else 0.0,
        "peak_speed_bh": _percentile(speeds_bh, 90),
        "moving_fraction": moving_time / total_time if total_time > 0 else 0.0,
        "straightness": net_px / path_px if path_px > 1e-6 else 0.0,

        "height_start": height_start,
        "height_end": height_end,
        "height_growth": height_max / max(1.0, height_min),
        "height_change": height_end / max(1.0, height_start),

        "direction": [
            round(float(xs[-1] - xs[0]), 1),
            round(float(ys[-1] - ys[0]), 1),
        ],
        "image_position": [
            round(float(np.mean(xs)) / max(1, width), 3),
            round(float(np.mean(ys)) / max(1, height), 3),
        ],
        "edge_fraction": edge_hits / count,
        "enters_frame": touches_edge(boxes[0]),
        "leaves_frame": touches_edge(boxes[-1]),

        "mean_confidence": float(np.mean(record.confidences)) if record.confidences else 0.0,
        "max_confidence": float(np.max(record.confidences)) if record.confidences else 0.0,
    }


@dataclass
class TrackSummary:
    """Der Lebenslauf eines abgeschlossenen Tracks."""

    track_id: int
    cls: str
    features: dict
    assessment: RoleAssessment | None = None
    state: str = "provisional"
    confirmed_at: float | None = None
    confirmed_by: str | None = None
    evidence: dict = field(default_factory=dict)
    tracking_first_seen: float | None = None
    first_frame_context: FrameContext | None = None
    last_frame_context: FrameContext | None = None

    @property
    def is_confirmed(self) -> bool:
        return self.state == "confirmed"

    # -- bequeme Zugriffe fuer Bericht und Debugbild -------------------------

    @property
    def duration(self) -> float:
        return float(self.features.get("duration", 0.0))

    @property
    def detections(self) -> int:
        return int(self.features.get("number_of_detections", 0))

    @property
    def first_seen(self) -> float:
        return float(self.features.get("first_seen", 0.0))

    @property
    def last_seen(self) -> float:
        return float(self.features.get("last_seen", 0.0))

    @property
    def role(self) -> str:
        return self.assessment.role if self.assessment else "unknown"

    @property
    def role_score(self) -> float:
        return self.assessment.score if self.assessment else 0.0

    def to_dict(self) -> dict:
        features = self.features
        out = {
            "track_id": self.track_id,
            "class": self.cls,
            # Technischer Lifecycle; keine Aussage ueber BIB-Gueltigkeit.
            "state": self.state,
            "confirmed_at": (
                round(self.confirmed_at, 3) if self.confirmed_at is not None else None
            ),
            "confirmed_by": self.confirmed_by,
            "confirmation_evidence": self.evidence,
            "first_seen": round(float(features.get("first_seen", 0.0)), 3),
            "last_seen": round(float(features.get("last_seen", 0.0)), 3),
            "duration": round(float(features.get("duration", 0.0)), 3),
            "number_of_detections": int(features.get("number_of_detections", 0)),
            "detection_rate": round(float(features.get("detection_rate", 0.0)), 2),
            "max_gap": round(float(features.get("max_gap", 0.0)), 3),

            "bbox_start": features.get("bbox_start"),
            "bbox_end": features.get("bbox_end"),
            "min_bbox_size": features.get("min_bbox_size"),
            "max_bbox_size": features.get("max_bbox_size"),

            "distance_travelled_in_image": round(
                float(features.get("distance_travelled_in_image", 0.0)), 1
            ),
            "net_displacement": round(float(features.get("net_displacement", 0.0)), 1),
            "average_motion": round(float(features.get("average_motion", 0.0)), 2),
            "max_motion": round(float(features.get("max_motion", 0.0)), 2),

            "motion": {
                "path_body_heights": round(float(features.get("path_body_heights", 0.0)), 3),
                "average_speed_bh": round(float(features.get("average_speed_bh", 0.0)), 3),
                "peak_speed_bh": round(float(features.get("peak_speed_bh", 0.0)), 3),
                "moving_fraction": round(float(features.get("moving_fraction", 0.0)), 3),
                "straightness": round(float(features.get("straightness", 0.0)), 3),
                "height_start": round(float(features.get("height_start", 0.0)), 1),
                "height_end": round(float(features.get("height_end", 0.0)), 1),
                "height_growth": round(float(features.get("height_growth", 1.0)), 2),
                "direction": features.get("direction"),
                "image_position": features.get("image_position"),
                "edge_fraction": round(float(features.get("edge_fraction", 0.0)), 3),
                "enters_frame": bool(features.get("enters_frame", False)),
                "leaves_frame": bool(features.get("leaves_frame", False)),
            },
            "confidence": round(float(features.get("max_confidence", 0.0)), 4),
        }
        if self.assessment is not None:
            out.update(self.assessment.to_dict())
        else:
            out["role"] = "unknown"
            out["role_score"] = 0.0
            out["role_candidates"] = {}
        out["tracking_first_seen"] = self.tracking_first_seen
        for name in ("first_frame_context", "last_frame_context"):
            ref = getattr(self, name)
            if ref is not None:
                out[name] = ref.to_dict()
        return out


class SummaryWriter:
    """Schreibt Track-Zusammenfassungen als JSON Lines."""

    def __init__(self, path: str) -> None:
        self.path = path
        self._file: IO[str] = open(path, "w", encoding="utf-8")
        self.count = 0

    def write(self, summary: TrackSummary) -> None:
        self._file.write(json.dumps(summary.to_dict(), ensure_ascii=False) + "\n")
        self._file.flush()
        self.count += 1

    def close(self) -> None:
        self._file.close()

    def __enter__(self) -> "SummaryWriter":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
