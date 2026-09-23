"""Tests for the holdout-v1-bibs evaluation logic (no model, no data files)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import holdout_bib_eval as ev  # noqa: E402


def item(gt, key="a", track=1, crop=(0, 0, 100, 200)):
    return {"key": key, "scene": "s", "track_id": track, "source": "x", "layer": "A", "order": 0,
            "crop_bbox": list(crop), "gt": gt, "box_error": False}


TARGET = {"box": [40, 60, 60, 80], "target": True, "readable": True}
OTHER = {"box": [0, 60, 15, 80], "target": False, "readable": None}


class TestMatch(unittest.TestCase):
    def test_kinds(self):
        preds = [{"box": [40, 60, 60, 80], "score": 0.9}, {"box": [0, 60, 15, 80], "score": 0.5},
                 {"box": [80, 150, 95, 170], "score": 0.3}]
        kinds = [p["kind"] for p in ev.match([TARGET, OTHER], preds, 0.1, 0.5)]
        self.assertEqual(kinds, ["target", "other", "fp"])

    def test_threshold_drops_low_scores(self):
        preds = [{"box": [40, 60, 60, 80], "score": 0.05}]
        self.assertEqual(ev.match([TARGET], preds, 0.1, 0.5), [])

    def test_one_prediction_per_box(self):
        preds = [{"box": [40, 60, 60, 80], "score": 0.9}, {"box": [41, 60, 61, 80], "score": 0.8}]
        kinds = [p["kind"] for p in ev.match([TARGET], preds, 0.1, 0.5)]
        self.assertEqual(kinds, ["target", "fp"])

    def test_loose_iou_accepts_offset_box(self):
        preds = [{"box": [46, 60, 66, 80], "score": 0.9}]  # IoU 0.54
        shifted = [{"box": [50, 60, 70, 80], "score": 0.9}]  # IoU 1/3
        self.assertEqual(ev.match([TARGET], preds, 0.1, 0.5)[0]["kind"], "target")
        self.assertEqual(ev.match([TARGET], shifted, 0.1, 0.5)[0]["kind"], "fp")
        self.assertEqual(ev.match([TARGET], shifted, 0.1, 0.3)[0]["kind"], "target")


class TestOperatingPoint(unittest.TestCase):
    def test_lowest_threshold_within_budget(self):
        items = [item([TARGET], key=f"k{i}", track=i) for i in range(10)]
        preds = {f"k{i}": [{"box": [40, 60, 60, 80], "score": 0.5}] for i in range(10)}
        preds["k0"].append({"box": [80, 150, 95, 170], "score": 0.4})
        preds["k1"].append({"box": [80, 150, 95, 170], "score": 0.3})
        # two FPs on ten images exceed 0.10 per image; one is allowed
        self.assertEqual(ev.operating_point(items, preds, 0.5), 0.4)
        self.assertEqual(ev.target_recall(items, preds, 0.4, 0.5), (10, 10))


class TestTorso(unittest.TestCase):
    def test_zone(self):
        self.assertTrue(ev.in_torso([40, 60, 60, 80], 100, 200))
        self.assertFalse(ev.in_torso([0, 60, 15, 80], 100, 200))


if __name__ == "__main__":
    unittest.main()
