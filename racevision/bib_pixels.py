"""Originalpixel zu einer Kandidatenmenge, unabhaengig von Dateiformat und Track-Ende.

Eine Folge und alle Profile gehoeren zu genau einer Quelle und Zeitachse.
Zeitpunkte werden wie beim bisherigen Offline-Replay mit 2 ms Toleranz
zugeordnet. Der Callback bedeutet: diese angefragte Menge ist verfuegbar,
nicht: der Person-Track ist beendet. Aufbewahrung und erneute Anfragen fuer
aktive Tracks werden hier nicht geplant.
"""

import time
from collections import defaultdict
from typing import Callable, Iterable, Sequence

import numpy as np

from .bib import BibConfig, FrameCandidate, TrackProfile, crop_box, select_candidates
from .video import Frame
from .visual import sharpness

TIME_TOLERANCE = 0.002


def candidate_times(profiles: list[TrackProfile]) -> tuple[np.ndarray, dict[float, list]]:
    """Sammelt die Zeitpunkte, zu denen ein Originalframe gebraucht wird."""
    wanted: dict[float, list[tuple[TrackProfile, FrameCandidate]]] = defaultdict(list)
    sources = {p.source_context for p in profiles}
    if len(sources) > 1:
        raise ValueError("candidate batch must belong to one source/run")
    if len({p.track_id for p in profiles}) != len(profiles):
        raise ValueError("duplicate track in candidate batch")
    for profile in profiles:
        for candidate in profile.candidates:
            ref = candidate.frame_context
            if candidate.track_id != profile.track_id or (ref.source if ref else None) != profile.source_context:
                raise ValueError("candidate does not belong to its profile")
            wanted[candidate.timestamp].append((profile, candidate))
    return np.array(sorted(wanted), dtype=np.float64), dict(wanted)


def collect_candidate_crops(
    frames: Iterable[Frame],
    profiles: Sequence[TrackProfile],
    config: BibConfig,
    on_candidates_ready: Callable[[TrackProfile, dict[float, np.ndarray]], None],
    on_progress=None,
) -> dict:
    """Beschafft und bewertet Pixel; waehlt nicht aus und schreibt keine Dateien.

    Die Framefolge wird vom Aufrufer besessen und geschlossen. Fehlende Bilder
    werden am Ende der Folge als unvollstaendige Kandidatenmenge weitergegeben.
    """
    times, wanted = candidate_times(profiles)
    stats = {"decoded": 0, "matched": 0, "missing": 0, "seconds": 0.0, "peak_tracks": 0}
    if times.size == 0:
        return stats
    source = profiles[0].source_context

    remaining = {p.track_id: len(p.candidates) for p in profiles if p.candidates}
    by_track = {p.track_id: p for p in profiles}
    held: dict[int, dict[float, np.ndarray]] = defaultdict(dict)

    started = time.perf_counter()
    seen: set[float] = set()
    for frame in frames:
        if frame.context is not None and frame.context != source:
            raise ValueError("pixel source differs from candidate source/run")
        stats["decoded"] += 1
        index = int(np.searchsorted(times, frame.timestamp))
        for probe in (index - 1, index):
            if not 0 <= probe < times.size:
                continue
            key = float(times[probe])
            if abs(key - frame.timestamp) > TIME_TOLERANCE or key in seen:
                continue
            seen.add(key)
            stats["matched"] += 1
            for profile, candidate in wanted[key]:
                height, width = frame.image.shape[:2]
                ref = candidate.frame_context
                if ref is not None and (width, height) != (ref.width, ref.height):
                    raise ValueError("pixel dimensions differ from candidate frame")
                box = crop_box(candidate.bbox, width, height, config)
                if box is not None:
                    x1, y1, x2, y2 = box
                    candidate.sharpness = sharpness(frame.image[y1:y2, x1:x2])
                    candidate.crop_bbox = box
                    candidate.crop_timestamp = frame.timestamp
                    candidate.crop_timestamp_origin = frame.timestamp_origin
                    candidate.crop_size = (x2 - x1, y2 - y1)
                    # Own the crop before the caller advances or reuses its
                    # frame buffer; callbacks may outlive the source frame.
                    held[profile.track_id][key] = np.array(
                        frame.image[y1:y2, x1:x2], copy=True, order="C"
                    )
                remaining[profile.track_id] -= 1
                if remaining[profile.track_id] <= 0:
                    on_candidates_ready(profile, held.pop(profile.track_id, {}))
                    del remaining[profile.track_id]
        stats["peak_tracks"] = max(stats["peak_tracks"], len(held))
        if on_progress is not None:
            on_progress(stats, frame.timestamp, int(times.size))

    # Was uebrig bleibt, hat nicht alle Zeitpunkte wiedergefunden. Es wird
    # trotzdem abgeschlossen -- mit dem, was da ist.
    for track_id in list(remaining):
        on_candidates_ready(by_track[track_id], held.pop(track_id, {}))

    stats["missing"] = int(times.size) - stats["matched"]
    stats["seconds"] = time.perf_counter() - started
    return stats


def reduce_available_candidates(
    profile: TrackProfile, crops: dict[float, np.ndarray], config: BibConfig,
) -> list[FrameCandidate]:
    """Reduziert nur die vorliegende Menge; kein Abschluss des Person-Tracks."""
    available = [c for c in profile.candidates if c.timestamp in crops]
    profile.candidates = select_candidates(available, config)
    if not profile.candidates:
        profile.bib_eligible = False
        profile.reason = "kein Originalframe gefunden"
    return profile.candidates
