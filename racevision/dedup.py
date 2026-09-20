"""Doppelte Erkennungen derselben Person zusammenfassen.

RT-DETR liefert fuer eine Person gelegentlich **zwei** Boxen gleichzeitig: die
Ganzkoerperbox und zusaetzlich eine Teilkoerperbox, meist Kopf und Oberkoerper.
Beide haben die Klasse ``person``, beide sind plausibel, und ByteTrack macht
daraus folgerichtig zwei Tracks. Im Crosslauf-Ausschnitt betrifft das einen
stehenden Kampfrichter, der dadurch ueber rund sieben Sekunden zwei Kennungen
traegt.

Dieses Modul sitzt zwischen Detektor und Tracker und gibt in einem solchen Fall
nur **eine** Box weiter.

Warum IoU allein nicht reicht
-----------------------------

Eine Oberkoerperbox liegt vollstaendig in der Ganzkoerperbox, hat aber nur rund
die halbe Flaeche. Die IoU ist dann etwa 0,5 -- weit unter jeder Schwelle, die
man fuer "dieselbe Box" ansetzen wuerde. Entscheidend ist nicht die
Ueberlappung, sondern die **Enthaltung**: welcher Anteil der kleineren Box liegt
in der groesseren.

Warum Enthaltung allein auch nicht reicht
-----------------------------------------

Bei frontaler Kamera steht regelmaessig eine ferne Person vollstaendig
*innerhalb* der Box einer nahen Person. Enthaltung 1,0 -- und trotzdem zwei
verschiedene Menschen. Deshalb kommen zwei Groessenbedingungen dazu:

* die kleinere Box muss einen nennenswerten Anteil der Flaeche haben,
* sie muss **aehnlich breit** sein.

Das ist das eigentliche Unterscheidungsmerkmal: eine Oberkoerperbox ist so breit
wie die Ganzkoerperbox, nur kuerzer. Eine zweite Person darin ist deutlich
schmaler. Zwei nebeneinander laufende Sportler wiederum ueberlappen sich seitlich
und sind nicht ineinander enthalten.

Alle Schwellen sind einstellbar, und jede Entscheidung wird begruendet
mitgeliefert, damit sie nachvollziehbar bleibt.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np


@dataclass(frozen=True)
class DedupConfig:
    """Schwellen der Duplikatunterdrueckung.

    Bewusst konservativ: lieber eine Doppelspur uebrig lassen, als zwei
    Sportler zu einer Person verschmelzen. Ein zusaetzlicher Track ist ein
    sichtbarer Schoenheitsfehler, eine verschmolzene Identitaet ein stiller
    Datenfehler.
    """

    enabled: bool = True
    iou: float = 0.80
    """Ab hier gelten zwei Boxen als praktisch deckungsgleich."""

    containment: float = 0.85
    """Anteil der kleineren Box, der in der groesseren liegen muss."""

    min_area_ratio: float = 0.25
    """Kleinste zugelassene Flaeche der kleineren Box, relativ zur groesseren.

    Haelt ferne Personen frei, die zufaellig in der Box einer nahen liegen.
    """

    min_width_ratio: float = 0.70
    """Kleinste zugelassene Breite der kleineren Box, relativ zur groesseren.

    Das staerkste Merkmal: eine Teilkoerperbox ist etwa so breit wie die
    Ganzkoerperbox.
    """

    max_center_offset: float = 0.25
    """Groesster horizontaler Mittenversatz, in Breiten der groesseren Box."""

    confidence_margin: float = 0.10
    """Ab diesem Vorsprung gewinnt bei deckungsgleichen Boxen die Confidence."""


@dataclass(frozen=True)
class DedupDecision:
    """Eine einzelne Unterdrueckung, mit allen Zahlen, die dazu gefuehrt haben."""

    timestamp: float
    kept_box: tuple[float, float, float, float]
    dropped_box: tuple[float, float, float, float]
    kept_confidence: float
    dropped_confidence: float
    iou: float
    containment: float
    area_ratio: float
    width_ratio: float
    center_offset: float
    reason: str  # 'iou' oder 'containment'

    def describe(self) -> str:
        return (
            f"t={self.timestamp:8.2f}s  {self.reason:12s} "
            f"IoU {self.iou:.2f}  enthalten {self.containment:.2f}  "
            f"Flaeche {self.area_ratio:.2f}  Breite {self.width_ratio:.2f}  "
            f"conf {self.dropped_confidence:.2f} faellt weg, "
            f"{self.kept_confidence:.2f} bleibt"
        )


def _geometry(a: np.ndarray, b: np.ndarray) -> dict:
    """Kennzahlen des Paares. ``a`` ist die flaechengroessere Box."""
    ax1, ay1, ax2, ay2 = (float(v) for v in a)
    bx1, by1, bx2, by2 = (float(v) for v in b)

    aw, ah = max(0.0, ax2 - ax1), max(0.0, ay2 - ay1)
    bw, bh = max(0.0, bx2 - bx1), max(0.0, by2 - by1)
    area_a, area_b = aw * ah, bw * bh

    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)

    union = area_a + area_b - inter
    smaller = min(area_a, area_b)
    return {
        "iou": inter / union if union > 0 else 0.0,
        # Intersection over smaller area: der Anteil der kleineren Box, der in
        # der groesseren liegt.
        "containment": inter / smaller if smaller > 0 else 0.0,
        "area_ratio": (min(area_a, area_b) / max(area_a, area_b)) if max(area_a, area_b) > 0 else 0.0,
        "width_ratio": (min(aw, bw) / max(aw, bw)) if max(aw, bw) > 0 else 0.0,
        "center_offset": (
            abs((ax1 + ax2) / 2 - (bx1 + bx2) / 2) / aw if aw > 0 else float("inf")
        ),
    }


def _same_person(geo: dict, cfg: DedupConfig) -> str | None:
    """Liefert den Grund, wenn beide Boxen dieselbe Person zeigen, sonst None."""
    if geo["iou"] >= cfg.iou:
        return "iou"
    if (
        geo["containment"] >= cfg.containment
        and geo["area_ratio"] >= cfg.min_area_ratio
        and geo["width_ratio"] >= cfg.min_width_ratio
        and geo["center_offset"] <= cfg.max_center_offset
    ):
        return "containment"
    return None


def suppress_duplicates(
    detections: Sequence,
    config: DedupConfig | None = None,
    timestamp: float = 0.0,
) -> tuple[list, list[DedupDecision]]:
    """Gibt je realer Person nur noch eine Erkennung zurueck.

    ``detections`` sind Objekte mit ``bbox`` (x1, y1, x2, y2) und
    ``confidence``. Zurueck kommen die behaltenen Erkennungen in unveraenderter
    Reihenfolge sowie die getroffenen Entscheidungen.

    Behalten wird grundsaetzlich die **groessere** Box: die Ganzkoerperbox ist
    das, was Tracker und Bewegungsmerkmale brauchen. Nur wenn beide Boxen
    praktisch deckungsgleich sind, entscheidet die Confidence.
    """
    cfg = config or DedupConfig()
    items = list(detections)
    if not cfg.enabled or len(items) < 2:
        return items, []

    boxes = [np.asarray(d.bbox, dtype=np.float32) for d in items]
    areas = [
        max(0.0, float(b[2] - b[0])) * max(0.0, float(b[3] - b[1])) for b in boxes
    ]

    # Groesste Box zuerst: sie ist der Kandidat fuer die Ganzkoerperbox.
    order = sorted(
        range(len(items)),
        key=lambda i: (areas[i], items[i].confidence),
        reverse=True,
    )

    kept: list[int] = []
    decisions: list[DedupDecision] = []

    for index in order:
        suppressed_by = None
        reason = ""
        geometry = {}
        for position, keeper in enumerate(kept):
            geo = _geometry(boxes[keeper], boxes[index])
            found = _same_person(geo, cfg)
            if found:
                suppressed_by, reason, geometry = position, found, geo
                break

        if suppressed_by is None:
            kept.append(index)
            continue

        keeper = kept[suppressed_by]
        winner, loser = keeper, index
        # Deckungsgleiche Boxen: dann darf die deutlich sicherere gewinnen,
        # auch wenn sie ein paar Pixel kleiner ist.
        if (
            reason == "iou"
            and items[index].confidence > items[keeper].confidence + cfg.confidence_margin
        ):
            kept[suppressed_by] = index
            winner, loser = index, keeper

        decisions.append(
            DedupDecision(
                timestamp=float(timestamp),
                kept_box=tuple(float(v) for v in boxes[winner]),
                dropped_box=tuple(float(v) for v in boxes[loser]),
                kept_confidence=float(items[winner].confidence),
                dropped_confidence=float(items[loser].confidence),
                iou=float(geometry["iou"]),
                containment=float(geometry["containment"]),
                area_ratio=float(geometry["area_ratio"]),
                width_ratio=float(geometry["width_ratio"]),
                center_offset=float(geometry["center_offset"]),
                reason=reason,
            )
        )

    keep_set = set(kept)
    return [d for i, d in enumerate(items) if i in keep_set], decisions
