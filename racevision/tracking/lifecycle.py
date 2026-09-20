"""Der Lebenszyklus eines Tracks: wann ist eine Spur eine Beobachtung?

ByteTrack hat einen eigenen Zustandsautomaten -- ``NEW``, ``TRACKED``,
``LOST``, ``REMOVED``. Der beantwortet aber eine andere Frage, naemlich ob
eine Spur im naechsten Bild noch zugeordnet werden darf. Er sagt nichts
darueber, ob hinter der Spur wirklich ein Mensch steht.

Genau das ist der Unterschied, den M2.1 einfuehrt:

``provisional``
    Der Tracker fuehrt die Spur, aber sie ist noch nichts, worauf man etwas
    bauen wuerde. Vielleicht ein Mensch, vielleicht ein Detektionsartefakt.

``confirmed``
    Genug Evidenz. Ab hier ist es eine Beobachtung, die spaeter ein Ereignis
    nach aussen erzeugen darf.

Der Uebergang ist einseitig. Einmal bestaetigt, bleibt bestaetigt -- sonst
haette eine Person, die kurz hinter einem Pfosten verschwindet, ploetzlich
wieder einen geringeren Stellenwert.

Warum nicht einfach eine Mindestdauer
-------------------------------------

Die naheliegende Regel waere::

    if duration >= 3.0:
        confirmed = True

Sie ist aber falsch, und zwar in beide Richtungen.

*Zu streng:* Ein Sportler kann spaet ins Bild kommen, schnell durch eine Ecke
laufen oder halb verdeckt sein. Drei Sekunden hat er dann nie, und trotzdem ist
er eindeutig da -- fuenfmal hintereinander mit 90 % erkannt.

*Zu lasch:* Eine teilverdeckte Person im Hintergrund erzeugt ueber vier
Sekunden hinweg immer wieder schwache Boxen. Die Dauer reicht, der Inhalt
nicht.

Dauer ist also ein Merkmal von mehreren, nicht das Kriterium.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Lifecycle(Enum):
    """Der fachliche Zustand eines Tracks."""

    PROVISIONAL = "provisional"
    CONFIRMED = "confirmed"


@dataclass(frozen=True)
class ConfirmationConfig:
    """Wann aus einer Spur eine Beobachtung wird.

    Die Regel hat eine Grundbedingung und danach **zwei** Wege. Das ist der
    Kern: ein kurzer, aber sehr eindeutiger Track soll nicht an einer
    Mindestdauer scheitern.
    """

    min_detections: int = 3
    """So oft muss der Track ueberhaupt zugeordnet worden sein.

    Zwei Beobachtungen belegen keine Kontinuitaet -- sie sind eine Linie durch
    zwei Punkte.
    """

    min_continuity: float = 0.6
    """Anteil der Gelegenheiten, bei denen der Track tatsaechlich eine
    Erkennung bekommen hat.

    Zaehlt keine Bilder als Schwellenwert, sondern setzt Treffer ins
    Verhaeltnis zu Versuchen -- das ist unabhaengig von der Analysefrequenz.
    """

    min_duration: float = 0.8
    """Weg 1: so lange muss der Track bestehen ...

    In Sekunden, wie alles Zeitliche seit M2.
    """

    min_confidence: float = 0.50
    """... und so sicher muessen seine Erkennungen im Mittel sein."""

    strong_detections: int = 3
    """Weg 2: so viele *sehr sichere* Erkennungen genuegen allein.

    Damit wird der kurze, eindeutige Track bestaetigt, ohne dass die Dauer
    zaehlt.
    """

    strong_confidence: float = 0.85
    """Ab hier gilt eine einzelne Erkennung als sehr sicher."""


@dataclass
class ConfirmationEvidence:
    """Was ueber einen Track bisher bekannt ist.

    Wird vom Tracker bei jeder Zuordnung fortgeschrieben; die Regel selbst
    haelt keinen Zustand.
    """

    detections: int = 0
    strong: int = 0
    confidence_sum: float = 0.0
    max_confidence: float = 0.0
    opportunities: int = 1
    duration: float = 0.0

    def add(self, score: float, strong_confidence: float) -> None:
        self.detections += 1
        self.confidence_sum += score
        self.max_confidence = max(self.max_confidence, score)
        if score >= strong_confidence:
            self.strong += 1

    @property
    def mean_confidence(self) -> float:
        return self.confidence_sum / self.detections if self.detections else 0.0

    @property
    def continuity(self) -> float:
        return self.detections / max(1, self.opportunities)

    def to_dict(self) -> dict:
        return {
            "detections": self.detections,
            "strong_detections": self.strong,
            "mean_confidence": round(self.mean_confidence, 4),
            "max_confidence": round(self.max_confidence, 4),
            "continuity": round(self.continuity, 3),
            "duration": round(self.duration, 3),
        }


def confirmation_reason(
    evidence: ConfirmationEvidence, config: ConfirmationConfig | None = None
) -> str | None:
    """Prueft die Bestaetigungsregel und begruendet das Ergebnis.

    Liefert ``None``, solange der Track vorlaeufig bleibt, sonst den Namen des
    Weges, ueber den er bestaetigt wurde -- damit in der Ausgabe steht, *warum*
    ein Track als Beobachtung gilt.
    """
    cfg = config or ConfirmationConfig()

    # Grundbedingung: genug Versuche, und die meisten davon erfolgreich.
    if evidence.detections < cfg.min_detections:
        return None
    if evidence.continuity < cfg.min_continuity:
        return None

    # Weg 1: der Normalfall -- der Track haelt eine Weile und ist dabei
    # einigermassen sicher erkannt.
    if (
        evidence.duration >= cfg.min_duration
        and evidence.mean_confidence >= cfg.min_confidence
    ):
        return "duration"

    # Weg 2: kurz, aber eindeutig. Wer dreimal hintereinander mit 85 % erkannt
    # wird, ist da -- auch wenn er nach einer halben Sekunde wieder weg ist.
    if evidence.strong >= cfg.strong_detections:
        return "confidence"

    return None
