"""Surface-probe geometry and annotation scope, without model inference."""

import unittest

import numpy as np

from review.linda_surface_probe import contour_proposals, coverage, evaluate


class TestSurfaceProbe(unittest.TestCase):
    def test_text_coverage_is_not_surface_iou(self):
        self.assertEqual(coverage((10, 10, 20, 20), (0, 0, 100, 100)), 1.0)
        self.assertEqual(coverage((10, 10, 20, 20), (15, 0, 30, 30)), .5)
        self.assertEqual(coverage((10, 10, 20, 20), (30, 30, 40, 40)), 0.0)

    def test_contour_method_works_on_clean_rectangle_but_not_blank_image(self):
        pixels = np.zeros((100, 100, 3), dtype=np.uint8)
        self.assertEqual(contour_proposals(pixels), [])
        pixels[30:60, 20:80] = 255
        self.assertTrue(contour_proposals(pixels))

    def test_positive_unannotated_regions_are_not_automatically_false(self):
        references = {"P": dict(state="target_bib_visible", crop_origin=(100, 100), boxes=[[10, 10, 30, 30]]),
                      "N": dict(state="no_bib_visible", crop_origin=(0, 0), boxes=[])}
        cases = {"P": {"event": {"region": [115, 115, 120, 120]}},
                 "N": {"event": {"region": [10, 10, 15, 15]}}}
        predictions = [dict(case_id="P", method="existing_localizer", mode="crop", wall_s=.3,
                            predictions=[dict(box=[110, 110, 130, 130], score=.5),
                                         dict(box=[200, 200, 220, 220], score=.5)]),
                       dict(case_id="N", method="existing_localizer", mode="crop", wall_s=.3,
                            predictions=[dict(box=[0, 0, 20, 20], score=.5)])]
        result = evaluate(predictions, references, cases)["existing_localizer/crop"]
        self.assertEqual(result["target_hits_iou50"], 1)
        self.assertEqual(result["negative_proposals"], 1)
        self.assertEqual(result["positive_text_regions_supported"], 1)
        self.assertEqual(result["negative_text_regions_supported"], 1)
        self.assertIsNone(result["details"][0]["negative_proposal_count"])

    def test_low_score_proposal_does_not_pass_existing_operating_point(self):
        ref = {"N": dict(state="no_bib_visible", crop_origin=(0, 0), boxes=[])}
        cases = {"N": {"event": {"region": [5, 5, 10, 10]}}}
        pred = [dict(case_id="N", method="existing_localizer", mode="crop", wall_s=.3,
                     predictions=[dict(box=[0, 0, 20, 20], score=.09)])]
        self.assertEqual(evaluate(pred, ref, cases)["existing_localizer/crop"]["negative_proposals"], 0)


if __name__ == "__main__":
    unittest.main()
