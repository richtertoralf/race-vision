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

class TestCompetitionMonitor(unittest.TestCase):
    def test_alpha_background_preserves_underlying_pixels(self):
        import numpy as np
        from .monitor import render
        image = np.full((540,960,3), 200, dtype=np.uint8)
        label = TrackLabel(27,(100,100,400,450),'confirmed','136','plausible',summary=['OCR 7/4'])
        translucent = render(image,[label],'',960,background_opacity=0.5)
        opaque = render(image,[label],'',960,background_opacity=1)
        clear = render(image,[label],'',960,background_opacity=0)
        # Inside the panel, away from border/text; background carries information.
        self.assertTrue(90 < translucent[104,104,0] < 120)
        self.assertEqual(opaque[104,104,0],12)
        self.assertEqual(clear[104,104,0],200)
        self.assertEqual(translucent[500,500,0],200)

    def test_normal_view_keeps_counters_even_for_tiny_box(self):
        draw = ImageDraw.Draw(Image.new('RGB',(960,540)))
        for box in ((955,535,970,550),(1,0,40,30),(100,100,150,400)):
            label = TrackLabel(191,box,'provisional','84','unresolved',summary=['OCR 5/2'])
            panel,lines,font = label_layout(draw,label,box,(960,540),16)
            self.assertIn('OCR 5/2',lines)
            self.assertIn('84','\n'.join(lines))
            self.assertNotIn('vorl.','\n'.join(lines))
            self.assertLessEqual(panel[2],960)
            self.assertLessEqual(panel[3],540)
            self.assertGreaterEqual(font.size,12)

    def test_long_track_details_use_first_transition_not_latest_bib_known_at(self):
        view=TrackView('r',31,0,40,0,'confirmed',(100,100,400,500))
        view.bib={'leader':'136','status':'plausible','known_at':39}
        view.bib_timeline=[{'leader':'136','status':'unresolved','known_at':10},
                           {'leader':'136','status':'plausible','known_at':12},
                           {'leader':'136','status':'plausible','known_at':39}]
        before=copy.deepcopy(view)
        label=track_label(view)
        self.assertIn('Alter 40.0s',label.details)
        self.assertIn('Track: confirmed',label.details)
        self.assertIn('Erstmals plausibel 12.00s',label.details)
        self.assertFalse(any('39.00s' in text for text in label.details))
        draw=ImageDraw.Draw(Image.new('RGB',(960,540)))
        _,normal,_=label_layout(draw,label,label.bbox,(960,540),16)
        _,details,_=label_layout(draw,label,label.bbox,(960,540),16,True)
        self.assertNotIn('Alter 40.0s',normal)
        self.assertIn('Alter 40.0s',details)
        self.assertIn('Track: confirmed',details)
        self.assertEqual(view,before)

    def test_opacity_and_font_configuration_validation(self):
        from .live_config import parse,ConfigError
        for key,value in [('background_opacity',-0.1),('background_opacity',1.1),
                          ('background_opacity',float('nan')),('font_size',10),('font_size',29)]:
            with self.subTest(key=key,value=value),self.assertRaises(ConfigError):
                parse({'source':{'id':'a','url':'rtsp://localhost/a'},'monitoring':{key:value}})

    def test_status_colors_and_dense_edge_rendering_in_both_modes(self):
        import numpy as np
        from .monitor import render,STATUS_COLORS
        self.assertNotEqual(STATUS_COLORS['no_attempt'],STATUS_COLORS['no_reading'])
        self.assertNotEqual(STATUS_COLORS['unresolved'],STATUS_COLORS['plausible'])
        image=np.full((540,960,3),180,dtype=np.uint8)
        boxes=[(-20,-20,200,400),(750,-30,980,350),(-20,400,130,600),
               (935,510,970,560),(100,80,300,450),(120,80,330,450)]
        labels=[TrackLabel(i,box,'confirmed',None if i%3==0 else '136',
                          ['no_attempt','unresolved','plausible'][i%3],
                          details=['Alter 40.0s','OCR: 7 / Les.: 4'],summary=['OCR 7/4'])
                for i,box in enumerate(boxes)]
        for detailed in (False,True):
            result=render(image,labels,'START | 2 fps | Tracks 6 | ? 2 | Q 4\nrun example',960,detailed=detailed)
            self.assertEqual(result.shape,image.shape)
            self.assertGreater(np.count_nonzero(result != image),0)


if __name__ == '__main__':
    unittest.main()
