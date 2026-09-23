#!/usr/bin/env python3
"""Tests for the holdout BIB ground-truth sampler (needs .venv for racevision).

    .venv/bin/python review/test_holdout_bib_gt.py
"""

from __future__ import annotations

import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import holdout_bib_gt_sample as gt  # noqa: E402


def obs(t: float) -> dict:
    return {"timestamp": t, "bbox": [0, 0, 10, 100], "confidence": 0.9}


class TestSplit(unittest.TestCase):
    def test_dev_segments_are_fixed_and_everything_else_is_test(self):
        self.assertEqual(gt.split_of("rollski_oederan_kontrollpunkt", "maenner_a"), "dev")
        self.assertEqual(gt.split_of("rollski_oederan_kontrollpunkt", "frauenziel"), "test")
        self.assertEqual(gt.split_of("erdmannsdorf", "active2"), "dev")
        self.assertEqual(gt.split_of("erdmannsdorf", "negative1"), "test")
        self.assertEqual(gt.split_of("unbekannt", "x"), "test")


class TestPickFrames(unittest.TestCase):
    def test_geometry_track_takes_one_frame_per_layer(self):
        picks = gt.pick_frames([obs(0.0), obs(1.0)], [obs(5.0)], "reference", random.Random(1))
        self.assertEqual([layer for layer, _ in picks], ["A", "B"])

    def test_without_layer_b_the_second_a_frame_keeps_its_distance(self):
        picks = gt.pick_frames([obs(t / 10) for t in range(30)], [], "role_blocked", random.Random(2))
        self.assertEqual([layer for layer, _ in picks], ["A", "A"])
        self.assertGreaterEqual(abs(picks[0][1]["timestamp"] - picks[1][1]["timestamp"]), gt.MIN_GAP)

    def test_small_only_uses_layer_b_and_may_yield_one_frame(self):
        picks = gt.pick_frames([], [obs(0.0), obs(0.1)], "small_only", random.Random(3))
        self.assertEqual([layer for layer, _ in picks], ["B"])

    def test_deterministic_per_seed(self):
        pool = [obs(t / 10) for t in range(50)]
        first = gt.pick_frames(pool, pool, "reference", random.Random("s:1"))
        again = gt.pick_frames(pool, pool, "reference", random.Random("s:1"))
        self.assertEqual(first, again)


if __name__ == "__main__":
    unittest.main()
