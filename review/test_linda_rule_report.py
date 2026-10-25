"""An unreviewed leader or a later announcement cannot inherit a visual label."""

import json
import tempfile
import unittest
from pathlib import Path

from review.linda_replay import write_csv
from review.linda_rule_report import summarize


class TestRuleReport(unittest.TestCase):
    def test_fixed_labels_do_not_cover_other_leaders_or_later_declarations(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            policies = {name: {"counts": {"replayed_plausible_events": 2},
                               "timing": {"checkpoint_cpu_s": 0}} for name in ("v3", "other")}
            (folder / "summary.json").write_text(json.dumps({"policies": policies}))
            row = dict(case_id="A", sampled_number_plausible="True", original_visual_verdict="korrekt", status="plausible", track_id=1, sampled_ocr="84")
            write_csv(folder / "v3-diagnostics.csv", [row])
            write_csv(folder / "other-diagnostics.csv", [{**row, "sampled_number_plausible": "False"}])
            write_csv(folder / "other-declaration-comparison.csv", [
                dict(change="retained", delay_s=3), dict(change="added", delay_s=None)])
            write_csv(folder / "v3-declarations.csv", [dict(track_id=1, leader="84", known_at=10)])
            write_csv(folder / "other-declarations.csv", [dict(track_id=1, leader="84", known_at=13)])
            report = summarize(folder)
            self.assertEqual(report["policies"]["other"]["fixed_correct"], 0)
            self.assertEqual(report["policies"]["other"]["other_plausible_leader_not_visually_classified"], 1)
            self.assertEqual(report["policies"]["other"]["lost_correct_case_ids"], ["A"])
            self.assertEqual(report["policies"]["other"]["baseline_correct_case_first_announcements"][0]["delay_s"], 3)
            self.assertIsNone(report["quality_metrics"])


if __name__ == "__main__":
    unittest.main()
