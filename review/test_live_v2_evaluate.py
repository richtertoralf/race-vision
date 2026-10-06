"""Checks for geometry association and causal timing of frozen-sample evaluation."""
import unittest
from live_v2_evaluate_sample import iou, timing


class TestGeometry(unittest.TestCase):
    def test_late_correct_reading_does_not_erase_early_wrong_output(self):
        result=timing({'wrong':5,'correct':26},'correct',10)
        self.assertTrue(result['had_wrong_output'])
        self.assertFalse(result['in_view'])
        self.assertFalse(result['by_15s'])
        self.assertTrue(result['by_60s'])

    def test_absent_correct_reading_cannot_count_as_late_success(self):
        result=timing({},'correct',10)
        self.assertFalse(result['by_60s'])
        self.assertFalse(result['had_wrong_output'])

    def test_overlap_does_not_equate_nearby_people_or_contained_head_box(self):
        self.assertEqual(iou((0,0,100,300),(0,0,100,300)),1)
        self.assertEqual(iou((0,0,100,300),(110,0,210,300)),0)
        self.assertLess(iou((0,0,100,300),(20,20,80,70)),.5)
        self.assertGreater(iou((0,0,100,300),(5,5,105,305)),.5)


if __name__=='__main__':unittest.main()
