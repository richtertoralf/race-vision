"""Protect incomplete references and per-surface counts from misleading totals."""

import unittest

from review.linda_detector_evaluate import evaluate_image, match


def item(bibs=(), complete=True):
    return dict(image_id='E/person',case_id='E',subset='extension29',mode='person',
        group_id='person1',window_kind='person',tags=[],bibs=list(bibs),
        non_bib_objects=[],complete_annotation=complete,target_visible_fraction=1)


def bib(box, owner='query_person', fraction=1):
    return dict(box=box,owner=owner,visible_fraction=fraction)


class TestDetectorEvaluation(unittest.TestCase):
    def test_one_proposal_cannot_recall_two_overlapping_people(self):
        gt=[bib([0,0,10,10]),bib([1,0,11,10],'other_person')]
        matched,_=match(gt,[dict(box=[0,0,10,10],score=.9)],.5)
        self.assertEqual(len(matched),1)

    def test_unannotated_positive_is_not_reported_as_non_bib(self):
        result=evaluate_image(item([bib([0,0,10,10])],complete=False),
            [dict(box=[30,30,40,40],score=.9)],.25)
        self.assertEqual(result['reference_relations'],{'unreviewed_positive_region':1})

    def test_partial_neighbor_is_known_bib_but_not_full_recall_target(self):
        result=evaluate_image(item([bib([0,0,3,10],'other_person',.3)]),
            [dict(box=[0,0,3,10],score=.9)],.25)
        self.assertEqual(result['all_eligible_targets'],0)
        self.assertFalse(result['negative_only'])
        self.assertEqual(result['reference_relations'],{'bib_iou50':1})

    def test_plate_is_not_bib_and_scores_are_filtered_before_counting(self):
        ref=item();ref['non_bib_objects']=[dict(box=[0,0,10,10],category='plate')]
        result=evaluate_image(ref,[dict(box=[0,0,10,10],score=.9),
                                  dict(box=[20,20,30,30],score=.1)],.25)
        self.assertTrue(result['negative_only'])
        self.assertEqual(result['reference_relations'],{'non_bib/plate':1})


if __name__=='__main__':unittest.main()
