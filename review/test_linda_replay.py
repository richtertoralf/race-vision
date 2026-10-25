"""Replay provenance, causal arrival order and reference isolation."""

import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

from review.linda_replay import compare_declarations, diagnostic_cases, load_run, plan_episodes, replay, validate_splits
from racevision.bib_track import Aggregation


def reading(sequence, number, media_time, known_at):
    return dict(sequence=sequence, type="bib_reading", run_id="run", source_id="camera", track_id=1,
                number=number, media_time=media_time, known_at=known_at, score=0.9,
                query_track_id=1, evidence_index=0, reason="query_person", producer="fixture", region=None)


class TestReplay(unittest.TestCase):
    def test_comparison_uses_first_announcement_and_retains_unreviewed_changes(self):
        old = {"replayed_declarations": [dict(track_id=1, leader="81", known_at=10),
                                         dict(track_id=1, leader="82", known_at=11),
                                         dict(track_id=1, leader="81", known_at=12)]}
        new = {"replayed_declarations": [dict(track_id=1, leader="81", known_at=15),
                                         dict(track_id=2, leader="7", known_at=16)]}
        rows = compare_declarations(old, new)
        self.assertEqual([r["change"] for r in rows], ["retained", "removed", "added"])
        self.assertEqual(rows[0]["delay_s"], 5)
        self.assertTrue(all(r["visual_truth"] == "not_inferred" for r in rows))

    def test_job_boundary_and_last_plausible_leader_match_live_emission(self):
        events = [reading(1, "9", 1, 3), reading(2, "9", 2, 4),
                  dict(sequence=3, type="bib_candidates_changed", track_id=1, media_time=2, known_at=4),
                  reading(4, "8", 3, 5), reading(5, "8", 4, 6),
                  dict(sequence=6, type="bib_candidates_changed", track_id=1, media_time=4, known_at=6),
                  reading(7, "9", 5, 7), reading(8, "9", 6, 8),
                  dict(sequence=9, type="bib_candidates_changed", track_id=1, media_time=6, known_at=8)]
        result = replay(events, {1: {"attempt_history": [(t, True) for t in range(3, 9)]}}, Aggregation())
        self.assertEqual(len(result["replayed_declarations"]), 1)
        self.assertEqual(result["replayed_declarations"][0]["sequence"], 3)

    def test_arrival_sequence_excludes_later_backdated_reading(self):
        events = [reading(1, "3221", 10, 12), reading(2, "322", 11, 13),
                  dict(sequence=3, type="bib_plausible", track_id=1, bib="3221", media_time=11, known_at=13),
                  reading(4, "999", 9, 11)]
        result = replay(events, {1: {"attempt_history": [(12, True), (13, True)]}}, Aggregation())
        self.assertTrue(result["historical_declarations"][0]["matches"])
        self.assertNotIn("999", {r["number"] for r in result["checkpoints"][2]["candidates"]})
        self.assertEqual(result["counts"]["confirmed_passages"], None)

    def test_same_knowledge_time_does_not_reorder_sequence(self):
        events = [reading(1, "9", 1, 3), reading(2, "9", 2, 3)]
        result = replay(events, {1: {"attempt_history": [(3, True)]}}, Aggregation())
        self.assertEqual([r["status"] for r in result["checkpoints"]], ["unresolved", "plausible"])

    def test_other_leader_cannot_inherit_sampled_reading_label(self):
        event = reading(1, "322", 1, 3)
        result = {"checkpoints": [dict(sequence=1, leader="3221", status="plausible")]}
        labels = [dict(case_id="V", track_id=1, ocr_number="322", media_time=1,
                       observed_bib="322", stratum="diagnostic", verdict="correct", reviewer="human",
                       review_scope="single reading", category="correct")]
        row, = diagnostic_cases(result, [dict(case_id="V", event=event)], labels)
        self.assertFalse(row["sampled_number_plausible"])
        self.assertEqual(row["leader_visual_evaluation"], "not_reviewed")
        self.assertFalse(row["physical_person_ownership_verified"])

    def test_archive_identity_and_original_bytes_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.tar.gz"
            def create(run):
                with tarfile.open(path, "w:gz") as archive:
                    for name, records in [("events.jsonl", [reading(1, "9", 1, 2)]),
                                          ("tracks_final.jsonl", [dict(run_id=run, track_id=1)])]:
                        raw = ("\n".join(json.dumps(r) for r in records) + "\n").encode()
                        info = tarfile.TarInfo(f"runs/run/{name}"); info.size = len(raw)
                        archive.addfile(info, io.BytesIO(raw))
            create("run")
            original = path.read_bytes()
            events, tracks, manifest = load_run(path, "run")
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(len(manifest["members"]["events.jsonl"]["sha256"]), 64)
            create("different")
            with self.assertRaisesRegex(ValueError, "identity"):
                load_run(path, "run")


class TestReferenceSplits(unittest.TestCase):
    def episode(self, **kwargs):
        episode = dict(episode_id="A", source_id="camera", run_id="run", start=0, end=20,
                       split="dev", review_status="verified", reviewer="reviewer",
                       selection="systematic_media_time_grid", person_identity_complete=True,
                       physical_person_ids=["person-a"], bibs=["81"])
        episode.update(kwargs)
        return episode

    def test_track_id_is_not_physical_identity(self):
        test = self.episode(split="test", person_identity_complete=False, track_id=999)
        self.assertTrue(any("unknown physical identity" in e for e in validate_splits([test])))

    def test_disjoint_track_ids_do_not_hide_same_person_or_bib(self):
        dev, test = self.episode(track_id=1), self.episode(episode_id="B", split="test", start=300, end=320, track_id=2)
        errors = validate_splits([dev, test])
        self.assertTrue(any("person leakage" in e for e in errors))
        self.assertTrue(any("BIB group leakage" in e for e in errors))

    def test_adjacent_sequences_cannot_be_in_opposite_splits(self):
        dev = self.episode()
        test = self.episode(episode_id="B", split="test", start=49, end=69,
                            physical_person_ids=["other"], bibs=["12"])
        self.assertTrue(any("adjacent" in e for e in validate_splits([dev, test])))
        test["start"], test["end"] = 100, 120
        self.assertEqual(validate_splits([dev, test]), [])

    def test_selected_diagnostics_are_not_an_independent_test(self):
        test = self.episode(split="test", selection="selected_failure")
        self.assertTrue(any("non-independent" in e for e in validate_splits([test])))

    def test_pending_grid_is_deterministic_and_does_not_fabricate_labels(self):
        first = plan_episodes("c", "r", 6600)
        self.assertEqual(first, plan_episodes("c", "r", 6600))
        self.assertTrue(all(e["review_status"] == "pending" and e["split"] == "unassigned" for e in first))
        self.assertEqual(validate_splits(first), [])
        with self.assertRaises(ValueError):
            plan_episodes("c", "r", 6600, width=0)


if __name__ == "__main__":
    unittest.main()
