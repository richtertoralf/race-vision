"""race-vision -- visuelle Beobachtung von Personen in Videostreams.

Zweite Entwicklungsstufe: Personen erkennen, zeitbasiert ueber den Stream
verfolgen, doppelte Erkennungen derselben Person zusammenfassen und fuer jeden
abgeschlossenen Track einschaetzen, welche Rolle die Person wahrscheinlich hat.
Noch keine Startnummernerkennung.

Die Rolle ist eine Zusatzbeobachtung, keine Auswahl: die Klasse eines Tracks
bleibt immer ``person``.
"""

from .dedup import DedupConfig, DedupDecision, suppress_duplicates
from .detection import Detection, PersonDetector
from .observation import Observation, ObservationWriter
from .pipeline import TrackingPipeline
from .roles import RoleAssessment, RoleConfig, assess, motion_evidence
from .summary import SummaryWriter, TrackRecord, TrackSummary, motion_features
from .tracking import ByteTrackConfig, ByteTracker
from .video import FrameReader, FrameWriter, VideoInfo, probe_video

__all__ = [
    "Detection",
    "PersonDetector",
    "DedupConfig",
    "DedupDecision",
    "suppress_duplicates",
    "Observation",
    "ObservationWriter",
    "TrackingPipeline",
    "RoleAssessment",
    "RoleConfig",
    "assess",
    "motion_evidence",
    "SummaryWriter",
    "TrackRecord",
    "TrackSummary",
    "motion_features",
    "ByteTrackConfig",
    "ByteTracker",
    "FrameReader",
    "FrameWriter",
    "VideoInfo",
    "probe_video",
]
