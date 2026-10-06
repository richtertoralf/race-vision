"""Meaningful causal checks for test variants, recorder and rendering helpers."""
import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from racevision.bib_track import PLAUSIBLE, UNRESOLVED
from racevision.test_bib_track import reading
from racevision.bib_evidence import BibQuery
from racevision.monitor import STATUS_COLORS, TrackLabel, label_text
from live_v2_variants import Exact2, torso_query

class TestVariants(unittest.TestCase):
    def test_partial_does_not_confirm_and_future_extension_is_not_visible(self):
        rows = [reading('13', 1), reading('513', 2), reading('13', 3)]
        agg = Exact2()
        state = agg.state(1, rows, [(3, True)], 3.1)
        self.assertEqual((state.leader, state.status), ('13', UNRESOLVED))
        state = agg.state(1, rows, [(3, True)], 5.1)
        self.assertEqual((state.leader, state.status), ('513', UNRESOLVED))
        rows.append(reading('513', 4))
        self.assertEqual(agg.state(1, rows, [(3, True)], 6.1).status, PLAUSIBLE)

    def test_same_length_competitor_requires_double_exact_frames(self):
        rows = [reading('81', 1), reading('81', 2), reading('82', 3), reading('82', 4)]
        self.assertEqual(Exact2().state(1, rows, [(3, True)], 10).status, UNRESOLVED)

    def test_torso_preserves_original_pixel_and_coordinate_mapping(self):
        pixels = np.arange(120 * 80 * 3, dtype=np.int32).reshape(120, 80, 3)
        query = BibQuery(None, 1, (110, 210, 150, 310), (100, 200, 180, 320), pixels)
        cut = torso_query(query)
        self.assertEqual(cut.crop_bbox, (112, 225, 148, 295))
        np.testing.assert_array_equal(cut.pixels, pixels[25:95, 12:48])

    def test_monitor_colors_and_missing_leader(self):
        self.assertEqual(STATUS_COLORS['no_attempt'], STATUS_COLORS['no_reading'])
        self.assertGreater(STATUS_COLORS['unresolved'][0], STATUS_COLORS['unresolved'][1])
        self.assertEqual(label_text(TrackLabel(3, (0, 0, 2, 2), 'confirmed', None, 'unresolved')), 'T3  BIB: — ?')


class TestRecorder(unittest.TestCase):
    def test_cursor_drains_all_pages_and_detects_gap(self):
        from unittest.mock import patch
        from live_v2_record import capture_events
        pages = [dict(events=[{'sequence': 1}], next='e:1', epoch='e', gap=False, reset=False, more=True),
                 dict(events=[{'sequence': 2}], next='e:2', epoch='e', gap=False, reset=False, more=False)]
        saved = []
        checkpoint = {}
        with patch('live_v2_record.get_json', side_effect=pages) as get:
            capture_events('http://local', checkpoint, lambda kind, body: saved.append(body))
        self.assertEqual(checkpoint['sequence'], 2)
        self.assertIn('since=e%3A1', get.call_args_list[1].args[1])
        with patch('live_v2_record.get_json', return_value={**pages[1], 'gap': True}):
            with self.assertRaisesRegex(RuntimeError, 'gap/reset'):
                capture_events('http://local', checkpoint, lambda kind, body: None)

    def test_causal_geometry_uses_only_supplied_state(self):
        from live_v2_render import labels_at
        obs = [{'track_id': 1, 'bbox': [0, 0, 10, 20], 'state': 'confirmed'}]
        self.assertEqual(labels_at(obs, {})[0].status, 'no_attempt')
        self.assertEqual(labels_at(obs, {1: {'status': 'unresolved', 'leader': '81'}})[0].leader, '81')

if __name__ == '__main__':
    unittest.main()
