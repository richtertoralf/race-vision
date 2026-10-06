"""Monitoring evidence snapshots and label placement at clipped image edges."""
import copy
import unittest

from PIL import Image, ImageDraw

from .live_state import TrackView
from .monitor import TrackLabel, label_layout, track_label


class TestMonitorEvidence(unittest.TestCase):
    def test_evidence_uses_existing_knowledge_and_skips_vote_only_changes(self):
        view = TrackView('r', 42, 10, 15, 10.2, 'confirmed', (100, 0, 300, 400))
        view.attempts = [(12, False), (13, True)]
        view.bib = {'leader': '7', 'status': 'plausible',
                    'candidates': [{'number': '7', 'frames': 2, 'support': 1.8}]}
        view.bib_timeline = [
            {'leader': '7', 'status': 'unresolved', 'known_at': 13},
            {'leader': '7', 'status': 'unresolved', 'known_at': 13.5},
            {'leader': '7', 'status': 'plausible', 'known_at': 14}]
        view.scene_events = [{'kind': 'cross', 'name': 'finish', 'media_time': 12.3, 'direction': 1}]
        before = copy.deepcopy(view)
        label = track_label(view)
        self.assertEqual(view, before)
        self.assertIn('CROSS: ✓ finish', label.details)
        self.assertIn('12.30s (+1)', label.details)
        self.assertIn('bekannt 13.00s: 7 ? [unresolved]', label.details)
        self.assertIn('bekannt 14.00s: 7 ✓ [plausible]', label.details)
        self.assertFalse(any('13.50s' in row for row in label.details))
        self.assertIn('Bilder 2  Stütze 1.80', label.details)

    def test_no_absence_or_occlusion_inferred_from_failed_ocr(self):
        view = TrackView('r', 1, 0, 2, 0, 'provisional', (0, 0, 100, 200))
        view.bib = {'leader': None, 'status': 'no_reading'}
        label = track_label(view)
        self.assertIn('OCR bisher ohne Ziffernlesung', label.details)
        self.assertNotIn('CROSS: —', label.details)
        self.assertIn('CROSS: —', track_label(view, crossing_enabled=True).details)
        view.ended = True
        self.assertIn('Track beendet / BIB ungelöst', track_label(view).details)

    def test_labels_fit_clipped_boxes_or_remain_visible_for_tiny_boxes(self):
        image = Image.new('RGB', (960, 540))
        draw = ImageDraw.Draw(image)
        boxes = [(100, -50, 350, 500), (780, 0, 1100, 400),
                 (-50, 250, 200, 700), (955, 535, 970, 550), (400, 0, 455, 250)]
        for box in boxes:
            with self.subTest(box=box):
                label = TrackLabel(2052, box, 'confirmed', '567', 'plausible')
                panel, lines, font = label_layout(draw, label, box, image.size, 16)
                self.assertGreaterEqual(panel[0], 0)
                self.assertGreaterEqual(panel[1], 0)
                self.assertLessEqual(panel[2], image.width)
                self.assertLessEqual(panel[3], image.height)
                text = '\n'.join(lines)
                self.assertIn('T2052', text)
                self.assertIn('567', text)
                bound = draw.multiline_textbbox((0, 0), text, font=font, spacing=2)
                self.assertLessEqual(bound[2]-bound[0], panel[2]-panel[0]-6)
                self.assertLessEqual(bound[3]-bound[1], panel[3]-panel[1]-6)
                if box[2]-max(0, box[0]) >= 150 and min(540, box[3])-max(0, box[1]) >= 100:
                    self.assertGreaterEqual(panel[0], max(0,box[0]))
                    self.assertGreaterEqual(panel[1], max(0,box[1]))
                    self.assertLessEqual(panel[2], min(960,box[2]))
                    self.assertLessEqual(panel[3], min(540,box[3]))


if __name__ == '__main__':
    unittest.main()
