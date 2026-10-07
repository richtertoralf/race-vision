"""Fast reader configuration and full-frame coordinate preservation."""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
import numpy as np
from .bib_evidence import BibQuery
from .context import FrameContext, SourceContext
from .doctr_reader import FastDoctrSpotter, torso_query


class TestFastDoctrReader(unittest.TestCase):
    def query(self, person=(110, 60, 170, 240), crop=(100, 50, 180, 250)):
        frame = FrameContext(SourceContext('cam', 'run'), 12.5, 3, 7, 1280, 720, 'source_pts')
        x1, y1, x2, y2 = crop
        return BibQuery(frame, 4, person, crop,
                        np.arange((y2-y1)*(x2-x1)*3, dtype=np.uint8).reshape(y2-y1, x2-x1, 3))

    def test_torso_geometry_and_owned_pixels(self):
        query = self.query()
        result = torso_query(query)
        self.assertEqual(result.crop_bbox, (113, 87, 167, 213))
        self.assertEqual((result.frame, result.track_id, result.person_bbox),
                         (query.frame, query.track_id, query.person_bbox))
        np.testing.assert_array_equal(result.pixels, query.pixels[37:163, 13:67])
        self.assertFalse(np.shares_memory(result.pixels, query.pixels))

    def test_clipped_person_and_empty_crop(self):
        result = torso_query(self.query(person=(80, 20, 190, 280)))
        self.assertEqual(result.crop_bbox, (100, 59, 180, 241))
        with self.assertRaisesRegex(ValueError, 'empty torso'):
            torso_query(self.query(person=(500, 500, 600, 600)))

    def test_factory_and_evidence_coordinates(self):
        resize = NS(size=(1024, 1024), output_size=(1024, 1024))
        word = NS(geometry=((0, 0), (1, 1)), value='104', confidence=.99)
        model = unittest.mock.Mock()
        model.det_predictor = NS(pre_processor=NS(resize=resize))
        model.return_value = NS(pages=[NS(blocks=[NS(lines=[NS(words=[word])])])])
        with patch('doctr.models.ocr_predictor', return_value=model) as factory:
            from .live import build_extractor
            reader = build_extractor('doctr')
        self.assertIsInstance(reader, FastDoctrSpotter)
        factory.assert_called_once_with(det_arch='db_mobilenet_v3_large', reco_arch='parseq', pretrained=True)
        self.assertEqual((resize.size, resize.output_size), ((384,384), (384,384)))
        attempt, = reader.extract([self.query()])
        self.assertEqual(attempt.crop_bbox, (113, 87, 167, 213))
        self.assertEqual(attempt.evidence[0].region, (113, 87, 167, 213))
        self.assertEqual(attempt.evidence[0].hypotheses[0].text, '104')
        self.assertEqual(attempt.producer.settings['torso_y'], [.15, .85])
        self.assertEqual(attempt.producer.version, 'field_v1')
