"""Field profiles and monitoring presentation, without model inference."""
import copy
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

from .live import LiveService, main
from .live_config import ConfigError, load, monitoring_url, parse
from .live_state import TrackView
from .monitor import TrackLabel, label_layout, place_panel, render, track_label

ROOT = Path(__file__).resolve().parent.parent


class TestFieldProfiles(unittest.TestCase):
    def test_template_profiles_select_source_and_publish_without_changing_rules(self):
        base = load(ROOT / 'config/race-vision.yml')
        for name in ('start', 'course01', 'finish'):
            config = load(ROOT / 'config/race-vision.yml', name)
            self.assertEqual(config.source.id, name)
            self.assertEqual(config.source.url, f'rtsp://127.0.0.1:8554/{name}-live')
            self.assertEqual(monitoring_url(config), f'rtsp://127.0.0.1:8554/{name}-racevision')
            self.assertEqual(config.analysis, base.analysis)
            self.assertEqual(config.bib, base.bib)
            self.assertEqual(config.scene, base.scene)
            self.assertEqual(config.telemetry, base.telemetry)

    def test_selection_precedence_derivation_and_no_mutation(self):
        data = {'profile': 'start', 'profiles': {
            'start': {'source_url': 'rtsp://localhost/start-live'},
            'finish': {'source_url': 'rtsp://localhost/finish-live'}},
            'monitoring': {'enabled': True}}
        before = copy.deepcopy(data)
        self.assertEqual(parse(data).profile, 'start')
        config = parse(data, profile='finish')
        self.assertEqual(monitoring_url(config), 'rtsp://localhost/finish-racevision')
        self.assertEqual(data, before)
        with self.assertRaises(ConfigError):
            parse(data, profile='missing')

    def test_invalid_profiles_and_feedback_loop_rejected(self):
        for profiles in ([], {'x': {'source_url': 1}},
                         {'x': {'source_url': 'file:///tmp/a'}},
                         {'x': {'source_url': 'rtsp://localhost/a', 'threads': 9}}):
            with self.subTest(profiles=profiles), self.assertRaises(ConfigError):
                parse({'profiles': profiles})
        with self.assertRaises(ConfigError):
            parse({'profile': 'x', 'profiles': {'x': {'source_url': 'rtsp://localhost/a',
                  'monitor_url': 'rtsp://localhost/a'}}, 'monitoring': {'enabled': True}})

    def test_cli_check_passes_selected_profile(self):
        with patch('racevision.live_check.run_check', return_value=0) as check:
            self.assertEqual(main(['check', '--config', 'example.yml', '--profile', 'start']), 0)
            check.assert_called_once_with('example.yml', config_only=False, profile='start')

    def test_status_preserves_provenance_and_redacts_stream_credentials(self):
        config = parse({'profile': 'start', 'profiles': {'start': {
            'source_url': 'rtsp://u:secret@localhost/start-live',
            'monitor_url': 'rtsp://u:secret@localhost/start-racevision'}},
            'monitoring': {'enabled': True}, 'storage': {'dir': './unused'}})
        service = LiveService(config)
        status = service.status()
        self.assertEqual(status['profile'], 'start')
        self.assertEqual(status['source']['id'], 'start')
        self.assertIn('run_id', status['source'])
        self.assertIn('version', status)
        self.assertIn('commit', status)
        self.assertNotIn('secret', str(status))
        self.assertEqual(status['monitoring']['publish_url'], 'rtsp://u:***@localhost/start-racevision')


class TestFieldMonitor(unittest.TestCase):
    def test_compact_evidence_is_read_only_and_uses_actual_counters(self):
        view = TrackView('r', 4039, 1, 10, 1, 'confirmed', (0, 0, 300, 400))
        view.bib = {'leader': '84', 'status': 'plausible'}
        view.attempts = [(2, False), (3, False)]
        before = copy.deepcopy(view)
        label = track_label(view)
        self.assertEqual(label.summary, ['OCR 2/0'])
        self.assertEqual(view, before)
        draw = ImageDraw.Draw(Image.new('RGB', (960, 540)))
        _, lines, _ = label_layout(draw, label, label.bbox, (960, 540), 16)
        self.assertEqual(lines[0], 'T4039  84 ✓')
        self.assertFalse(any('confirmed' in x or 'Athlet' in x for x in lines))

    def test_header_stays_compact_unless_details_enabled(self):
        service = LiveService(parse({'source': {'id': 'finish', 'url': 'rtsp://localhost/a'},
                                     'storage': {'dir': './unused'}}))
        service.state.telemetry.append({'analysis': {'fps': 1.9},
            'tracks': {'active': 7, 'unresolved': 3}, 'live_edge': 12,
            'jobs': {'pending': {'base': 2}, 'pending_tracks': 1,
                     'oldest_pending_s': 1, 'deadline_margin_s': {'15': 14}}})
        text = service._header()
        self.assertIn('Q 2 jobs/1 tracks', text)
        self.assertIn('Tracks 7', text)
        self.assertNotIn('margin', text)
        self.assertEqual(len(text.splitlines()), 2)

    def test_publisher_stop_interrupts_process_and_joins_threads(self):
        from unittest.mock import Mock
        from .monitor import MonitorPublisher
        publisher = MonitorPublisher('rtsp://localhost/out', 10, 960)
        publisher._proc = Mock()
        publisher._proc.poll.return_value = None
        publisher._threads = [Mock(), Mock()]
        publisher.stop()
        publisher._proc.terminate.assert_called_once_with()
        for thread in publisher._threads:
            thread.join.assert_called_once_with(timeout=5)
        self.assertTrue(publisher._stop.is_set())

    def test_edges_short_and_long_numbers_keep_panel_and_text_inside_image(self):
        draw = ImageDraw.Draw(Image.new('RGB', (320, 180)))
        for bbox in ((-30,-20,90,100), (290,0,340,100), (0,160,90,200),
                     (100,0,230,50), (319,179,325,185)):
            for number in ('1', '01234567890123456789'):
                label = TrackLabel(123456, bbox, 'confirmed', number, 'unresolved')
                panel, lines, font = label_layout(draw, label, bbox, (320,180), 16)
                self.assertTrue(0 <= panel[0] <= panel[2] <= 320)
                self.assertTrue(0 <= panel[1] <= panel[3] <= 180)
                self.assertIn(number, '\n'.join(lines))
                bound = draw.multiline_textbbox((0,0), '\n'.join(lines), font=font, spacing=2)
                self.assertLessEqual(bound[2]-bound[0]+6, panel[2]-panel[0])

    def test_neighbouring_labels_prefer_non_overlapping_positions(self):
        first = (12,12,112,40)
        second = place_panel((15,12,115,40), (13,10,150,160), (320,180), [first])
        self.assertGreaterEqual(second[1], first[3])
        image = np.zeros((180,320,3), dtype=np.uint8)
        labels = [TrackLabel(i, (10+i*5,10,150,160), 'confirmed', str(i), 'unresolved')
                  for i in range(4)]
        output = render(image, labels, 'profile: finish', 320)
        self.assertEqual(output.shape, image.shape)
        self.assertGreater(np.count_nonzero(output), 0)


if __name__ == '__main__':
    unittest.main()
