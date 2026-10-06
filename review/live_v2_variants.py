"""Test-only live variants; production configuration remains unchanged."""
from collections import defaultdict
from dataclasses import replace

from racevision.bib_track import Aggregation, PLAUSIBLE, UNRESOLVED
from racevision.bib_evidence import BibQuery
from racevision.doctr_reader import DoctrSpotter


class Exact2(Aggregation):
    """E0 exact2, evaluated causally and used by both live state and scheduler."""
    def state(self, track_id, readings, attempts, as_of):
        state = super().state(track_id, readings, attempts, as_of)
        frames = defaultdict(set)
        for reading in readings:
            if reading.known_at <= as_of and reading.score >= self.min_score:
                frames[reading.number].add(round(reading.media_time, 3))
        counts = {number: len(times) for number, times in frames.items()}
        if not counts:
            return state
        leader = max(counts, key=lambda number: (counts[number], len(number)))
        def extensions(number):
            return [other for other in counts if len(other) > len(number)
                    and (other.startswith(number) or other.endswith(number))]
        longer = extensions(leader)
        if longer:
            leader = max(longer, key=lambda number: counts[number])
        competitors = [count for number, count in counts.items()
                       if number != leader and len(number) == len(leader)]
        plausible = counts[leader] >= 2 and all(counts[leader] >= 2 * count for count in competitors) \
            and not extensions(leader)
        return replace(state, leader=leader, status=PLAUSIBLE if plausible else UNRESOLVED)


def torso_query(query):
    """E1 torso coordinates, mapped back to full-frame coordinates."""
    x1, y1, x2, y2 = query.person_bbox
    cx, cy, _, _ = query.crop_bbox
    height, width = query.pixels.shape[:2]
    a = int(max(0, x1 + .05 * (x2 - x1) - cx))
    b = int(max(0, y1 + .15 * (y2 - y1) - cy))
    c = int(min(width, x1 + .95 * (x2 - x1) - cx))
    d = int(min(height, y1 + .85 * (y2 - y1) - cy))
    if c <= a or d <= b:
        raise ValueError("empty torso crop")
    return BibQuery(query.frame, query.track_id, query.person_bbox,
                    (cx + a, cy + b, cx + c, cy + d), query.pixels[b:d, a:c].copy())


class V7(DoctrSpotter):
    def __init__(self):
        super().__init__(detector="db_mobilenet_v3_large", recognizer="parseq")
        self.model.det_predictor.pre_processor.resize.output_size = (384, 384)
        self.model.det_predictor.pre_processor.resize.size = (384, 384)
        self.producer = replace(self.producer, name="doctr_v7", version="live_v2",
                                settings={"detector": "db_mobilenet_v3_large", "size": 384,
                                          "recognizer": "parseq", "torso_x": [.05, .95],
                                          "torso_y": [.15, .85]})

    def extract(self, queries):
        return super().extract([torso_query(query) for query in queries])
