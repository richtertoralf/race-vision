"""Attribution and track evidence (docs/BIB_EVIDENCE.md); no models, no video."""

import unittest

from .bib_attribution import AMBIGUOUS, NO_PERSON, OTHER_PERSON, QUERY_PERSON, STATIC_TEXT, PersonBox, TorsoAttributor
from .bib_evidence import BibAttempt, BibEvidence, Producer, TextHypothesis
from .bib_track import NO_ATTEMPT, NO_READING, PLAUSIBLE, UNRESOLVED, Aggregation, ExactAggregation, NumberReading, Presence, lookup
from .context import FrameContext

PRODUCER = Producer("fake", "1")


def attempt(track, t, *regions, text="81"):
    evidence = tuple(BibEvidence(r, None, "text", (TextHypothesis(text, 0.9),)) for r in regions)
    return BibAttempt(FrameContext(None, t, 0, None, 1280, 720), track, (0, 0, 1, 1), (0, 0, 8, 8), PRODUCER,
                      evidence, known_at=t + 2.0)


# Person 1 in front (lower edge 600), person 2 behind (lower edge 400), overlapping in x.
FRONT = PersonBox(1, (100, 200, 200, 600))
BEHIND = PersonBox(2, (120, 100, 200, 400))
ON_FRONT_TORSO = (140, 330, 160, 350)     # centre y 340: torso of 1 (15-70 % of 200-600), not of 2 (up to 310)
ON_BOTH_TORSOS = (140, 250, 160, 270)     # centre y 260: torso of both


class TestAttribution(unittest.TestCase):
    def test_static_history_expires_by_knowledge_time(self):
        attributor = TorsoAttributor(history_s=10.0)
        for track in (5, 6, 7):
            attributor.assign(attempt(track, float(track), ON_FRONT_TORSO), [FRONT])
        recent, = attributor.assign(attempt(8, 8.0, ON_FRONT_TORSO), [FRONT])
        self.assertEqual(recent.reason, STATIC_TEXT)
        later, = attributor.assign(attempt(9, 30.0, ON_FRONT_TORSO), [FRONT])
        self.assertNotEqual(later.reason, STATIC_TEXT)
        self.assertEqual(len(attributor._seen["81"]), 1)
        attributor.prune(50.0)
        self.assertEqual(attributor._seen, {})

    def test_query_and_other_person(self):
        attributor = TorsoAttributor()
        own, = attributor.assign(attempt(1, 10.0, ON_FRONT_TORSO), [FRONT, BEHIND])
        self.assertEqual((own.track_id, own.reason), (1, QUERY_PERSON))
        other, = attributor.assign(attempt(2, 11.0, ON_FRONT_TORSO), [FRONT, BEHIND])
        self.assertEqual((other.track_id, other.reason), (1, OTHER_PERSON))

    def test_front_person_wins_unless_too_close(self):
        a, = TorsoAttributor().assign(attempt(2, 10.0, ON_BOTH_TORSOS), [FRONT, BEHIND])
        self.assertEqual((a.track_id, a.candidates), (1, (1, 2)))
        side_by_side = PersonBox(2, (120, 190, 220, 595))
        b, = TorsoAttributor().assign(attempt(2, 10.0, ON_BOTH_TORSOS), [FRONT, side_by_side])
        self.assertEqual((b.track_id, b.reason), (None, AMBIGUOUS))

    def test_no_person(self):
        a, = TorsoAttributor().assign(attempt(1, 10.0, (500, 500, 520, 520)), [FRONT])
        self.assertEqual((a.track_id, a.reason), (None, NO_PERSON))

    def test_static_text_is_causal(self):
        attributor = TorsoAttributor(static_tracks=3)
        sign = (140, 330, 160, 350)
        reasons = [attributor.assign(attempt(track, float(track), sign), [FRONT])[0].reason for track in (5, 6, 7, 8)]
        self.assertEqual(reasons, [OTHER_PERSON] * 3 + [STATIC_TEXT])

    def test_different_numbers_at_the_same_spot_are_not_static(self):
        attributor = TorsoAttributor(static_tracks=3)
        spot = (140, 330, 160, 350)
        reasons = [attributor.assign(attempt(track, float(track), spot, text=str(500 + track)), [FRONT])[0].reason
                   for track in (5, 6, 7, 8)]
        self.assertNotIn(STATIC_TEXT, reasons)

    def test_number_on_shorts_of_a_cut_box_belongs_to_the_person(self):
        cut = PersonBox(1, (100, 400, 200, 720))       # lower edge at the frame border
        a, = TorsoAttributor().assign(attempt(1, 10.0, (140, 660, 160, 680)), [cut])   # 84 % of the box height
        self.assertEqual((a.track_id, a.reason), (1, QUERY_PERSON))


def reading(number, t, score=0.9, track=1):
    return NumberReading(track, number, score, t, t + 2.0, track, 0, QUERY_PERSON, "fake")


class TestTrackEvidence(unittest.TestCase):
    def test_states_before_and_after_late_evidence(self):
        agg = Aggregation()
        attempts = [(t + 2.0, t >= 20) for t in range(0, 24)]
        readings = [reading("81", 20.0), reading("81", 21.0), reading("8", 22.0)]
        early = agg.state(1, readings, attempts, as_of=15.0)
        self.assertEqual((early.status, early.leader, early.attempts), (NO_READING, None, 14))
        late = agg.state(1, readings, attempts, as_of=30.0)
        self.assertEqual((late.status, late.leader), (PLAUSIBLE, "81"))
        partial = next(c for c in late.candidates if c.number == "8")
        self.assertEqual(partial.partial_of, ["81"])
        self.assertAlmostEqual(next(c for c in late.candidates if c.number == "81").support, 2.7)
        self.assertEqual(agg.state(2, [], [], 30.0).status, NO_ATTEMPT)

    def test_a_single_extra_digit_does_not_swallow_a_well_read_number(self):
        readings = [reading("211", float(t)) for t in range(10)] + [reading("4211", 20.0)]
        state = Aggregation().state(1, readings, [(30.0, True)], 40.0)
        self.assertEqual((state.leader, state.status), ("211", PLAUSIBLE))
        self.assertEqual(next(c for c in state.candidates if c.number == "211").partial_of, [])

    def test_a_matching_partial_reading_is_a_second_view(self):
        state = Aggregation().state(1, [reading("513", 10.0), reading("13", 9.5)], [(12.0, True)], 20.0)
        self.assertEqual((state.leader, state.status), ("513", PLAUSIBLE))
        self.assertEqual(next(c for c in state.candidates if c.number == "513").frames, 2)
        alone = Aggregation().state(1, [reading("513", 10.0)], [(12.0, True)], 20.0)
        self.assertEqual(alone.status, UNRESOLVED)

    def test_close_frames_count_once_with_min_separation(self):
        readings = [reading("81", 10.0), reading("81", 10.1)]
        self.assertEqual(Aggregation().state(1, readings, [(12.0, True)], 20.0).status, PLAUSIBLE)
        strict = Aggregation(min_separation=0.5).state(1, readings, [(12.0, True)], 20.0)
        self.assertEqual((strict.status, strict.candidates[0].frames), (UNRESOLVED, 1))

    def test_conflict_keeps_both_and_blocks_plausibility(self):
        agg = Aggregation()
        readings = [reading("112", 10.0), reading("112", 11.0), reading("113", 40.0), reading("113", 41.0)]
        state = agg.state(1, readings, [(12.0, True)], 50.0)
        self.assertEqual(state.status, UNRESOLVED)
        self.assertEqual({c.number for c in state.candidates}, {"112", "113"})

    def test_low_scores_are_ignored(self):
        state = Aggregation(min_score=0.5).state(1, [reading("81", 1.0, score=0.3)], [(3.0, True)], 10.0)
        self.assertEqual(state.status, NO_READING)

    def test_timeline_records_changes_in_knowledge_time(self):
        agg = Aggregation()
        readings = [reading("81", 20.0), reading("81", 21.0)]
        changes = agg.timeline(1, readings, [(22.0, True), (23.0, True)])
        self.assertEqual([(c["known_at"], c["status"]) for c in changes], [(22.0, UNRESOLVED), (23.0, PLAUSIBLE)])
        self.assertEqual(changes[-1]["candidates"], [["81", 2, 1.8]])
        self.assertEqual(changes[-1]["readings"], 2)

    def test_time_machine_projects_late_knowledge_to_earlier_media_time(self):
        agg = Aggregation()
        readings = {1: [reading("81", 20.0), reading("81", 21.0)]}
        attempts = {1: [(22.0, True), (23.0, True)]}
        presences = [Presence(1, 0.0, 22.0), Presence(2, 30.0, 40.0)]
        before, = lookup(5.0, 10.0, presences, agg, readings, attempts)
        self.assertEqual((before["leader"], before["status"]), (None, NO_ATTEMPT))
        after, = lookup(5.0, 25.0, presences, agg, readings, attempts)
        self.assertEqual((after["track_id"], after["leader"], after["status"], after["projected"]), (1, "81", PLAUSIBLE, True))
        self.assertEqual(lookup(35.0, 25.0, presences, agg, readings, attempts)[0]["leader"], None)


class TestExactEvidence(unittest.TestCase):
    def state(self, readings, as_of=100.0):
        return ExactAggregation().state(1, readings, [(r.known_at, True) for r in readings], as_of)

    def test_partial_cannot_confirm_extra_digit(self):
        for full, partial in (("3221", "322"), ("2121", "212")):
            with self.subTest(full=full):
                rows = [reading(full, 1), reading(partial, 2)]
                self.assertEqual(self.state(rows).status, UNRESOLVED)
                self.assertEqual({c.number: c.frames for c in self.state(rows).candidates}, {full: 1, partial: 1})
                self.assertEqual(Aggregation().state(1, rows, [(4, True)], 100).status, PLAUSIBLE)

    def test_linda_07_507_conflict_stays_open(self):
        rows = [reading("07", 1, .999), reading("971", 2, .9322),
                reading("507", 3, .9983), reading("07", 4, .9997)]
        self.assertEqual((self.state(rows).leader, self.state(rows).status), ("07", UNRESOLVED))
        self.assertEqual(Aggregation().state(1, rows, [(6, True)], 100).status, PLAUSIBLE)

    def test_two_extra_digit_frames_do_not_overrule_one_complete_frame(self):
        rows = [reading("3221", 1, .99), reading("322", 2, .9), reading("3221", 3, .99)]
        self.assertEqual(self.state(rows).status, UNRESOLVED)

    def test_brief_one_and_two_digit_bibs_are_allowed(self):
        for number in ("7", "13", "07", "513"):
            with self.subTest(number=number):
                rows = [reading(number, 1), reading(number, 1.03)]
                state = self.state(rows)
                self.assertEqual((state.leader, state.status), (number, PLAUSIBLE))
        # Leading zero is not universally invalid: no event-specific rule here.

    def test_duplicate_hypotheses_in_one_frame_cannot_inflate_support(self):
        rows = [reading("81", 1) for _ in range(10)] + [reading("82", 2)]
        state = self.state(rows)
        self.assertIsNone(state.leader)
        self.assertEqual({c.number: (c.frames, c.support) for c in state.candidates},
                         {"81": (1, .9), "82": (1, .9)})

    def test_later_exact_support_does_not_change_earlier_snapshot(self):
        rows = [reading("2121", 1, .8), reading("212", 2)]
        before = self.state(rows, as_of=4).to_dict()
        rows += [reading("212", 3), reading("212", 4)]
        self.assertEqual(self.state(rows, as_of=4).to_dict(), before)
        after = self.state(rows)
        self.assertEqual((after.leader, after.status), ("212", PLAUSIBLE))

    def test_no_attempt_and_no_reading_contract_is_preserved(self):
        self.assertEqual(ExactAggregation().state(1, [], [], 0).status, NO_ATTEMPT)
        self.assertEqual(ExactAggregation().state(1, [], [(0, False)], 0).status, NO_READING)
        self.assertEqual(Aggregation().producer.version, "3")
        self.assertEqual(ExactAggregation().producer.version, "4-experimental")


if __name__ == "__main__":
    unittest.main()
