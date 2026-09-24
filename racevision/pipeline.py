"""Die Verarbeitungskette.

    Videodatei -> Decoder -> Detektor -> Duplikatunterdrueckung -> ByteTrack
        -> Tracks -> Zusammenfassung -> Rolleneinschaetzung

Dieses Modul verbindet die Stufen und kennt bewusst weder das Dateiformat noch
die Debugdarstellung. Es bekommt Bilder mit Medienzeit und deren Herkunft und gibt
Beobachtungen heraus. Eine andere Bildquelle -- etwa spaeter ein Netzwerkstream
-- braucht daher nur denselben Iterator zu liefern.

Im Offline-Runner wird ein Track **abgeschlossen**, sobald der Tracker ihn
aufgibt. Erst dann entsteht seine Zusammenfassung und laeuft die
Rolleneinschaetzung. ``assess_record`` selbst benoetigt diesen Abschluss nicht.
Das hat zwei Gruende: die Rolle folgt aus dem ganzen Lebenslauf, nicht aus einem
Bild, und die gesammelten Crops eines Tracks werden beim Abschliessen wieder
freigegeben. Timeline und Zusammenfassungen bleiben fuer die Offline-Ausgabe
im Speicher; dies ist noch kein begrenzter Live-Puffer.

Seit M2.1 hat jeder Track zusaetzlich einen Lebenszyklus. Das hat hier zwei
Folgen:

* Ausschnitte fuer das Bildmodell werden nur fuer technisch bestaetigte
  Tracks gesammelt: eine interne Policy zur Verteilung von Rechenaufwand.
* Die Zusammenfassung entsteht trotzdem fuer jeden nichtleeren TrackRecord. Vorlaeufige Tracks
  bekommen ihre Bewegungsmerkmale und eine Rolleneinschaetzung allein aus der
  Bewegung; sie verschwinden nicht aus der Ausgabe.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Iterable, Iterator

import numpy as np

from .dedup import DedupConfig, DedupDecision, suppress_duplicates
from .detection import PersonDetector, batched
from .observation import Observation
from .roles import RoleAssessment, RoleConfig, assess, motion_evidence
from .summary import TrackRecord, TrackSummary, motion_features
from .tracking import ByteTracker
from .video import Frame
from .context import SourceContext


@dataclass
class PipelineStats:
    """Grobe Laufzeitmessung, um die Ausgangslage einordnen zu koennen."""

    frames: int = 0
    detections: int = 0
    suppressed: int = 0
    observations: int = 0
    video_seconds: float = 0.0
    detect_seconds: float = 0.0
    dedup_seconds: float = 0.0
    track_seconds: float = 0.0
    crop_seconds: float = 0.0
    visual_seconds: float = 0.0
    summary_seconds: float = 0.0
    total_seconds: float = 0.0

    @property
    def fps(self) -> float:
        return self.frames / self.total_seconds if self.total_seconds > 0 else 0.0

    @property
    def realtime_factor(self) -> float:
        """Videosekunden pro Laufzeitsekunde; ueber 1.0 heisst schneller als Echtzeit."""
        return self.video_seconds / self.total_seconds if self.total_seconds > 0 else 0.0


def assess_record(
    record: TrackRecord,
    width: int,
    height: int,
    roles: RoleConfig | None = None,
    classifier=None,
    crop_config=None,
    stats: PipelineStats | None = None,
) -> tuple[dict, RoleAssessment]:
    """Bewertet vorhandene Evidenz, ohne den Record zu schliessen oder zu leeren.

    Der Offline-Runner ruft dies weiterhin nur beim Trackabschluss auf. Diese
    Funktion plant keine inkrementellen Bewertungen und behauptet keine
    Finalitaet; ihre Aussage gilt fuer die uebergebene Historie. Telemetrie ist
    optional und setzt keinen Laufzeitzähler am Klassifikator voraus.
    """
    config = roles or RoleConfig()
    started = time.perf_counter()
    features = motion_features(record, width, height)
    evidence = motion_evidence(features, config)
    if stats is not None:
        stats.summary_seconds += time.perf_counter() - started

    visual = None
    if classifier is not None and record.crops:
        from .visual import select_crops

        count = getattr(crop_config, "crops_per_track", 4)
        chosen = select_crops(record.crops, count)
        if chosen:
            started = time.perf_counter()
            visual = classifier.classify([c.image for c in chosen])
            if stats is not None:
                stats.visual_seconds += time.perf_counter() - started
    return features, assess(features, evidence, visual, config)


class TrackingPipeline:
    """Fuehrt Erkennung, Tracking und Rolleneinschaetzung aus."""

    def __init__(
        self,
        detector: PersonDetector,
        tracker: ByteTracker,
        width: int = 0,
        height: int = 0,
        dedup: DedupConfig | None = None,
        roles: RoleConfig | None = None,
        classifier=None,
        crop_config=None,
        context: SourceContext | None = None,
        retain_history: bool = True,
    ) -> None:
        self.detector = detector
        self.tracker = tracker
        self.width = int(width)
        self.height = int(height)
        self.dedup = dedup or DedupConfig()
        self.roles = roles or RoleConfig()
        self.classifier = classifier
        self.crop_config = crop_config
        self.context = context
        # Offline runs keep the whole timeline for the debug video. A continuous (live) run must
        # not: with retain_history=False neither timeline nor dedup decisions grow, and the caller
        # takes finished summaries out of ``summaries`` itself.
        self.retain_history = retain_history
        self._frame_dimensions: tuple[int, int] | None = None

        self.stats = PipelineStats()
        self.records: dict[int, TrackRecord] = {}
        # Wie oft eine Bildbewertung wegen eines vorlaeufigen Tracks
        # unterblieben ist -- gehoert in den Bericht, nicht in eine Fussnote.
        self.skipped_visual = 0
        self.summaries: dict[int, TrackSummary] = {}
        self.decisions: list[DedupDecision] = []
        # Alle Beobachtungen, nach Bildnummer. Das Debugvideo wird in einem
        # zweiten Durchlauf gezeichnet, wenn die Rollen feststehen.
        self.timeline: list[list[Observation]] = []

    # -- Einzelne Stufen ------------------------------------------------------

    def _record(self, obs: Observation, image: np.ndarray, track) -> None:
        record = self.records.get(obs.track_id)
        if record is None:
            record = TrackRecord(track_id=obs.track_id, cls=obs.cls,
                                 tracking_first_seen=track.first_seen,
                                 first_frame_context=obs.frame_context)
            self.records[obs.track_id] = record
        record.add(obs.timestamp, obs.bbox, obs.confidence)
        record.last_frame_context = obs.frame_context

        record.state = track.lifecycle_name
        record.confirmed_at = track.confirmed_at
        record.confirmed_by = track.confirmed_by
        record.evidence = track.evidence.to_dict()

        # Bestehende technische Crop-Policy; keine Consumer-Freigabe.
        if self.classifier is not None and track.is_confirmed:
            started = time.perf_counter()
            from .visual import consider_crop

            consider_crop(record, image, obs.bbox, obs.timestamp, self.crop_config)
            self.stats.crop_seconds += time.perf_counter() - started

    def finalize(self, track_id: int) -> TrackSummary | None:
        """Schliesst einen Track ab: Merkmale, Rolle, Zusammenfassung."""
        record = self.records.pop(track_id, None)
        if record is None or len(record) == 0:
            return None

        if self.classifier is not None and record.state != "confirmed":
            self.skipped_visual += 1
        features, assessment = assess_record(
            record, self.width, self.height, self.roles,
            self.classifier, self.crop_config, self.stats,
        )

        summary = TrackSummary(
            track_id=track_id,
            cls=record.cls,
            features=features,
            assessment=assessment,
            state=record.state,
            confirmed_at=record.confirmed_at,
            confirmed_by=record.confirmed_by,
            evidence=record.evidence,
            tracking_first_seen=record.tracking_first_seen,
            first_frame_context=record.first_frame_context,
            last_frame_context=record.last_frame_context,
        )
        self.summaries[track_id] = summary
        record.crops.clear()
        return summary

    # -- Durchlauf ------------------------------------------------------------

    def run(
        self, frames: Iterable[Frame], batch_size: int = 1
    ) -> Iterator[tuple[Frame, list[Observation]]]:
        """Liefert Personenobservations beider Lifecycle-Zustaende vor Track-Ende."""
        started = time.perf_counter()
        first_time = None
        last_time = 0.0

        for chunk in batched(frames, max(1, batch_size)):
            # Validate the whole batch before detector/tracker state advances.
            references = []
            context = self.context
            dimensions = self._frame_dimensions
            for frame in chunk:
                if frame.context is not None:
                    if context is not None and frame.context != context:
                        raise ValueError("one pipeline accepts only one source/run")
                    if context is None and self.stats.frames:
                        raise ValueError("cannot identify a run after unidentified frames")
                    context = frame.context
            for frame in chunk:
                ref = frame.reference(context)
                if self.width not in (0, ref.width) or self.height not in (0, ref.height):
                    raise ValueError("frame dimensions differ from pipeline dimensions")
                if dimensions is not None and dimensions != (ref.width, ref.height):
                    raise ValueError("frame dimensions changed within one run")
                dimensions = (ref.width, ref.height)
                references.append(ref)
            self.context = context
            self._frame_dimensions = dimensions
            t0 = time.perf_counter()
            detections_per_frame = self.detector.detect_batch([f.image for f in chunk])
            self.stats.detect_seconds += time.perf_counter() - t0

            for frame, detections, reference in zip(chunk, detections_per_frame, references):
                if first_time is None:
                    first_time = frame.timestamp
                last_time = frame.timestamp
                self.stats.detections += len(detections)

                t1 = time.perf_counter()
                kept, decisions = suppress_duplicates(
                    detections, self.dedup, timestamp=frame.timestamp
                )
                self.stats.dedup_seconds += time.perf_counter() - t1
                self.stats.suppressed += len(decisions)
                if self.retain_history:
                    self.decisions.extend(decisions)

                t2 = time.perf_counter()
                boxes = np.array([d.bbox for d in kept], dtype=np.float32).reshape(-1, 4)
                scores = np.array([d.confidence for d in kept], dtype=np.float32)
                tracks = self.tracker.update(boxes, scores, frame.timestamp)
                self.stats.track_seconds += time.perf_counter() - t2

                observations = [
                    Observation(
                        timestamp=frame.timestamp,
                        track_id=track.track_id,
                        cls="person",
                        confidence=float(track.score),
                        bbox=tuple(float(v) for v in track.tlbr),
                        frame=frame.index,
                        state=track.lifecycle_name,
                        frame_context=reference,
                    )
                    for track in tracks
                ]
                for obs, track in zip(observations, tracks):
                    self._record(obs, frame.image, track)

                for finished in self.tracker.finished:
                    self.finalize(finished.track_id)

                self.stats.frames += 1
                self.stats.observations += len(observations)
                if self.retain_history:
                    self.timeline.append(observations)

                yield frame, observations

        for track in self.tracker.close():
            self.finalize(track.track_id)
        # Was durch die Duplikataufloesung verschwunden ist, bekommt hier noch
        # seine Zusammenfassung.
        for track_id in list(self.records):
            self.finalize(track_id)

        self.stats.total_seconds = time.perf_counter() - started
        if first_time is not None:
            self.stats.video_seconds = max(0.0, last_time - first_time)

    # -- Ergebnis -------------------------------------------------------------

    def sorted_summaries(self) -> list[TrackSummary]:
        return sorted(self.summaries.values(), key=lambda s: s.first_seen)

    def confirmed_summaries(self) -> list[TrackSummary]:
        """Optionaler technischer Lifecycle-Filter, keine externe Ausgaberegel."""
        return [s for s in self.sorted_summaries() if s.is_confirmed]

    def roles_by_track(self) -> dict[int, TrackSummary]:
        return self.summaries
