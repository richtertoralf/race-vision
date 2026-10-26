"""Synthetic geometry checks for the unfinished offline detector harness."""

import unittest

import numpy as np

from review.linda_detector_compare import decode_yolo, letterbox


class TestDetectorGeometry(unittest.TestCase):
    def test_letterbox_keeps_rgb_channels_and_records_padding(self):
        pixels = np.zeros((100, 200, 3), np.uint8)
        pixels[:, :, 0] = 255
        blob, scale, pad = letterbox(pixels)
        self.assertEqual(blob.shape, (1, 3, 640, 640))
        self.assertEqual((scale, pad), (3.2, (0, 160)))
        self.assertEqual(float(blob[0, 0, 200, 200]), 1)
        self.assertEqual(float(blob[0, 2, 200, 200]), 0)

    def test_decode_unpads_scales_and_suppresses_duplicate_boxes(self):
        output = np.zeros((1, 5, 8400), np.float32)
        output[0, :, 0] = [320, 320, 64, 32, .9]
        output[0, :, 1] = [320, 320, 64, 32, .8]
        rows = decode_yolo(output, 2, (0, 0), 640, 640)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["box"], [144, 152, 176, 168])

    def test_decode_rejects_wrong_model_shape(self):
        with self.assertRaisesRegex(ValueError, "unexpected"):
            decode_yolo(np.zeros((1, 6, 8400)), 1, (0, 0), 640, 640)

    def test_degenerate_and_below_threshold_boxes_are_not_proposals(self):
        output = np.zeros((1, 5, 8400), np.float32)
        output[0, :, 0] = [320, 320, 0, 32, .9]
        output[0, :, 1] = [320, 320, 32, 32, .001]
        self.assertEqual(decode_yolo(output, 1, (0, 0), 640, 640), [])


if __name__ == "__main__":
    unittest.main()
