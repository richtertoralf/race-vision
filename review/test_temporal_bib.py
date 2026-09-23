#!/usr/bin/env python3
"""Tests for the temporal BIB study evaluation (standard library only).

    python3 review/test_temporal_bib.py
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import temporal_bib_report as tr  # noqa: E402


def frame(t: float, hit: bool, **kw) -> dict:
    return {"timestamp": t, "hit": hit, **kw}


class TestHelpers(unittest.TestCase):
    def test_torso_zone_and_threshold(self):
        preds = [{"box": [40, 40, 60, 60], "score": 0.2},    # centre (0.5, 0.5) -> hit
                 {"box": [0, 40, 10, 60], "score": 0.9},     # left edge -> no hit
                 {"box": [40, 40, 60, 60], "score": 0.05}]   # below threshold
        self.assertEqual(len(tr.torso_hits(preds, 100, 100)), 1)

    def test_run_lengths_respect_gaps(self):
        frames = [frame(0.0, True), frame(0.1, True), frame(0.2, False), frame(0.3, True),
                  frame(1.0, True), frame(1.1, True)]
        # the 0.7 s gap splits the run starting at 0.3 s
        self.assertEqual(tr.run_lengths(frames), [2, 1, 2])

    def test_min_spacing_and_spread(self):
        frames = [frame(t / 10, False) for t in range(21)]
        self.assertEqual([f["timestamp"] for f in tr.min_spacing(frames, 1.0)], [0.0, 1.0, 2.0])
        self.assertEqual(len(tr.min_spacing(frames, 0.2)), 11)
        self.assertEqual([f["timestamp"] for f in tr.spread(frames, 3)], [0.0, 1.0, 2.0])

    def test_quality_picks_sharp_large_frames_in_time_order(self):
        frames = [frame(0.0, False, sharpness=1, height_px=100), frame(0.1, False, sharpness=9, height_px=100),
                  frame(0.2, False, sharpness=5, height_px=300)]
        self.assertEqual([f["timestamp"] for f in tr.quality(frames, 2)], [0.1, 0.2])


class TestBuild(unittest.TestCase):
    def test_strategies_gate_and_truth(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            holdout = Path(tmp) / "holdout"
            (holdout / "crops").mkdir(parents=True)
            (holdout / "predictions.json").write_text("[]")
            run_dir.mkdir()
            hit = [{"box": [40, 40, 60, 60], "score": 0.3}]
            records = []
            for t in range(10):
                records.append({"item_id": "s/track-0001", "source": "q", "stratum": "reference", "layer": "A",
                                "timestamp": t / 10, "height_px": 150.0, "crop_bbox": [0, 0, 100, 100],
                                "sharpness": 1.0, "crop": "c.jpg", "preds": hit if t == 7 else []})
                records.append({"item_id": "s/track-0002", "source": "q", "stratum": "role_blocked", "layer": "A",
                                "timestamp": t / 10, "height_px": 150.0, "crop_bbox": [0, 0, 100, 100],
                                "sharpness": 1.0, "crop": "c.jpg", "preds": []})
            (run_dir / "frames.jsonl").write_text("\n".join(json.dumps(r) for r in records) + "\n")
            judgements = {"s/track-0001": {"answers": {"person": "athlete", "bib": "readable"}},
                          "s/track-0002": {"answers": {"person": "not_athlete"}}}
            report, items = tr.build(run_dir, holdout, judgements)
        by = {(r["strategy"], r["relevant"]): r for r in report["strategies"]}
        self.assertEqual(by[("all_10hz", True)]["tracks_with_hit"]["k"], 1)
        self.assertAlmostEqual(by[("all_10hz", True)]["median_seconds_to_first_hit"], 0.7)
        self.assertEqual(by[("rate_1hz", True)]["tracks_with_hit"]["k"], 0)  # only t=0 chosen
        self.assertEqual(by[("all_10hz", False)]["tracks_with_hit"]["k"], 0)
        self.assertEqual(by[("m3_actual", True)]["tracks_with_hit"]["n"], 0)
        self.assertEqual(report["visibility"][0]["max_run_frames"], 1)
        self.assertIn("<figure>", tr.check_page(items))


if __name__ == "__main__":
    unittest.main()
