"""Adapter fuer bestehende M3-JSONL-Laeufe und optionale Evaluationskohorten.

Menschliche Labels bestimmen hier die untersuchte Menge. Sie gelangen nicht in
Geometrie, Scoring oder Reduktion. Quell-/Bildmetadaten bleiben erhalten.
"""

from dataclasses import dataclass

from .bib import (BibConfig, TrackProfile, profile_observations, production_selects)
from .observation import Observation
from .context import FrameContext

REFERENCE = "human_ground_truth"
EXPLORATION = "automatic_athlete"


@dataclass(frozen=True)
class OfflineBibConfig(BibConfig):
    evaluation: bool = False
    reference_roles: tuple[str, ...] = ("athlete",)
    exclude_human_roles: tuple[str, ...] = ("not_athlete", "unclear")


@dataclass
class OfflineTrackProfile(TrackProfile):
    human_role: str | None = None
    production_selected: bool = False
    selection_source: str | None = None

    def to_dict(self) -> dict:
        out = super().to_dict()
        del out["track_selected"]
        # Reihenfolge und Felder der bisherigen Offline-Ausgabe beibehalten.
        prefix = {k: out.pop(k) for k in ("track_id", "state", "role", "role_score")}
        prefix.update(human_role=self.human_role, human_reviewed=self.human_role is not None,
                      production_selected=self.production_selected,
                      selection_source=self.selection_source)
        return {**prefix, **out}


def selection_source(production_selected, human_role, config):
    """Kohorte des Offline-Laufs, keine Produktionsentscheidung."""
    if config.evaluation:
        if human_role in config.exclude_human_roles:
            return None
        if human_role in config.reference_roles:
            return REFERENCE
    if production_selected:
        return EXPLORATION if human_role is None else REFERENCE
    return None


def profile_track(
    track_id: int, observations: list[dict], summary: dict | None,
    frame_width: int, frame_height: int, config: OfflineBibConfig | None = None,
    human_role: str | None = None,
) -> OfflineTrackProfile:
    """Uebersetzt die bisherigen Dateien und den gewaehlten Untersuchungsmodus."""
    cfg = config or OfflineBibConfig()
    summary = summary or {}
    state = str(summary.get("state") or (observations[-1]["state"] if observations else "?"))
    role = str(summary.get("role", "unknown"))
    production_selected = production_selects(state, role, cfg)
    source = selection_source(production_selected, human_role, cfg)
    if cfg.evaluation and human_role in cfg.exclude_human_roles:
        selection = False, f"menschlich '{human_role}'"
    elif cfg.confirmed_only and state != "confirmed":
        selection = False, "Track nicht bestaetigt"
    elif source is None:
        selection = False, f"Rolle '{role}' nicht betrachtet"
    else:
        selection = True, "geeignet"
    rows = [Observation(
        timestamp=float(o["timestamp"]), track_id=track_id, cls="person",
        confidence=float(o.get("confidence", 0.0)),
        bbox=tuple(float(v) for v in o["bbox"]), frame=int(o.get("frame", -1)),
        state=o.get("state", "provisional"),
        frame_context=FrameContext.from_dict(o.get("frame_context")),
    ) for o in observations]
    profile = profile_observations(
        track_id, rows, frame_width, frame_height, cfg, state=state, role=role,
        role_score=float(summary.get("role_score", 0.0)), selection=selection,
        tracking_first_seen=summary.get("tracking_first_seen"),
    )
    for name in ("first_frame_context", "last_frame_context"):
        ref = FrameContext.from_dict(summary.get(name))
        if ref is not None and (ref.source != profile.source_context or
                                (ref.width, ref.height) != (frame_width, frame_height)):
            raise ValueError("summary and observations have different source/run or dimensions")
    return OfflineTrackProfile(**vars(profile), human_role=human_role,
                               production_selected=production_selected, selection_source=source)
