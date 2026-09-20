"""ByteTrack: Tracking durch Zuordnung *aller* Erkennungsboxen.

Der Kerngedanke von ByteTrack ist, schwache Erkennungen nicht einfach
wegzuwerfen. Die Zuordnung laeuft in zwei Stufen:

1. Zuerst werden die sicheren Erkennungen den vorhergesagten Tracks zugeordnet.
2. Erst danach bekommen die uebrig gebliebenen Tracks eine zweite Chance --
   diesmal gegen die unsicheren Erkennungen.

Damit ueberlebt ein Track eine kurze Verdeckung, bei der die Confidence
einbricht, ohne dass die schwachen Boxen neue Tracks erzeugen duerfen.

Nachgebaut nach ByteTrack (Zhang et al., 2021), MIT-Lizenz. Siehe
``THIRD_PARTY.md``.

**Zeitbasiert statt bildbasiert.** Jeder Aufruf von :meth:`ByteTracker.update`
bekommt den echten Zeitstempel der Beobachtung. Daraus folgt:

* die Kalman-Vorhersage rechnet mit dem tatsaechlichen Abstand ``dt``,
* die Lebensdauer eines verlorenen Tracks zaehlt Sekunden, nicht Bilder.

Der Bildzaehler bleibt erhalten, ist aber nur noch Buchhaltung fuer die
Fehlersuche. Kein Schwellenwert haengt mehr an ihm.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

import numpy as np

from .kalman import KalmanFilter
from .lifecycle import (
    ConfirmationConfig,
    ConfirmationEvidence,
    Lifecycle,
    confirmation_reason,
)
from .matching import iou_distance, linear_assignment


class TrackState(Enum):
    NEW = 0
    TRACKED = 1
    LOST = 2
    REMOVED = 3


class Track:
    """Eine ueber mehrere Bilder verfolgte Person."""

    shared_kalman = KalmanFilter()

    def __init__(self, tlbr: np.ndarray, score: float) -> None:
        self._tlwh = self._to_tlwh(np.asarray(tlbr, dtype=np.float32))
        self.score = float(score)

        self.track_id = 0
        self.state = TrackState.NEW
        self.is_activated = False

        self.mean: np.ndarray | None = None
        self.covariance: np.ndarray | None = None

        self.frame_id = 0
        self.start_frame = 0
        self.length = 0

        # Zeitachse: das ist ab M2 die massgebliche Groesse.
        self.first_seen = 0.0
        self.last_seen = 0.0

        # Lebenszyklus: ab M2.1 wird unterschieden, ob hinter der Spur
        # wirklich ein Mensch steht. Siehe lifecycle.py.
        self.lifecycle = Lifecycle.PROVISIONAL
        self.confirmed_at: float | None = None
        self.confirmed_by: str | None = None
        self.evidence = ConfirmationEvidence()

    # -- Formate --------------------------------------------------------------

    @staticmethod
    def _to_tlwh(tlbr: np.ndarray) -> np.ndarray:
        out = np.array(tlbr, dtype=np.float32).copy()
        out[2:] -= out[:2]
        return out

    @property
    def tlwh(self) -> np.ndarray:
        """Box als (links, oben, breite, hoehe)."""
        if self.mean is None:
            return self._tlwh.copy()
        out = self.mean[:4].copy()
        out[2] *= out[3]          # a * h -> Breite
        out[:2] -= out[2:] / 2    # Mittelpunkt -> linke obere Ecke
        return out

    @property
    def tlbr(self) -> np.ndarray:
        """Box als (x1, y1, x2, y2)."""
        out = self.tlwh
        out[2:] += out[:2]
        return out

    @staticmethod
    def _to_xyah(tlwh: np.ndarray) -> np.ndarray:
        out = np.asarray(tlwh, dtype=np.float32).copy()
        out[:2] += out[2:] / 2
        out[2] /= out[3]
        return out

    # -- Zeit -----------------------------------------------------------------

    @property
    def duration(self) -> float:
        """Zeit zwischen erster und letzter Zuordnung, in Sekunden."""
        return self.last_seen - self.first_seen

    def time_since_last_detection(self, now: float) -> float:
        return now - self.last_seen

    # -- Lebenszyklus ---------------------------------------------------------

    @property
    def is_confirmed(self) -> bool:
        return self.lifecycle is Lifecycle.CONFIRMED

    @property
    def lifecycle_name(self) -> str:
        """Der fachliche Zustand als Text -- ``state`` ist hier schon von
        ByteTracks eigenem Zustandsautomaten belegt."""
        return self.lifecycle.value

    def _note_detection(self, score: float, config: ConfirmationConfig) -> None:
        """Schreibt die Evidenz fort und prueft die Bestaetigung.

        Der Uebergang ist einseitig: ein bestaetigter Track wird nie wieder
        vorlaeufig. Eine Person, die kurz hinter einem Pfosten verschwindet,
        soll nicht ihren Stellenwert verlieren.
        """
        self.evidence.add(score, config.strong_confidence)
        # Gelegenheiten sind die Aktualisierungen seit dem ersten Auftreten --
        # keine Bilder als Schwellenwert, sondern Treffer je Versuch.
        self.evidence.opportunities = max(1, self.frame_id - self.start_frame + 1)
        self.evidence.duration = self.duration

        if self.is_confirmed:
            return
        reason = confirmation_reason(self.evidence, config)
        if reason:
            self.lifecycle = Lifecycle.CONFIRMED
            self.confirmed_at = self.last_seen
            self.confirmed_by = reason

    # -- Lebenszyklus ---------------------------------------------------------

    def predict(self, dt: float) -> None:
        mean = self.mean.copy()
        if self.state is not TrackState.TRACKED:
            mean[7] = 0  # verlorene Tracks wachsen nicht weiter
        self.mean, self.covariance = self.shared_kalman.predict(mean, self.covariance, dt)

    @classmethod
    def multi_predict(cls, tracks: list["Track"], dt: float) -> None:
        if not tracks:
            return
        means = np.asarray([t.mean.copy() for t in tracks])
        covs = np.asarray([t.covariance for t in tracks])
        for i, track in enumerate(tracks):
            if track.state is not TrackState.TRACKED:
                means[i][7] = 0
        means, covs = cls.shared_kalman.multi_predict(means, covs, dt)
        for track, mean, cov in zip(tracks, means, covs):
            track.mean, track.covariance = mean, cov

    def activate(
        self,
        frame_id: int,
        timestamp: float,
        track_id: int,
        config: ConfirmationConfig | None = None,
    ) -> None:
        self.track_id = track_id
        self.mean, self.covariance = self.shared_kalman.initiate(self._to_xyah(self._tlwh))
        self.length = 0
        self.state = TrackState.TRACKED
        # Ein Track im allerersten Bild gilt sofort als bestaetigt, sonst
        # entstuende am Videoanfang eine unnoetige Luecke.
        self.is_activated = frame_id == 1
        self.frame_id = frame_id
        self.start_frame = frame_id
        self.first_seen = timestamp
        self.last_seen = timestamp
        self._note_detection(self.score, config or ConfirmationConfig())

    def reactivate(
        self,
        detection: "Track",
        frame_id: int,
        timestamp: float,
        track_id: int | None = None,
        config: ConfirmationConfig | None = None,
    ) -> None:
        self.mean, self.covariance = self.shared_kalman.update(
            self.mean, self.covariance, self._to_xyah(detection.tlwh)
        )
        self.length = 0
        self.state = TrackState.TRACKED
        self.is_activated = True
        self.frame_id = frame_id
        self.last_seen = timestamp
        self.score = detection.score
        if track_id is not None:
            self.track_id = track_id
        self._note_detection(self.score, config or ConfirmationConfig())

    def update(
        self,
        detection: "Track",
        frame_id: int,
        timestamp: float,
        config: ConfirmationConfig | None = None,
    ) -> None:
        self.frame_id = frame_id
        self.last_seen = timestamp
        self.length += 1
        self.mean, self.covariance = self.shared_kalman.update(
            self.mean, self.covariance, self._to_xyah(detection.tlwh)
        )
        self.state = TrackState.TRACKED
        self.is_activated = True
        self.score = detection.score
        self._note_detection(self.score, config or ConfirmationConfig())

    def mark_lost(self) -> None:
        self.state = TrackState.LOST

    def mark_removed(self) -> None:
        self.state = TrackState.REMOVED

    def __repr__(self) -> str:  # pragma: no cover - nur zur Fehlersuche
        return (
            f"Track(id={self.track_id}, {self.lifecycle.value}, "
            f"t={self.first_seen:.2f}-{self.last_seen:.2f}s)"
        )


def _join(a: list[Track], b: list[Track]) -> list[Track]:
    seen = {t.track_id for t in a}
    return a + [t for t in b if t.track_id not in seen]


def _subtract(a: list[Track], b: list[Track]) -> list[Track]:
    drop = {t.track_id for t in b}
    return [t for t in a if t.track_id not in drop]


def _remove_duplicates(
    a: list[Track], b: list[Track]
) -> tuple[list[Track], list[Track], list[Track]]:
    """Loest Tracks auf, die faktisch dieselbe Box verfolgen.

    Der juengere der beiden weicht, weil der aeltere die laengere Historie hat.
    Gemessen wird das Alter jetzt in Sekunden.

    Zurueck kommen beide bereinigten Listen und die aufgegebenen Tracks -- der
    Aufrufer soll sie abschliessen koennen und nicht stillschweigend verlieren.
    """
    if not a or not b:
        return a, b, []
    overlap = 1.0 - iou_distance(a, b)
    pairs = np.where(overlap > 0.85)
    drop_a, drop_b = set(), set()
    for i, j in zip(*pairs):
        if a[i].duration > b[j].duration:
            drop_b.add(j)
        else:
            drop_a.add(i)
    dropped = [a[i] for i in sorted(drop_a)] + [b[j] for j in sorted(drop_b)]
    return (
        [t for i, t in enumerate(a) if i not in drop_a],
        [t for j, t in enumerate(b) if j not in drop_b],
        dropped,
    )


@dataclass
class ByteTrackConfig:
    """Schwellenwerte des Trackers.

    Alle Zeitangaben sind Sekunden. Kein Schwellenwert zaehlt Bilder -- sonst
    haengt das Verhalten an der Analysefrequenz, und zwar unbemerkt: 30 Bilder
    sind bei 23 fps 1,3 s und bei 2,5 fps 12 s.
    """

    track_thresh: float = 0.5   # ab hier gilt eine Erkennung als sicher
    low_thresh: float = 0.1     # darunter wird eine Erkennung ganz verworfen
    new_track_thresh: float = 0.6  # ab hier darf ein neuer Track entstehen
    match_thresh: float = 0.8   # maximale IoU-Kosten in der ersten Stufe
    second_match_thresh: float = 0.5   # ... in der zweiten Stufe
    unconfirmed_match_thresh: float = 0.7  # ... fuer noch unbestaetigte Tracks
    track_buffer_seconds: float = 1.5  # so lange bleibt ein Track verloren
    min_box_area: float = 0.0   # kleinere Boxen werden nicht ausgegeben
    confirmation: ConfirmationConfig = field(default_factory=ConfirmationConfig)
    """Ab wann eine Spur als bestaetigte Beobachtung gilt; siehe lifecycle.py."""


class ByteTracker:
    """Verfolgt Erkennungen ueber aufeinanderfolgende Beobachtungszeitpunkte."""

    def __init__(self, config: ByteTrackConfig | None = None) -> None:
        self.config = config or ByteTrackConfig()
        self.frame_id = 0
        self._next_id = 0
        self.time = 0.0
        self._last_time: float | None = None

        self.tracked: list[Track] = []
        self.lost: list[Track] = []
        # Nur die Kennungen, nicht die Objekte: ueber eine Stunde Video waeren
        # das sonst zehntausende Tracks, die niemand mehr braucht.
        self.removed_ids: set[int] = set()
        # Die zuletzt endgueltig aufgegebenen Tracks -- der Aufrufer kann sie
        # abholen und abschliessen (Zusammenfassung, Rollenbewertung).
        self.finished: list[Track] = []
        # Groesster beobachteter Abstand zweier Aktualisierungen.
        self.max_gap = 0.0

    def _new_id(self) -> int:
        self._next_id += 1
        return self._next_id

    def update(
        self, boxes: np.ndarray, scores: np.ndarray, timestamp: float
    ) -> list[Track]:
        """Verarbeitet die Erkennungen eines Zeitpunkts.

        ``boxes`` hat die Form (N, 4) mit (x1, y1, x2, y2), ``scores`` die Form
        (N,). ``timestamp`` ist der echte Zeitstempel der Beobachtung in
        Sekunden. Zurueck kommen die zu diesem Zeitpunkt bestaetigten Tracks.
        """
        cfg = self.config
        self.frame_id += 1
        timestamp = float(timestamp)

        if self._last_time is None:
            dt = 0.0
        else:
            dt = timestamp - self._last_time
            if dt < 0:
                raise ValueError(
                    f"Zeitstempel laeuft rueckwaerts: {timestamp} nach {self._last_time}"
                )
            self.max_gap = max(self.max_gap, dt)
        self._last_time = timestamp
        self.time = timestamp

        # Zuerst aufraeumen, dann zuordnen. Ein Track, der zum Zeitpunkt
        # ``timestamp`` laenger als erlaubt ungesehen ist, ist zu diesem
        # Zeitpunkt vorbei -- er darf nicht noch eine Zuordnung bekommen. Das
        # ist der Unterschied zu einer bildzaehlenden Implementierung: dort
        # kommt die Pruefung zwangslaeufig jedes Bild dran, hier kann zwischen
        # zwei Aktualisierungen beliebig viel Zeit liegen.
        removed_now: list[Track] = []
        for track in self.tracked + self.lost:
            if track.time_since_last_detection(timestamp) > cfg.track_buffer_seconds:
                track.mark_removed()
                removed_now.append(track)
        if removed_now:
            self.removed_ids.update(t.track_id for t in removed_now)
            self.tracked = [t for t in self.tracked if t.state is not TrackState.REMOVED]
            self.lost = [t for t in self.lost if t.state is not TrackState.REMOVED]

        boxes = np.asarray(boxes, dtype=np.float32).reshape(-1, 4)
        scores = np.asarray(scores, dtype=np.float32).reshape(-1)

        high = scores >= cfg.track_thresh
        low = (scores >= cfg.low_thresh) & ~high

        det_high = [Track(b, s) for b, s in zip(boxes[high], scores[high])]
        det_low = [Track(b, s) for b, s in zip(boxes[low], scores[low])]

        unconfirmed = [t for t in self.tracked if not t.is_activated]
        tracked = [t for t in self.tracked if t.is_activated]

        # --- Stufe 1: sichere Erkennungen gegen Tracks und verlorene Tracks ---
        pool = _join(tracked, self.lost)
        Track.multi_predict(pool, dt)
        matches, u_track, u_det = linear_assignment(
            iou_distance(pool, det_high), cfg.match_thresh
        )

        activated: list[Track] = []
        refound: list[Track] = []
        for i, j in matches:
            track, det = pool[i], det_high[j]
            if track.state is TrackState.TRACKED:
                track.update(det, self.frame_id, timestamp, cfg.confirmation)
                activated.append(track)
            else:
                track.reactivate(det, self.frame_id, timestamp, config=cfg.confirmation)
                refound.append(track)

        # --- Stufe 2: uebrige Tracks gegen die unsicheren Erkennungen ---------
        remaining = [pool[i] for i in u_track if pool[i].state is TrackState.TRACKED]
        matches, u_remaining, _ = linear_assignment(
            iou_distance(remaining, det_low), cfg.second_match_thresh
        )
        for i, j in matches:
            remaining[i].update(det_low[j], self.frame_id, timestamp, cfg.confirmation)
            activated.append(remaining[i])

        lost_now: list[Track] = []
        for i in u_remaining:
            remaining[i].mark_lost()
            lost_now.append(remaining[i])

        # --- Noch unbestaetigte Tracks ----------------------------------------
        det_rest = [det_high[j] for j in u_det]
        matches, u_unconfirmed, u_det_rest = linear_assignment(
            iou_distance(unconfirmed, det_rest), cfg.unconfirmed_match_thresh
        )
        for i, j in matches:
            unconfirmed[i].update(det_rest[j], self.frame_id, timestamp, cfg.confirmation)
            activated.append(unconfirmed[i])

        for i in u_unconfirmed:
            unconfirmed[i].mark_removed()
            removed_now.append(unconfirmed[i])

        # --- Neue Tracks -------------------------------------------------------
        for j in u_det_rest:
            det = det_rest[j]
            if det.score < cfg.new_track_thresh:
                continue
            det.activate(self.frame_id, timestamp, self._new_id(), cfg.confirmation)
            activated.append(det)

        # --- Buchhaltung -------------------------------------------------------
        self.tracked = [t for t in self.tracked if t.state is TrackState.TRACKED]
        self.tracked = _join(self.tracked, activated)
        self.tracked = _join(self.tracked, refound)

        self.lost = _subtract(self.lost, self.tracked)
        self.lost.extend(lost_now)
        self.removed_ids.update(t.track_id for t in removed_now)
        self.lost = [t for t in self.lost if t.track_id not in self.removed_ids]
        self.tracked, self.lost, merged = _remove_duplicates(self.tracked, self.lost)
        for track in merged:
            track.mark_removed()
        self.removed_ids.update(t.track_id for t in merged)
        removed_now.extend(merged)

        # Nur wirklich vergebene Kennungen melden: unbestaetigte Tracks hatten
        # nie eine.
        self.finished = [t for t in removed_now if t.track_id > 0]

        result = [t for t in self.tracked if t.is_activated]
        if cfg.min_box_area > 0:
            result = [
                t for t in result
                if t.tlwh[2] * t.tlwh[3] >= cfg.min_box_area
            ]
        return result

    def close(self) -> list[Track]:
        """Beendet alle noch offenen Tracks und gibt sie zurueck."""
        open_tracks = [
            t for t in _join(self.tracked, self.lost)
            if t.track_id > 0 and t.track_id not in self.removed_ids
        ]
        for track in open_tracks:
            track.mark_removed()
            self.removed_ids.add(track.track_id)
        self.tracked, self.lost = [], []
        self.finished = open_tracks
        return open_tracks
