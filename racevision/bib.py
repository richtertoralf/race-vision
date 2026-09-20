"""M3a: Welche Athlete-Tracks taugen ueberhaupt fuer eine Startnummer?

Dieses Modul liest **keine** Startnummer. Es beantwortet die Frage davor:

    Ist die Person im Originalbild gross und vollstaendig genug, dass ein
    Startnummernversuch ueberhaupt sinnvoll waere -- und welche Bilder des
    Tracks sind dafuer die besten?

Das ist bewusst eine eigene Stufe. Die Erkennung sagt "da ist eine Person",
der Track sagt "sie ist gelaufen", die Rolle sagt "wahrscheinlich Sportler".
Keine dieser Aussagen sagt etwas darueber, ob auf dem Bild ueberhaupt genug
Pixel liegen, um eine Nummer zu lesen. ``bib_eligible`` sagt genau das und
nichts anderes.

Zwei Groessenmasse, nicht eins
------------------------------

``person_height_px``
    Die Boxhoehe im **Originalbild**. Das ist das Mass, das ueber die
    Lesbarkeit entscheidet: eine Startnummer ist ein Bildausschnitt von
    vielleicht einem Fuenftel der Koerperhoehe, und darauf muessen Ziffern
    erkennbar sein.

``person_height_ratio``
    Dieselbe Hoehe geteilt durch die Bildhoehe der Quelle. Das ist das Mass,
    das ueber Aufloesungen hinweg vergleichbar bleibt: 200 px sind in 720p
    eine nahe Person und in 4K eine ferne.

Beide werden gebraucht. Allein der Pixelwert wuerde 1080p-Material besser
aussehen lassen, obwohl dieselbe Person gleich weit weg ist; allein das
Verhaeltnis wuerde behaupten, eine 4K-Aufnahme sei so lesbar wie eine
720p-Aufnahme derselben Szene. Die Schwellen dieses Moduls sind deshalb
**keine gemessenen Wahrheiten**, sondern Stellschrauben in :class:`BibConfig`,
die am realen Material erst noch bestimmt werden muessen.

Originalframe, nicht Detektorbild
---------------------------------

Der Detektor rechnet auf 640x640. Die Boxen kommen aus
``detection.py`` aber bereits auf die Originalgroesse zurueckgerechnet
(``_postprocess`` skaliert mit ``width``/``height`` des Eingangsbildes).
Ein Crop aus dem Originalframe ist damit ein reiner Bildausschnitt -- er
durchlaeuft keine Skalierung. Dieses Modul skaliert **nie**.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .roles import ATHLETE

# Analysebins fuer die Groessenverteilung. Ausdruecklich nur zum Hinsehen:
# hier steht keine Entscheidungsschwelle, sondern eine Einteilung, die die
# Verteilung sichtbar macht.
SIZE_BINS: tuple[tuple[float, float, str], ...] = (
    (0.00, 0.05, "<5%"),
    (0.05, 0.10, "5-10%"),
    (0.10, 0.20, "10-20%"),
    (0.20, 0.30, "20-30%"),
    (0.30, 0.50, "30-50%"),
    (0.50, math.inf, ">50%"),
)

BIN_NAMES: tuple[str, ...] = tuple(name for _, _, name in SIZE_BINS)

# Woher ein Track in der Auswertung kommt. Die beiden Gruppen werden nie in
# einer Kennzahl vermischt: nur die erste ist menschlich bestaetigt.
REFERENCE = "human_ground_truth"
EXPLORATION = "automatic_athlete"


def size_bin(ratio: float) -> str:
    """Ordnet ein Hoehenverhaeltnis einem Analysebin zu."""
    for low, high, name in SIZE_BINS:
        if low <= ratio < high:
            return name
    return SIZE_BINS[-1][2]


def _ramp(value: float, low: float, high: float) -> float:
    """Weiche Schwelle: 0 unterhalb ``low``, 1 oberhalb ``high``.

    Dieselbe Form wie in ``roles.py`` -- absichtlich, damit im Projekt nur
    eine Art von Schwelle vorkommt.
    """
    if high <= low:
        return 1.0 if value >= high else 0.0
    return max(0.0, min(1.0, (value - low) / (high - low)))


@dataclass(frozen=True)
class BibConfig:
    """Stellschrauben der BIB-Eignung.

    **Keiner dieser Werte ist gemessen.** Es sind Startwerte, mit denen sich
    am vorhandenen Material eine Verteilung erzeugen laesst. Die Auswertung
    entscheidet spaeter, welche davon bleiben.
    """

    # -- Eignung eines einzelnen Bildes --------------------------------------
    min_height_ratio: float = 0.18   # Boxhoehe / Bildhoehe der Quelle
    min_height_px: float = 120.0     # Boxhoehe im Originalbild
    min_width_px: float = 40.0
    min_aspect: float = 1.2          # Hoehe/Breite; darunter ist es kein Mensch
    max_aspect: float = 6.0
    min_confidence: float = 0.35

    # Ein Rand ist nicht wie der andere. Seitlich abgeschnitten heisst: der
    # Oberkoerper fehlt teilweise, und genau dort sitzt die Nummer. Oben fehlt
    # der Kopf, unten die Beine -- beides stoert eine Brustnummer kaum. Am
    # unteren Rand ist der Kontakt bei nahen Personen sogar der Normalfall.
    edge_margin_px: float = 6.0
    reject_side_edge: bool = True
    side_edge_penalty: float = 0.50   # greift nur, wenn nicht ausgeschlossen wird
    top_edge_penalty: float = 0.30
    bottom_edge_penalty: float = 0.10

    # -- Bewertung -----------------------------------------------------------
    score_target_height_px: float = 400.0  # ab hier bringt mehr Groesse nichts
    sharpness_floor: float = 0.50    # so viel bleibt dem unschaerfsten Bild
    confidence_low: float = 0.35
    confidence_high: float = 0.85

    # -- Auswahl -------------------------------------------------------------
    candidates_per_track: int = 4
    shortlist_factor: int = 3        # so viel mehr wird zum Ansehen dekodiert
    shortlist_max: int = 15
    min_spacing: float = 0.40        # Sekunden zwischen zwei Kandidaten

    # Untersuchungsbetrieb: statt einer zeitlichen Verteilung je
    # Groessenbereich ein Bild. Damit entsteht zu **derselben Person** eine
    # Leiter von klein nach gross -- das Material fuer die Frage, ab wann eine
    # Startnummer ueberhaupt zu entziffern ist. Fuer den Regelbetrieb ist das
    # nichts: dort will man verschiedene Momente, nicht verschiedene Groessen.
    ladder: bool = False

    # -- Crop ----------------------------------------------------------------
    margin: float = 0.08             # Kontext um die Box, Anteil der Boxgroesse

    # -- Welche Tracks ueberhaupt betrachtet werden ---------------------------
    #
    # ``roles`` und ``confirmed_only`` sind der **Produktionspfad**:
    #
    #     confirmed track -> automatische Athlete-Einstufung -> BIB-Eignung
    #
    # Mehr braucht ein Lauf nicht. Im Livebetrieb gibt es keinen Menschen, der
    # Tracks bestaetigt, also darf hier nichts von einem menschlichen Urteil
    # abhaengen. Ohne Ground-Truth-Datei laeuft genau dieser Pfad.
    #
    # ``roles`` leer heisst **alle Rollen**, nicht keine. Wer den
    # Produktionspfad ganz abschalten will -- etwa um nur die Referenzgruppe
    # anzusehen -- setzt ``production = False``. Die beiden ueber dasselbe
    # Feld auszudruecken hat schon einmal eine Groessenleiter mit 346 statt
    # 85 Tracks erzeugt.
    production: bool = True
    roles: tuple[str, ...] = (ATHLETE,)
    confirmed_only: bool = True
    min_usable_frames: int = 1

    # -- Evaluationsschicht ---------------------------------------------------
    #
    # Liegen menschliche Label vor, kommen sie **daneben**, nicht dazwischen:
    #
    # * ``reference_roles`` -- wen der Mensch bestaetigt hat. Solche Tracks
    #   kommen in die Referenzgruppe, auch wenn die Heuristik sie verfehlt
    #   haette. Das ist Evaluationsmaterial, kein Produktionsverhalten.
    # * ``exclude_human_roles`` -- wen der Mensch verworfen hat. ``unclear``
    #   ist dabei weder ein Ja noch ein Nein und darf in keine Quote eingehen.
    #
    # ``evaluation`` schaltet die Schicht ein. Ist sie aus, sind alle
    # Track-Profile menschlich unbewertet, und der Verlauf ist derselbe wie
    # ohne Datei.
    evaluation: bool = False
    reference_roles: tuple[str, ...] = ("athlete",)
    exclude_human_roles: tuple[str, ...] = ("not_athlete", "unclear")


@dataclass(frozen=True)
class Geometry:
    """Was die Box eines Bildes ueber die Person sagt.

    Alles hier ist reine Geometrie im Originalbild -- kein Pixel wird
    angefasst.
    """

    height_px: float
    width_px: float
    height_ratio: float
    width_ratio: float
    aspect: float
    touches_left: bool
    touches_right: bool
    touches_top: bool
    touches_bottom: bool

    @property
    def touches_side(self) -> bool:
        return self.touches_left or self.touches_right

    def edge_factor(self, config: BibConfig) -> float:
        """Faktor zwischen 0 und 1: wie sehr der Bildrand den Crop entwertet."""
        penalty = 0.0
        if self.touches_top:
            penalty += config.top_edge_penalty
        if self.touches_bottom:
            penalty += config.bottom_edge_penalty
        if self.touches_side:
            penalty += config.side_edge_penalty
        return max(0.0, 1.0 - penalty)

    def to_dict(self) -> dict:
        return {
            "person_height_px": round(self.height_px, 1),
            "person_width_px": round(self.width_px, 1),
            "person_height_ratio": round(self.height_ratio, 4),
            "person_width_ratio": round(self.width_ratio, 4),
            "aspect": round(self.aspect, 2),
            "size_bin": size_bin(self.height_ratio),
            "edges": "".join(
                letter
                for letter, hit in (
                    ("L", self.touches_left),
                    ("R", self.touches_right),
                    ("T", self.touches_top),
                    ("B", self.touches_bottom),
                )
                if hit
            ),
        }


def geometry(
    bbox, frame_width: int, frame_height: int, config: BibConfig | None = None
) -> Geometry:
    """Rechnet eine Box des Originalbildes in Groessen- und Randmasse um."""
    cfg = config or BibConfig()
    x1, y1, x2, y2 = (float(v) for v in bbox)
    height_px = max(0.0, y2 - y1)
    width_px = max(0.0, x2 - x1)
    margin = cfg.edge_margin_px
    return Geometry(
        height_px=height_px,
        width_px=width_px,
        height_ratio=height_px / max(1.0, float(frame_height)),
        width_ratio=width_px / max(1.0, float(frame_width)),
        aspect=height_px / width_px if width_px > 1e-6 else 0.0,
        touches_left=x1 <= margin,
        touches_right=x2 >= frame_width - margin,
        touches_top=y1 <= margin,
        touches_bottom=y2 >= frame_height - margin,
    )


def frame_verdict(
    geo: Geometry, confidence: float, config: BibConfig | None = None
) -> tuple[bool, str]:
    """Taugt dieses eine Bild als BIB-Kandidat? Mit Begruendung.

    Die Begruendung ist der erste ausschlaggebende Grund, nicht eine Liste.
    Fuer die Auswertung zaehlt, *woran* die meisten Bilder scheitern.
    """
    cfg = config or BibConfig()
    if geo.height_ratio < cfg.min_height_ratio:
        return False, "zu klein im Bild"
    if geo.height_px < cfg.min_height_px:
        return False, "zu wenige Pixel"
    if geo.width_px < cfg.min_width_px:
        return False, "zu schmal"
    if cfg.reject_side_edge and geo.touches_side:
        return False, "seitlich angeschnitten"
    if not (cfg.min_aspect <= geo.aspect <= cfg.max_aspect):
        return False, "unplausibles Seitenverhaeltnis"
    if confidence < cfg.min_confidence:
        return False, "Detection zu unsicher"
    return True, "geeignet"


def size_factor(geo: Geometry, config: BibConfig | None = None) -> float:
    """Wie viel Groesse das Bild mitbringt -- der eine Teil der Bewertung."""
    cfg = config or BibConfig()
    return _ramp(geo.height_px, cfg.min_height_px, cfg.score_target_height_px)


def quality_factor(
    geo: Geometry, confidence: float, config: BibConfig | None = None
) -> float:
    """Alles ausser der Groesse: Sicherheit, Form, Bildrand.

    Getrennt von der Groesse, weil beide Teile verschiedene Fragen
    beantworten. Fuer den Regelbetrieb zaehlt beides zusammen -- gross **und**
    sauber. Fuer die Groessenleiter zaehlt nur dieser Teil: innerhalb eines
    Groessenbereichs soll das sauberste Bild gewinnen und nicht schon wieder
    das groesste, sonst sitzt jede Sprosse am oberen Rand ihres Bereichs und
    die Leiter hat keine Stufen.
    """
    cfg = config or BibConfig()
    conf = _ramp(confidence, cfg.confidence_low, cfg.confidence_high)
    # Eine schlanke, aufrechte Box ist eine ganze Person. Sehr breite Boxen
    # sind meist zwei Personen in einer Box oder eine falsche Zusammenfassung.
    shape = _ramp(geo.aspect, 1.0, 1.8) * (1.0 - _ramp(geo.aspect, 4.0, 6.0))
    return (0.35 + 0.65 * conf) * (0.4 + 0.6 * shape) * geo.edge_factor(cfg)


def geometry_score(
    geo: Geometry, confidence: float, config: BibConfig | None = None
) -> float:
    """Bewertet ein Bild allein aus Box und Confidence, ohne die Pixel.

    Damit wird vorausgewaehlt, welche Originalframes ueberhaupt dekodiert
    werden. Die Schaerfe kommt erst danach dazu -- sie braucht das Bild.
    """
    cfg = config or BibConfig()
    return size_factor(geo, cfg) * quality_factor(geo, confidence, cfg)


def sharpness_factor(
    value: float, reference: float, config: BibConfig | None = None
) -> float:
    """Wie scharf ein Bild im Vergleich zum **besten Bild desselben Tracks** ist.

    Bewusst relativ und nicht gegen einen festen Wert. Die Varianz des
    Laplace-Operators haengt nicht nur von der Schaerfe ab, sondern auch von
    Ausschnittgroesse und Bildinhalt: ein grosser Ausschnitt mit unruhigem
    Hintergrund kommt auf hoehere Werte als ein kleiner vor glattem Asphalt.
    Ein absoluter Schwellenwert waere deshalb auf anderem Material falsch.

    Innerhalb eines Tracks ist der Vergleich dagegen fair -- dieselbe Person,
    dieselbe Kamera, aehnlicher Hintergrund. Und mehr wird hier auch nicht
    gebraucht: die Schaerfe soll unter mehreren brauchbaren Bildern das beste
    heraussuchen, nicht ueber die Eignung entscheiden. Bewegungsunschaerfe ist
    bei Sportlern die Regel; sie darf ein Bild abwerten, aber nicht
    ausschliessen. Deshalb der Boden bei ``sharpness_floor``.
    """
    cfg = config or BibConfig()
    root = math.sqrt(max(0.0, float(value)))
    best = math.sqrt(max(1e-9, float(reference)))
    return cfg.sharpness_floor + (1.0 - cfg.sharpness_floor) * min(1.0, root / best)


@dataclass
class FrameCandidate:
    """Ein einzelnes Bild eines Tracks als moeglicher BIB-Kandidat."""

    track_id: int
    timestamp: float
    frame: int
    bbox: tuple[float, float, float, float]
    confidence: float
    geometry: Geometry
    geometry_score: float
    quality_score: float = 0.0
    sharpness: float = 0.0
    score: float = 0.0
    crop_path: str | None = None
    crop_size: tuple[int, int] | None = None
    # Bewertung ohne Groesseneinfluss, erst nach ``finalize`` gesetzt.
    sharp_quality: float = 0.0

    def finalize(self, sharpness_reference: float, config: BibConfig | None = None) -> None:
        """Rechnet die Schaerfe in die Bewertung ein.

        ``sharpness_reference`` ist der beste Schaerfewert desselben Tracks.
        """
        sharp = sharpness_factor(self.sharpness, sharpness_reference, config)
        self.score = self.geometry_score * sharp
        self.sharp_quality = self.quality_score * sharp

    def to_dict(self) -> dict:
        out = {
            "timestamp": round(self.timestamp, 3),
            "frame": self.frame,
            "bbox": [round(float(v), 1) for v in self.bbox],
            "confidence": round(self.confidence, 4),
            "sharpness": round(self.sharpness, 1),
            "score": round(self.score, 4),
        }
        out.update(self.geometry.to_dict())
        if self.crop_path:
            out["crop"] = self.crop_path
        if self.crop_size:
            out["crop_size"] = list(self.crop_size)
        return out


@dataclass
class TrackProfile:
    """Was ein ganzer Track ueber seine BIB-Tauglichkeit sagt."""

    track_id: int
    state: str
    role: str
    role_score: float
    human_role: str | None
    # Haette der Produktionspfad diesen Track ausgewaehlt? Bestimmt sich
    # ausschliesslich aus Lebenszyklus und automatischer Rolle -- ohne jedes
    # menschliche Urteil. Genau daran laesst sich spaeter messen, was die
    # Heuristik verfehlt.
    production_selected: bool
    selection_source: str | None
    first_seen: float
    last_seen: float
    duration: float
    detections: int

    max_height_px: float = 0.0
    max_height_ratio: float = 0.0
    median_height_ratio: float = 0.0
    bin_counts: dict[str, int] = field(default_factory=dict)
    # Wann ein Groessenbereich zum ersten Mal erreicht wird -- absolut und
    # relativ zum Trackbeginn. Genau das sagt, wie viel Zeit fuer einen
    # Leseversuch bleibt.
    bin_first_reached: dict[str, float] = field(default_factory=dict)

    usable_frames: int = 0
    usable_first: float | None = None
    usable_last: float | None = None
    reject_reasons: dict[str, int] = field(default_factory=dict)

    bib_eligible: bool = False
    reason: str = ""
    candidates: list[FrameCandidate] = field(default_factory=list)

    @property
    def usable_span(self) -> float:
        if self.usable_first is None or self.usable_last is None:
            return 0.0
        return self.usable_last - self.usable_first

    def to_dict(self) -> dict:
        return {
            "track_id": self.track_id,
            "state": self.state,
            # Automatische Einschaetzung und menschliches Urteil stehen
            # nebeneinander und werden nie ineinander umgerechnet.
            "role": self.role,
            "role_score": round(self.role_score, 3),
            "human_role": self.human_role,
            "human_reviewed": self.human_role is not None,
            "production_selected": self.production_selected,
            "selection_source": self.selection_source,
            "first_seen": round(self.first_seen, 3),
            "last_seen": round(self.last_seen, 3),
            "duration": round(self.duration, 3),
            "number_of_detections": self.detections,

            "max_person_height_px": round(self.max_height_px, 1),
            "max_person_height_ratio": round(self.max_height_ratio, 4),
            "median_person_height_ratio": round(self.median_height_ratio, 4),
            "max_size_bin": size_bin(self.max_height_ratio),
            "size_bins": dict(self.bin_counts),
            "size_bin_first_reached": {
                name: round(value, 3) for name, value in self.bin_first_reached.items()
            },
            "size_bin_first_reached_after": {
                name: round(value - self.first_seen, 3)
                for name, value in self.bin_first_reached.items()
            },

            "usable_frames": self.usable_frames,
            "usable_first": (
                round(self.usable_first, 3) if self.usable_first is not None else None
            ),
            "usable_last": (
                round(self.usable_last, 3) if self.usable_last is not None else None
            ),
            "usable_span": round(self.usable_span, 3),
            "reject_reasons": dict(self.reject_reasons),

            "bib_eligible": self.bib_eligible,
            "bib_reason": self.reason,
            "candidates": [c.to_dict() for c in self.candidates],
        }


def profile_track(
    track_id: int,
    observations: list[dict],
    summary: dict | None,
    frame_width: int,
    frame_height: int,
    config: BibConfig | None = None,
    human_role: str | None = None,
) -> TrackProfile:
    """Baut das Groessenprofil eines Tracks aus seinen Beobachtungen.

    ``observations`` sind die Zeilen der M2.1-Beobachtungsdatei dieses Tracks,
    zeitlich sortiert. Sie werden nur gelesen.

    ``human_role`` ist das menschliche Urteil aus M2.2, falls dieser Track
    gesichtet wurde. ``None`` heisst **nicht bewertet** -- und das ist
    ausdruecklich keine Aussage darueber, dass die Person kein Sportler sei.
    """
    cfg = config or BibConfig()
    summary = summary or {}
    times = [float(o["timestamp"]) for o in observations]

    profile = TrackProfile(
        track_id=track_id,
        state=str(summary.get("state") or (observations[-1]["state"] if observations else "?")),
        role=str(summary.get("role", "unknown")),
        role_score=float(summary.get("role_score", 0.0)),
        human_role=human_role,
        production_selected=False,   # gleich unten gesetzt
        selection_source=None,
        first_seen=times[0] if times else 0.0,
        last_seen=times[-1] if times else 0.0,
        duration=(times[-1] - times[0]) if times else 0.0,
        detections=len(observations),
    )
    profile.production_selected = production_selects(profile, cfg)
    profile.selection_source = selection_source(profile, cfg)
    if not observations:
        profile.reason = "keine Beobachtungen"
        return profile

    ratios: list[float] = []
    usable: list[FrameCandidate] = []
    for obs in observations:
        geo = geometry(obs["bbox"], frame_width, frame_height, cfg)
        ratios.append(geo.height_ratio)

        name = size_bin(geo.height_ratio)
        profile.bin_counts[name] = profile.bin_counts.get(name, 0) + 1
        stamp = float(obs["timestamp"])
        if name not in profile.bin_first_reached:
            profile.bin_first_reached[name] = stamp

        if geo.height_px > profile.max_height_px:
            profile.max_height_px = geo.height_px
            profile.max_height_ratio = geo.height_ratio

        confidence = float(obs.get("confidence", 0.0))
        ok, why = frame_verdict(geo, confidence, cfg)
        if not ok:
            profile.reject_reasons[why] = profile.reject_reasons.get(why, 0) + 1
            continue
        usable.append(
            FrameCandidate(
                track_id=track_id,
                timestamp=stamp,
                frame=int(obs.get("frame", -1)),
                bbox=tuple(float(v) for v in obs["bbox"]),
                confidence=confidence,
                geometry=geo,
                geometry_score=geometry_score(geo, confidence, cfg),
                quality_score=quality_factor(geo, confidence, cfg),
            )
        )

    profile.median_height_ratio = float(np.median(ratios))
    profile.usable_frames = len(usable)
    if usable:
        profile.usable_first = usable[0].timestamp
        profile.usable_last = usable[-1].timestamp

    profile.bib_eligible, profile.reason = _track_verdict(profile, cfg)
    profile.candidates = shortlist(usable, cfg) if profile.bib_eligible else []
    return profile


def production_selects(profile: TrackProfile, config: BibConfig | None = None) -> bool:
    """Waehlt der **Produktionspfad** diesen Track aus?

    Lebenszyklus und automatische Rolle, sonst nichts. Kein Blick auf ein
    menschliches Urteil -- im Livebetrieb gibt es keines.
    """
    cfg = config or BibConfig()
    if not cfg.production:
        return False
    if cfg.confirmed_only and profile.state != "confirmed":
        return False
    return not cfg.roles or profile.role in cfg.roles


def selection_source(
    profile: TrackProfile, config: BibConfig | None = None
) -> str | None:
    """In welcher Gruppe dieser Track ausgewertet wird -- oder in keiner.

    Die beiden Gruppen werden nie vermischt: ``human_ground_truth`` ist
    menschlich bestaetigt, ``automatic_athlete`` nur automatisch erkannt und
    ungesichtet. Eine gemeinsame Quote ueber beide waere eine Behauptung ueber
    Tracks, die niemand angesehen hat.
    """
    cfg = config or BibConfig()
    if cfg.evaluation:
        if profile.human_role in cfg.exclude_human_roles:
            # Der Mensch hat widersprochen. Das sticht die Heuristik, auch
            # wenn sie 'athlete' gesagt hat.
            return None
        if profile.human_role in cfg.reference_roles:
            return REFERENCE
    if profile.production_selected:
        return EXPLORATION if profile.human_role is None else REFERENCE
    return None


def _track_verdict(profile: TrackProfile, cfg: BibConfig) -> tuple[bool, str]:
    """Die Entscheidung ``bib_eligible`` -- und warum.

    Die Reihenfolge ist die der Aussagekraft: erst wer der Track ist, dann wie
    gross er wurde. So sagt der Grund etwas, statt nur "nein".
    """
    if cfg.evaluation and profile.human_role in cfg.exclude_human_roles:
        return False, f"menschlich '{profile.human_role}'"
    if cfg.confirmed_only and profile.state != "confirmed":
        return False, "Track nicht bestaetigt"
    if profile.selection_source is None:
        return False, f"Rolle '{profile.role}' nicht betrachtet"
    if profile.usable_frames < cfg.min_usable_frames:
        worst = max(profile.reject_reasons.items(), key=lambda kv: kv[1], default=("", 0))
        return False, f"kein brauchbares Bild ({worst[0]})" if worst[1] else "kein brauchbares Bild"
    return True, "geeignet"


def shortlist(
    usable: list[FrameCandidate], config: BibConfig | None = None
) -> list[FrameCandidate]:
    """Waehlt die Bilder vor, die dafuer dekodiert werden sollen.

    Nur aus den *brauchbaren* Bildern, nicht aus dem ganzen Track: die Zeit,
    in der die Person gross genug war, ist das Fenster, das zaehlt. Eine
    Gleichverteilung ueber die ganze Trackdauer wuerde zwei von vier Plaetzen
    an Bilder verschenken, auf denen die Person noch 40 Pixel hoch war.
    """
    cfg = config or BibConfig()
    if not usable:
        return []
    if cfg.ladder:
        return _best_per_bin(usable, per_bin=3)
    want = max(1, cfg.candidates_per_track * max(1, cfg.shortlist_factor))
    want = min(want, cfg.shortlist_max)
    return _spread(usable, want, cfg.min_spacing)


def select_candidates(
    candidates: list[FrameCandidate], config: BibConfig | None = None
) -> list[FrameCandidate]:
    """Die endgueltige Auswahl, nachdem die Schaerfe bekannt ist."""
    cfg = config or BibConfig()
    if not candidates:
        return []
    reference = max(c.sharpness for c in candidates)
    for candidate in candidates:
        candidate.finalize(reference, cfg)
    if cfg.ladder:
        return _best_per_bin(candidates, per_bin=1, final=True)
    return _spread(candidates, max(1, cfg.candidates_per_track), cfg.min_spacing, final=True)


def _best_per_bin(
    items: list[FrameCandidate], per_bin: int, final: bool = False
) -> list[FrameCandidate]:
    """Je Groessenbereich die besten ``per_bin`` Bilder, klein zuerst.

    Die Leiter zeigt dieselbe Person mehrfach -- einmal weit weg, einmal nah.
    Genau daran laesst sich ablesen, wo die Lesbarkeit kippt, ohne dass zwei
    verschiedene Personen, zwei Trikots und zwei Nummerngroessen die Frage
    verwaschen.
    """
    key = (lambda c: c.sharp_quality) if final else (lambda c: c.quality_score)
    buckets: dict[str, list[FrameCandidate]] = {}
    for item in items:
        buckets.setdefault(size_bin(item.geometry.height_ratio), []).append(item)
    order = {name: index for index, name in enumerate(BIN_NAMES)}
    chosen: list[FrameCandidate] = []
    for name, group in buckets.items():
        chosen.extend(sorted(group, key=key, reverse=True)[:per_bin])
    chosen.sort(key=lambda c: (order[size_bin(c.geometry.height_ratio)], c.timestamp))
    return chosen


def _spread(
    items: list[FrameCandidate], count: int, min_spacing: float, final: bool = False
) -> list[FrameCandidate]:
    """Nimmt ``count`` moeglichst gute Bilder, die zeitlich auseinanderliegen.

    Das Zeitfenster wird in ``count`` gleich lange Abschnitte geteilt, aus
    jedem kommt das beste Bild. Bleiben Plaetze frei, weil ein Abschnitt leer
    war, werden sie nach Bewertung aufgefuellt -- aber nur mit Bildern, die
    weit genug von den schon gewaehlten entfernt sind. Sonst stehen am Ende
    fuenf fast gleiche Bilder aus derselben halben Sekunde nebeneinander.
    """
    if not items:
        return []
    key = (lambda c: c.score) if final else (lambda c: c.geometry_score)
    if len(items) <= count:
        return sorted(items, key=lambda c: c.timestamp)

    first, last = items[0].timestamp, items[-1].timestamp
    span = max(1e-6, last - first)

    buckets: dict[int, FrameCandidate] = {}
    for item in items:
        slot = min(count - 1, int((item.timestamp - first) / span * count))
        best = buckets.get(slot)
        if best is None or key(item) > key(best):
            buckets[slot] = item

    chosen = sorted(buckets.values(), key=lambda c: c.timestamp)
    if len(chosen) < count:
        rest = sorted(
            (c for c in items if c not in chosen), key=key, reverse=True
        )
        for item in rest:
            if len(chosen) >= count:
                break
            if all(abs(item.timestamp - c.timestamp) >= min_spacing for c in chosen):
                chosen.append(item)
                chosen.sort(key=lambda c: c.timestamp)
    return chosen


def crop_box(
    bbox, frame_width: int, frame_height: int, config: BibConfig | None = None
) -> tuple[int, int, int, int] | None:
    """Der Ausschnitt, der aus dem Originalframe geschnitten wird.

    Die Box plus etwas Kontext, auf ganze Pixel gerundet und auf das Bild
    begrenzt. **Nicht** quadratisch und **nicht** skaliert: anders als bei der
    Rollenklassifikation gibt es hier keinen Modelleingang, der eine feste
    Kantenlaenge verlangt. Was gebraucht wird, sind die Originalpixel.
    """
    cfg = config or BibConfig()
    x1, y1, x2, y2 = (float(v) for v in bbox)
    box_w, box_h = x2 - x1, y2 - y1
    if box_w <= 1 or box_h <= 1:
        return None
    pad_x, pad_y = box_w * cfg.margin, box_h * cfg.margin
    ix1 = int(max(0, math.floor(x1 - pad_x)))
    iy1 = int(max(0, math.floor(y1 - pad_y)))
    ix2 = int(min(frame_width, math.ceil(x2 + pad_x)))
    iy2 = int(min(frame_height, math.ceil(y2 + pad_y)))
    if ix2 - ix1 < 8 or iy2 - iy1 < 8:
        return None
    return ix1, iy1, ix2, iy2
