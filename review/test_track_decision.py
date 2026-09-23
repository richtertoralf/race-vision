#!/usr/bin/env python3
"""Tests for the track decision probe (docs/TRACK_DECISION_V1.md); needs .venv.

    .venv/bin/python review/test_track_decision.py
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import track_decision_probe as td  # noqa: E402


def word(text, conf=0.9, box=(40, 60, 60, 80)):
    return {"text": text, "conf": conf, "box": list(box)}


ITEM = {"key": "k", "scene": "s", "track_id": 1, "crop_bbox": [100, 0, 200, 200], "person_in_crop": [10, 10, 90, 190]}


class TestCandidates(unittest.TestCase):
    def test_only_confident_numbers(self):
        words = [word("507"), word("Bach"), word("12", conf=0.3), word("12345")]
        self.assertEqual([w["text"] for w in td.candidates(ITEM, words, set(), [], "F0")], ["507"])

    def test_person_torso_and_static_text(self):
        words = [word("507"), word("88", box=(40, 170, 60, 185)), word("577")]
        kept = td.candidates(ITEM, words, {("k", 2)}, [], "F2")
        self.assertEqual([w["text"] for w in kept], ["507"])

    def test_localizer_support(self):
        v1 = [{"box": [35, 55, 65, 85], "score": 0.06}]
        self.assertEqual(len(td.candidates(ITEM, [word("507")], set(), v1, "F3")), 1)
        self.assertEqual(len(td.candidates(ITEM, [word("507")], set(), [{**v1[0], "score": 0.01}], "F3")), 0)


class TestDecide(unittest.TestCase):
    def test_summed_confidence_wins(self):
        frames = [[word("81", 0.6)], [word("81", 0.6)], [word("87", 0.9)]]
        self.assertEqual(td.decide(frames, 1), "81")

    def test_tie_and_support(self):
        self.assertIsNone(td.decide([[word("81", 0.7)], [word("87", 0.7)]], 1))
        self.assertIsNone(td.decide([[word("81")], []], 2))
        self.assertEqual(td.decide([[word("81")], [word("81")]], 2), "81")


class TestTruthAndStatic(unittest.TestCase):
    def test_conflict_only_without_common_number(self):
        frame = lambda n: {"gt": [{"target": True, "readable": True, "number": n}]}
        self.assertFalse(td.truth_of([frame("81"), frame("81/87")])["conflict"])
        self.assertTrue(td.truth_of([frame("112"), frame("113")])["conflict"])

    def test_text_recurring_in_other_tracks_is_static(self):
        items = [{**ITEM, "key": f"k{t}", "track_id": t} for t in range(5)]
        words = {f"k{t}": [word("577")] for t in range(5)}
        words["k0"].append(word("88", box=(10, 10, 20, 20)))
        static = td.static_text(items, words)
        self.assertIn(("k0", 0), static)
        self.assertNotIn(("k0", 1), static)


if __name__ == "__main__":
    unittest.main()
