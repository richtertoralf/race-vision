#!/usr/bin/env python3
"""Tests for the read-only end-to-end run view (review/e2e_view.py); standard library only.

    python3 review/test_e2e_view.py
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import e2e_view  # noqa: E402


def write_run(root: Path, name: str = "run1") -> Path:
    directory = root / name
    (directory / "raw").mkdir(parents=True)
    (directory / "config.json").write_text(json.dumps({"video": "v.mp4", "start": 0, "duration": 30}))
    rows = [{"track_id": 7, "bbox": [100, 100, 150, 300], "state": "confirmed", "frame_context": {"timestamp": t}}
            for t in (1.0, 1.1, 20.0)]
    (directory / "raw" / "observations.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    event = {"attempt": {"frame": {"timestamp": 20.0}, "track_id": 7, "known_at": 22.0,
                         "evidence": [{"region": [110, 200, 140, 220], "claim": "text", "region_score": None,
                                       "hypotheses": [{"text": "548", "score": 0.99}]},
                                      {"region": [0, 0, 20, 10], "claim": "text", "region_score": None,
                                       "hypotheses": [{"text": "WSVK", "score": 0.9}]}]},
             "assignments": [{"track_id": 7, "reason": "query_person"}, {"track_id": None, "reason": "no_person"}]}
    (directory / "events.doctr.jsonl").write_text(json.dumps(event) + "\n")
    track = {"track_id": 7, "presence": {"first_seen": 1.0, "last_seen": 20.0, "duration": 19.0},
             "attempts": {"count": 2, "with_evidence": 1, "history": [[10.0, 12.0, 0], [20.0, 22.0, 2]]},
             "status": "unresolved", "leader": "548", "first_reading": {"number": "548", "media_time": 20.0, "known_at": 22.0},
             "first_plausible": None, "candidates": [], "conflicts": [], "readings": [],
             "timeline": [{"known_at": 12.0, "leader": None, "status": "no_reading", "readings": 0, "candidates": []},
                          {"known_at": 22.0, "leader": "548", "status": "unresolved", "readings": 1,
                           "candidates": [["548", 1, 0.99]]}]}
    view = {"schema": "racevision.bib_tracks/1", "as_of": 22.0, "producers": {}, "tracks": [track]}
    (directory / "bib_tracks.doctr.json").write_text(json.dumps(view))
    (directory / "bib_tracks.doctr.v1.json").write_text(json.dumps(view))
    return directory


class TestE2EView(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        write_run(self.root)
        self.library = e2e_view.E2ELibrary(self.root)
        self.run = self.library.get("run1", "doctr")

    def test_runs_skip_frozen_versions(self):
        self.assertEqual([(r["name"], r["extractor"], r["missing"]) for r in self.library.runs()],
                         [("run1", "doctr", [])])

    def test_late_number_is_known_only_from_its_knowledge_time(self):
        early = self.run.frame(1.0, known_at=15.0)["persons"][0]
        self.assertEqual((early["status"], early["leader"], early["attempts"]), ("no_reading", None, 1))
        late = self.run.frame(1.0, known_at=22.0)["persons"][0]
        self.assertEqual((late["status"], late["leader"]), ("unresolved", "548"))
        self.assertEqual(self.run.frame(1.0, known_at=5.0)["persons"][0]["status"], "no_attempt")
        self.assertEqual(self.run.frame(1.0, known_at=None)["persons"][0]["leader"], "548")

    def test_frame_shows_evidence_with_its_attribution(self):
        frame = self.run.frame(20.0, known_at=None)
        self.assertEqual([(e["text"], e["assigned_to"], e["reason"]) for e in frame["evidence"]],
                         [("548", 7, "query_person"), ("WSVK", None, "no_person")])
        self.assertEqual(self.run.frame(10.0, known_at=None)["persons"], [])   # no analysis frame near 10 s

    def test_unknown_run_or_escape_is_rejected(self):
        with self.assertRaises(KeyError):
            self.library.get("../run1", "doctr")
        with self.assertRaises(KeyError):
            self.library.get("nope", "doctr")


if __name__ == "__main__":
    unittest.main()
