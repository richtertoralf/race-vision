"""Die Beobachtung als Ausgabeeinheit.

Eine Beobachtung ist das, was race-vision aus dem Videobild meldet: eine
Person, zu einem Zeitpunkt, an einer Stelle im Bild, mit einer
Erkennungswahrscheinlichkeit und einer ueber mehrere Bilder durchgehaltenen
Track-Kennung.

Geschrieben wird JSON Lines: eine Zeile je Beobachtung, mitlaufend, ohne
Datenbank und ohne dass die Datei am Stueck im Speicher liegen muss. Damit
laesst sich die Ausgabe mit ``grep``, ``jq`` oder ein paar Zeilen Python
weiterverarbeiten.

Seit M2.1 traegt jede Zeile zusaetzlich den Lebenszyklus des Tracks **zu
diesem Zeitpunkt**: ``provisional`` oder ``confirmed``. Damit laesst sich
nachlesen, ab wann eine Spur als Beobachtung galt -- und nicht nur, wie sie
am Ende eingestuft wurde.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import IO


@dataclass(frozen=True)
class Observation:
    """Eine Person in einem Bild, einem Track zugeordnet.

    ``state`` ist ``provisional`` oder ``confirmed``. Fachlich belastbar sind
    nur bestaetigte Beobachtungen; vorlaeufige bleiben in der Ausgabe, weil
    sie fuer die Entwicklung gebraucht werden.
    """

    timestamp: float
    track_id: int
    cls: str
    confidence: float
    bbox: tuple[float, float, float, float]  # x1, y1, x2, y2 in Pixeln
    frame: int
    state: str = "provisional"  # Lebenszyklus zu diesem Zeitpunkt

    def to_dict(self) -> dict:
        return {
            "timestamp": round(self.timestamp, 3),
            "track_id": self.track_id,
            # 'class' ist in Python reserviert, in der Ausgabe aber der
            # passende Name.
            "class": self.cls,
            "confidence": round(self.confidence, 4),
            "bbox": [round(float(v), 1) for v in self.bbox],
            "frame": self.frame,
            "state": self.state,
        }

    @property
    def is_confirmed(self) -> bool:
        return self.state == "confirmed"


class ObservationWriter:
    """Schreibt Beobachtungen fortlaufend als JSON Lines."""

    def __init__(self, path: str) -> None:
        self.path = path
        self._file: IO[str] = open(path, "w", encoding="utf-8")
        self.count = 0

    def write(self, observation: Observation) -> None:
        self._file.write(json.dumps(observation.to_dict(), ensure_ascii=False) + "\n")
        self.count += 1

    def close(self) -> None:
        self._file.close()

    def __enter__(self) -> "ObservationWriter":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
