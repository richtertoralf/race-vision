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

import holdout_bib_gt_dev2_sample as dev2  # noqa: E402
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


class TestDev2(unittest.TestCase):
    ROW = {"scene": "s", "track_id": 7, "source": "rollski_oederan_kontrollpunkt", "segment": "maenner_a",
           "split": "dev", "stratum": "reference", "role": "athlete", "state": "confirmed"}
    SCENES = {"s": ({"height": 1080}, None)}

    def test_sample_skips_excluded_tracks(self):
        rows = [{**self.ROW, "track_id": i, "layer_a": [obs(0.0)], "layer_b": []} for i in range(5)]
        population = {("rollski_oederan_kontrollpunkt", "dev", "reference"): rows}
        items, sizes = gt.sample(population, self.SCENES, 1, {"dev": {"reference": 5}},
                                 exclude={("s", 0), ("s", 1)})
        self.assertEqual(sorted({i["track_id"] for i in items}), [2, 3, 4])
        self.assertEqual(sizes["rollski_oederan_kontrollpunkt/dev/reference"], 3)

    def test_extra_frames_keep_distance_from_used_frames(self):
        row = {**self.ROW, "layer_a": [obs(t / 10) for t in range(40)], "layer_b": []}
        population = {("rollski_oederan_kontrollpunkt", "dev", "reference"): [row]}
        items = dev2.extra_frames(population, self.SCENES, {("s", 7): [1.0, 2.0]}, 1)
        times = [i["timestamp"] for i in items]
        self.assertEqual(len(times), 2)
        for t in times:
            self.assertTrue(all(abs(t - u) >= gt.MIN_GAP for u in [1.0, 2.0]))
        self.assertGreaterEqual(abs(times[0] - times[1]), gt.MIN_GAP)

    def test_unsampled_tracks_get_no_extra_frames(self):
        row = {**self.ROW, "layer_a": [obs(0.0)], "layer_b": []}
        population = {("rollski_oederan_kontrollpunkt", "dev", "reference"): [row]}
        self.assertEqual(dev2.extra_frames(population, self.SCENES, {}, 1), [])


if __name__ == "__main__":
    unittest.main()
