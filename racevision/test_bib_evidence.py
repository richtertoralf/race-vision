"""BIB evidence contracts (docs/BIB_EVIDENCE.md) and the RT-DETR localizer adapter."""

import json
from pathlib import Path
import unittest

import numpy as np

from .bib_evidence import (
    BibAttempt, BibEvidence, BibExtractor, BibQuery, Producer, TextHypothesis, crop_to_frame, frame_to_crop,
)
from .context import FrameContext, SourceContext

CHECKPOINT = Path(__file__).resolve().parent.parent / "review" / "bib_runs" / "feasibility_v1" / "best"
FRAME = FrameContext(SourceContext("cam", "run"), 12.5, 3, 7, 1280, 720, "source_pts")
PRODUCER = Producer("fake", "1", settings={"min_score": 0.1})


def query(crop=(100, 50, 180, 250)):
    x1, y1, x2, y2 = crop
    return BibQuery(FRAME, 4, (110.0, 60.0, 170.0, 240.0), crop, np.zeros((y2 - y1, x2 - x1, 3), np.uint8))


class FakeSpotter:
    """A reader that returns a region and text -- the same types as a pure localizer."""

    producer = PRODUCER

    def extract(self, queries):
        return [BibAttempt(q.frame, q.track_id, q.person_bbox, q.crop_bbox, self.producer,
                           (BibEvidence(crop_to_frame((20, 60, 50, 80), q.crop_bbox), 0.8, "text",
                                        (TextHypothesis("507", 0.9), TextHypothesis("501", 0.4))),))
                for q in queries]


class TestContracts(unittest.TestCase):
    def test_coordinates_round_trip(self):
        box = crop_to_frame((20, 60, 50, 80), (100, 50, 180, 250))
        self.assertEqual(box, (120.0, 110.0, 150.0, 130.0))
        self.assertEqual(frame_to_crop(box, (100, 50, 180, 250)), (20.0, 60.0, 50.0, 80.0))

    def test_attempt_serialises_and_keeps_alternatives(self):
        attempt, = FakeSpotter().extract([query()])
        row = json.loads(json.dumps(attempt.to_dict()))
        restored = BibAttempt.from_dict(row)
        self.assertEqual(restored, attempt)
        self.assertEqual([h.text for h in restored.evidence[0].hypotheses], ["507", "501"])
        self.assertEqual(row["frame"]["source"]["source_id"], "cam")

    def test_empty_attempt_is_a_valid_technical_outcome(self):
        attempt = BibAttempt(FRAME, 4, (0, 0, 1, 1), (0, 0, 8, 8), PRODUCER)
        self.assertEqual(attempt.status, "ok")
        self.assertEqual(attempt.evidence, ())
        self.assertEqual(BibAttempt.from_dict(attempt.to_dict()), attempt)

    def test_invalid_values_are_rejected(self):
        with self.assertRaises(ValueError):
            BibEvidence((10, 10, 10, 20), 0.5)
        with self.assertRaises(ValueError):
            BibEvidence(None, None, claim="number")
        with self.assertRaises(ValueError):
            BibQuery(FRAME, 1, (0, 0, 1, 1), (0, 0, 10, 10), np.zeros((5, 10, 3), np.uint8))
        with self.assertRaises(ValueError):
            BibAttempt(FRAME, 1, (0, 0, 1, 1), (0, 0, 8, 8), PRODUCER, status="none")

    def test_fake_spotter_satisfies_the_protocol(self):
        extractor: BibExtractor = FakeSpotter()
        self.assertEqual(len(extractor.extract([query(), query()])), 2)


@unittest.skipUnless((CHECKPOINT / "model.safetensors").is_file(), "feasibility_v1 checkpoint not available")
class TestRtDetrLocalizer(unittest.TestCase):
    def test_boxes_are_in_frame_coordinates_with_provenance(self):
        from .bib_localizer import RtDetrBibLocalizer

        localizer = RtDetrBibLocalizer(CHECKPOINT, min_score=0.01)
        pixels = np.random.default_rng(1).integers(0, 255, (200, 80, 3), dtype=np.uint8)
        at_origin, shifted = localizer.extract([
            BibQuery(FRAME, 4, (10.0, 10.0, 70.0, 190.0), (0, 0, 80, 200), pixels),
            BibQuery(FRAME, 4, (110.0, 60.0, 170.0, 240.0), (100, 50, 180, 250), pixels),
        ])
        self.assertEqual(len(at_origin.evidence), len(shifted.evidence))
        self.assertGreater(len(shifted.evidence), 0)
        for a, b in zip(at_origin.evidence, shifted.evidence):
            self.assertEqual(a.region_score, b.region_score)
            for got, want in zip(b.region, crop_to_frame(a.region, (100, 50, 180, 250))):
                self.assertAlmostEqual(got, want, places=3)
            self.assertEqual((b.claim, b.hypotheses), ("bib", ()))
        scores = [e.region_score for e in shifted.evidence]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual(len(shifted.producer.weights_sha256), 64)
        self.assertEqual(shifted.producer.settings["min_score"], 0.01)


if __name__ == "__main__":
    unittest.main()
