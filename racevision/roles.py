"""Rolleneinschaetzung aus der verfuegbaren Person-Track-Historie.

race-vision erkennt Personen. Ob eine Person *wahrscheinlich* ein Sportler ist,
ist eine zusaetzliche Beobachtung -- keine Auswahl. Der Track bleibt immer
``class = person``; niemand wird aus dem Tracking entfernt, weil er als
Zuschauer eingeschaetzt wurde.

Vier moegliche Rollen:

``athlete``     Bildevidenz fuer Sportlerrolle, keine bestaetigte Teilnahme
``official``    Kampfrichter, Streckenposten, Helfer
``spectator``   Zuschauer
``unknown``     die Evidenz reicht nicht

``unknown`` ist ausdruecklich ein gutes Ergebnis. Eine falsche sichere
Einschaetzung ist schlechter als ein ehrliches "weiss nicht".

Zwei Quellen
------------

**Bewegung.** Was ein Track ueber die Zeit tut, verraet viel: bewegt sich die
Person zuegig und geradlinig durch das Bild, waechst sie stark, weil sie auf die
Kamera zulaeuft -- oder steht sie eine Minute lang an derselben Stelle?

Bewegung kann aber nur *Sportler* von *Umstehenden* trennen. Ein Kampfrichter
und ein Zuschauer stehen beide. Diese beiden auseinanderzuhalten ist keine Frage
der Bewegung, sondern des Aussehens.

**Aussehen.** Ein permissiv lizenziertes Bild-Text-Modell (SigLIP 2, Apache-2.0,
siehe ``visual.py`` und ``THIRD_PARTY.md``) bewertet einige wenige gute Crops
des Tracks gegen Textbeschreibungen der Rollen.

Beide Quellen werden zusammengefuehrt. Keine harte Regel: es gibt keine Zeile
"steht still, also Kampfrichter". Sportler bleiben nach dem Ziel ebenfalls
stehen.

Bewusst "Score", nicht "Wahrscheinlichkeit": das Verfahren ist nicht kalibriert,
und so zu tun waere unredlich.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

ATHLETE = "athlete"
OFFICIAL = "official"
SPECTATOR = "spectator"
UNKNOWN = "unknown"

ROLES = (ATHLETE, OFFICIAL, SPECTATOR)
ALL_ROLES = (ATHLETE, OFFICIAL, SPECTATOR, UNKNOWN)


def _ramp(value: float, low: float, high: float) -> float:
    """Weiche Schwelle: 0 unterhalb ``low``, 1 oberhalb ``high``, linear dazwischen."""
    if high <= low:
        return 1.0 if value >= high else 0.0
    return max(0.0, min(1.0, (value - low) / (high - low)))


@dataclass(frozen=True)
class RoleConfig:
    """Schwellen und Gewichte der Rollenbewertung."""

    # -- Bewegungsmerkmale: ab wann gilt ein Merkmal als ausgepraegt? ---------
    speed_low: float = 0.15       # Koerperhoehen je Sekunde
    speed_high: float = 0.90
    still_low: float = 0.05
    still_high: float = 0.35
    growth_low: float = 1.35      # Verhaeltnis groesste/kleinste Boxhoehe
    growth_high: float = 3.00
    linger_low: float = 8.0       # Sekunden im Bild
    linger_high: float = 35.0
    straight_low: float = 0.45
    straight_high: float = 0.90

    # -- Wie verlaesslich ist der Track ueberhaupt? --------------------------
    min_detections: int = 4
    reliable_detections: int = 12
    min_duration: float = 0.8
    reliable_duration: float = 3.0

    # -- Zusammenfuehrung ----------------------------------------------------
    motion_weight: float = 1.0
    visual_weight: float = 1.0
    min_role_score: float = 0.40   # darunter bleibt es unknown
    min_margin: float = 0.10       # Vorsprung vor der zweitbesten Rolle
    agreement_low: float = 0.40    # Bewegung und Bild widersprechen sich
    agreement_high: float = 0.85   # ... sind sich einig
    disagreement_floor: float = 0.25  # so viel bleibt selbst bei Widerspruch
    smoothing: float = 0.08        # keine Quelle darf eine Rolle ganz ausschliessen


@dataclass(frozen=True)
class Cue:
    """Ein einzelnes Merkmal, das fuer eine Seite spricht."""

    name: str
    strength: float   # 0 .. 1
    side: str         # 'athlete' oder 'bystander'
    weight: float

    def describe(self) -> str:
        return f"{self.name}: {self.strength:.2f}"


@dataclass
class MotionEvidence:
    """Was die Bewegung ueber die Rolle sagt."""

    athlete: float = 0.0
    bystander: float = 0.0
    strength: float = 0.0
    cues: list[Cue] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "athlete": round(self.athlete, 3),
            "bystander": round(self.bystander, 3),
            "strength": round(self.strength, 3),
            "cues": {c.name: round(c.strength, 3) for c in self.cues},
        }

    def top_cues(self, count: int = 3) -> list[Cue]:
        return sorted(self.cues, key=lambda c: c.strength * c.weight, reverse=True)[:count]


@dataclass
class VisualEvidence:
    """Was das Bild-Text-Modell ueber die Rolle sagt."""

    scores: dict = field(default_factory=dict)   # normiert ueber ROLES
    raw: dict = field(default_factory=dict)      # rohe Sigmoid-Werte je Rolle
    crops: int = 0
    strength: float = 0.0

    def to_dict(self) -> dict:
        return {
            "scores": {k: round(v, 3) for k, v in self.scores.items()},
            "raw": {k: round(v, 4) for k, v in self.raw.items()},
            "crops": self.crops,
            "strength": round(self.strength, 3),
        }


def motion_evidence(features: dict, config: RoleConfig | None = None) -> MotionEvidence:
    """Bewertet die Bewegungsmerkmale eines Tracks.

    ``features`` kommt aus :mod:`racevision.summary`. Erwartet werden unter
    anderem ``average_speed_bh``, ``straightness``, ``height_growth``,
    ``duration``, ``moving_fraction``, ``leaves_frame``.

    Ergebnis sind zwei Seiten: *athlete* und *bystander*. Weiter kommt man mit
    Bewegung allein nicht -- ein stehender Kampfrichter und ein stehender
    Zuschauer bewegen sich gleich.
    """
    cfg = config or RoleConfig()

    speed = float(features.get("average_speed_bh", 0.0))
    peak = float(features.get("peak_speed_bh", 0.0))
    straightness = float(features.get("straightness", 0.0))
    growth = float(features.get("height_growth", 1.0))
    duration = float(features.get("duration", 0.0))
    moving = float(features.get("moving_fraction", 0.0))
    leaves = bool(features.get("leaves_frame", False))
    enters = bool(features.get("enters_frame", False))
    path = float(features.get("path_body_heights", 0.0))

    cues = [
        Cue("bewegt sich zuegig", _ramp(speed, cfg.speed_low, cfg.speed_high), ATHLETE, 1.0),
        Cue("ueberwiegend in Bewegung", _ramp(moving, 0.35, 0.85), ATHLETE, 0.6),
        Cue("geradlinige Bahn", _ramp(straightness, cfg.straight_low, cfg.straight_high), ATHLETE, 0.6),
        Cue("kommt auf die Kamera zu", _ramp(growth, cfg.growth_low, cfg.growth_high), ATHLETE, 1.0),
        Cue("durchquert das Bild", _ramp(path, 1.5, 6.0) * (1.0 if (leaves or enters) else 0.5), ATHLETE, 0.8),
        Cue("kurze Spitzengeschwindigkeit", _ramp(peak, cfg.speed_high, 2.5 * cfg.speed_high), ATHLETE, 0.4),

        Cue("bleibt nahezu stehen", 1.0 - _ramp(speed, cfg.still_low, cfg.still_high), "bystander", 1.0),
        Cue("Groesse bleibt gleich", 1.0 - _ramp(growth, 1.10, cfg.growth_high), "bystander", 0.5),
        Cue("lange im Bild", _ramp(duration, cfg.linger_low, cfg.linger_high), "bystander", 0.8),
        Cue("bleibt an derselben Stelle", 1.0 - _ramp(path, 0.4, 2.0), "bystander", 0.7),
    ]

    athlete_max = sum(c.weight for c in cues if c.side == ATHLETE)
    bystander_max = sum(c.weight for c in cues if c.side == "bystander")
    athlete = sum(c.strength * c.weight for c in cues if c.side == ATHLETE) / athlete_max
    bystander = sum(c.strength * c.weight for c in cues if c.side == "bystander") / bystander_max

    total = athlete + bystander
    if total <= 0:
        return MotionEvidence(0.5, 0.5, 0.0, cues)

    # Staerke der Aussage: wie klar faellt sie aus? Zwei gleich starke Seiten
    # sind keine Evidenz, auch wenn beide hoch sind.
    strength = _ramp(abs(athlete - bystander) / total, 0.08, 0.45)
    strength *= _ramp(max(athlete, bystander), 0.15, 0.45)

    return MotionEvidence(athlete / total, bystander / total, strength, cues)


def _smooth(scores: dict, epsilon: float) -> dict:
    """Nimmt einer Verteilung die Null.

    Ohne das koennte eine Quelle eine Rolle endgueltig ausschliessen: beim
    multiplikativen Zusammenfuehren ist eine Null nicht mehr zu heilen, und die
    andere Quelle haette nichts mehr zu sagen. Keine der beiden Quellen ist gut
    genug, um sich das zu erlauben.
    """
    total = sum(scores.values()) + epsilon * len(scores)
    return {role: (value + epsilon) / total for role, value in scores.items()}


def reliability(features: dict, config: RoleConfig | None = None) -> float:
    """Wie belastbar ist der Track als Grundlage einer Aussage?"""
    cfg = config or RoleConfig()
    detections = int(features.get("number_of_detections", 0))
    duration = float(features.get("duration", 0.0))
    return (
        _ramp(detections, cfg.min_detections, cfg.reliable_detections)
        * _ramp(duration, cfg.min_duration, cfg.reliable_duration)
    )


@dataclass
class RoleAssessment:
    """Das Ergebnis: Rolle, Score und alle Kandidaten."""

    role: str
    score: float
    candidates: dict
    motion: MotionEvidence
    visual: VisualEvidence | None
    reliability: float

    def to_dict(self) -> dict:
        out = {
            "role": self.role,
            "role_score": round(self.score, 3),
            "role_candidates": {k: round(v, 3) for k, v in self.candidates.items()},
            "reliability": round(self.reliability, 3),
            "motion_evidence": self.motion.to_dict(),
        }
        out["visual_evidence"] = self.visual.to_dict() if self.visual else None
        return out


def assess(
    features: dict,
    motion: MotionEvidence | None = None,
    visual: VisualEvidence | None = None,
    config: RoleConfig | None = None,
) -> RoleAssessment:
    """Fuehrt Bewegungs- und Bildevidenz zu einer Rolleneinschaetzung zusammen.

    Die Bewegung liefert eine Aufteilung zwischen *athlete* und *bystander*; die
    Masse von *bystander* verteilt sich zunaechst gleichmaessig auf
    ``official`` und ``spectator``, weil Bewegung die beiden nicht trennt. Erst
    das Bildmodell verschiebt sie.

    Zusammengefuehrt wird multiplikativ (log-linear) und anschliessend normiert.
    Zum Schluss wird der ganze Vektor mit der Verlaesslichkeit des Tracks
    skaliert -- was uebrig bleibt, ist ``unknown``.
    """
    cfg = config or RoleConfig()
    motion = motion if motion is not None else motion_evidence(features, cfg)

    prior = _smooth(
        {
            ATHLETE: max(motion.athlete, 0.0),
            OFFICIAL: max(motion.bystander / 2, 0.0),
            SPECTATOR: max(motion.bystander / 2, 0.0),
        },
        cfg.smoothing,
    )

    if visual is not None and visual.crops > 0 and visual.scores:
        seen = _smooth(
            {role: max(visual.scores.get(role, 0.0), 0.0) for role in ROLES},
            cfg.smoothing,
        )
        fused = {
            role: (prior[role] ** cfg.motion_weight)
            * (seen[role] ** cfg.visual_weight)
            for role in ROLES
        }
        evidence_strength = max(
            motion.strength, 0.5 * motion.strength + 0.5 * visual.strength
        )

        # Widersprechen sich die beiden Quellen, ist das Ergebnis weniger wert,
        # nicht mehr. Ein multiplikativer Zusammenschluss allein wuerde still
        # der extremeren Seite folgen: "bewegt sich wie ein Sportler, sieht aus
        # wie ein Zuschauer" wuerde zu einer sicheren Aussage. Das Mass ist der
        # Bhattacharyya-Koeffizient -- 1 bei Einigkeit, nahe 0 bei
        # entgegengesetzten Verteilungen.
        overlap = sum(math.sqrt(prior[role] * seen[role]) for role in ROLES)
        agreement = cfg.disagreement_floor + (1.0 - cfg.disagreement_floor) * _ramp(
            overlap, cfg.agreement_low, cfg.agreement_high
        )
        # Nur eine *belastbare* Bildaussage darf der Bewegung widersprechen.
        # Eine unentschiedene Verteilung ist kein Widerspruch, sondern schlicht
        # keine Information -- sie darf das Ergebnis nicht abwerten.
        evidence_strength *= 1.0 - (1.0 - agreement) * visual.strength
    else:
        fused = dict(prior)
        evidence_strength = motion.strength

    total = sum(fused.values())
    fused = {role: value / total for role, value in fused.items()}

    trust = reliability(features, cfg) * max(evidence_strength, 0.0)
    candidates = {role: value * trust for role, value in fused.items()}
    candidates[UNKNOWN] = max(0.0, 1.0 - trust)

    ranked = sorted(ROLES, key=lambda r: candidates[r], reverse=True)
    best, runner_up = ranked[0], ranked[1]

    # Der Vorsprung muss doppelt reichen: vor der zweitbesten Rolle **und** vor
    # "weiss nicht". Wer seine beste Vermutung nur knapp ueber das Eingestaendnis
    # der Unsicherheit hebt, hat keine Vermutung, sondern Unsicherheit.
    margin = min(
        candidates[best] - candidates[runner_up],
        candidates[best] - candidates[UNKNOWN],
    )

    if candidates[best] < cfg.min_role_score or margin < cfg.min_margin:
        role, score = UNKNOWN, candidates[UNKNOWN]
    else:
        role, score = best, candidates[best]

    return RoleAssessment(
        role=role,
        score=score,
        candidates=candidates,
        motion=motion,
        visual=visual,
        reliability=trust,
    )
