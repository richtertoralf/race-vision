"""Generic evidence invariants for the predeclared offline alternatives."""

import dataclasses
import unittest

from racevision.bib_track import NumberReading, PLAUSIBLE, UNRESOLVED
from review.linda_aggregation_rules import EarlierFragments, ExactScores, FrameVotes, policies


def reading(number, t, score=.9):
    return NumberReading(1, number, score, t, t + .2, 1, 0, "query_person", "fixture")


def state(rule, rows, as_of=100):
    return rule.state(1, rows, [(r.known_at, True) for r in rows], as_of)


class TestAlternativeEvidence(unittest.TestCase):
    def test_exact_ablation_separates_score_margin_from_extra_frame_veto(self):
        rows = [reading("8641", 1, .99), reading("864", 2, .9), reading("8641", 3, .99)]
        self.assertEqual(state(ExactScores(), rows).status, PLAUSIBLE)
        self.assertEqual(state(policies()["exact_v4_experimental"], rows).status, UNRESOLVED)

    def test_frame_vote_does_not_treat_confidence_as_repeated_evidence(self):
        rows = [reading("84", 1, .55), reading("84", 2, .55), reading("85", 3, .99)]
        self.assertEqual(state(FrameVotes(), rows).status, PLAUSIBLE)
        self.assertEqual(state(ExactScores(), rows).status, UNRESOLVED)
        many_duplicates = [reading("84", 1) for _ in range(20)]
        self.assertEqual(state(FrameVotes(), many_duplicates).status, UNRESOLVED)

    def test_completion_is_directional_in_media_time(self):
        rule = EarlierFragments()
        forward = state(rule, [reading("64", 1), reading("864", 2)])
        backward = state(rule, [reading("864", 1), reading("64", 2)])
        self.assertEqual((forward.leader, forward.status), ("864", PLAUSIBLE))
        self.assertEqual(backward.status, UNRESOLVED)

    def test_shared_fragment_does_not_choose_between_two_full_numbers(self):
        rows = [reading("64", 1), reading("864", 2), reading("764", 3)]
        s = state(EarlierFragments(), rows)
        self.assertIsNone(s.leader)
        self.assertEqual(s.status, UNRESOLVED)

    def test_single_extra_digit_cannot_hide_many_exact_short_readings(self):
        rows = [reading("64", float(i)) for i in range(5)] + [reading("864", 6)]
        self.assertEqual(state(EarlierFragments(), rows).leader, "64")

    def test_all_policies_preserve_brief_exact_short_numbers_and_causality(self):
        for name, rule in policies().items():
            for number in ("6", "24"):
                with self.subTest(policy=name, number=number):
                    rows = [reading(number, 1), reading(number, 1.03)]
                    self.assertEqual(state(rule, rows).status, PLAUSIBLE)
                    before = state(rule, rows, as_of=1.21).to_dict()
                    rows += [reading("9876", 2)]
                    self.assertEqual(state(rule, rows, as_of=1.21).to_dict(), before)

    def test_digit_permutation_does_not_change_decisions(self):
        table = str.maketrans("0123456789", "9753108642")
        rows = [reading("64", 1), reading("864", 2), reading("864", 3), reading("9", 4)]
        renamed = [dataclasses.replace(r, number=r.number.translate(table)) for r in rows]
        for name, rule in policies().items():
            with self.subTest(policy=name):
                original, changed = state(rule, rows), state(rule, renamed)
                self.assertEqual(original.status, changed.status)
                self.assertEqual(None if original.leader is None else original.leader.translate(table), changed.leader)


if __name__ == "__main__":
    unittest.main()
