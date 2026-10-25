"""Predeclared offline evidence alternatives; no bib values or roster priors."""

from racevision.bib_evidence import Producer
from racevision.bib_track import Aggregation, ExactAggregation


class ExactScores(ExactAggregation):
    """Ablate v4's extra frame advantage; retain exact score competition."""

    @property
    def producer(self):
        return Producer("track_evidence", "exact-scores-experimental", settings={
            **super().producer.settings, "substring_frame_advantage": 0})

    def _plausible(self, leader, full):
        return Aggregation._plausible(self, leader, full)


class FrameVotes(ExactScores):
    """Count one vote per distinct media frame, rather than OCR confidence."""

    @property
    def producer(self):
        return Producer("track_evidence", "frame-votes-experimental", settings={
            **super().producer.settings, "support": "distinct_exact_media_frames"})

    def _score_sum(self, rows):
        return float(self._separated({r.media_time for r in rows}))


class EarlierFragments(ExactScores):
    """Only earlier fragments can complete a later full reading, never vice versa."""

    @property
    def producer(self):
        return Producer("track_evidence", "earlier-fragments-experimental", settings={
            **super().producer.settings, "support": "unique_fragment_before_first_full",
            "frame_requirement": "longer_own_frames_at_least_fragment_own_frames"})

    def _support_candidates(self, candidates, by_number):
        for candidate in candidates:
            candidate.partial_of = sorted(c.number for c in candidates
                if len(c.number) > len(candidate.number) and candidate.number in c.number
                and c.frames >= candidate.frames and candidate.last_media_time < c.first_media_time)
        for candidate in candidates:
            partials = [c for c in candidates if c.partial_of == [candidate.number]]
            rows = by_number[candidate.number] + [r for p in partials for r in by_number[p.number]]
            candidate.support = ExactAggregation._score_sum(self, rows)
            candidate.frames = self._separated({r.media_time for r in rows})
        candidates.sort(key=lambda c: (-c.support, c.number))
        return [c for c in candidates if not c.partial_of] or candidates


def policies():
    return {"v3": Aggregation(), "exact_v4_experimental": ExactAggregation(),
            "exact_scores": ExactScores(), "frame_votes": FrameVotes(),
            "earlier_fragments": EarlierFragments()}
