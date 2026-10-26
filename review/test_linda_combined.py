"""Causal confirmation and precision regressions for the isolated joint benchmark."""

import unittest
from dataclasses import replace

from racevision.bib_evidence import BibAttempt,BibEvidence,Producer,TextHypothesis
from racevision.bib_track import Aggregation,NumberReading
from review.linda_combined_components import ExactScores,AnchoredExact
from review.linda_combined_run import exact_attempt
from review.linda_combined_evaluate import classify


def reading(n,t,known=None):
    return NumberReading(1,n,.99991,t,t if known is None else known,1,0,'query_person','test')


class TestJointEvidence(unittest.TestCase):
    def test_partial_cannot_be_a_second_exact_confirmation(self):
        rows=[reading('3221',1),reading('322',2)]
        self.assertEqual(Aggregation().state(1,rows,[(2,True)],3).status,'plausible')
        self.assertEqual(ExactScores().state(1,rows,[(2,True)],3).status,'unresolved')

    def test_short_single_and_two_digit_bibs_keep_two_quick_exact_views(self):
        for n in ['1','4','13','62']:
            rows=[reading(n,1),reading(n,1.05)]
            self.assertEqual(ExactScores().state(1,rows,[(1.05,True)],2).status,'plausible')

    def test_future_or_different_number_anchor_cannot_confirm_fallback(self):
        anchors={(1,'13'):[4]};rule=AnchoredExact(anchors)
        rows=[reading('13',1),reading('13',2)]
        self.assertEqual(rule.state(1,rows,[(2,True)],3).status,'unresolved')
        self.assertEqual(rule.state(1,rows,[(2,True)],4).status,'plausible')
        anchors[(1,'14')]=[1]
        self.assertEqual(rule.state(1,[reading('1',1),reading('1',2)],[(2,True)],4).status,'unresolved')

    def test_partial_single_digit_is_not_a_correct_printed_bib(self):
        reference={'state':'readable_paper','observed_bib':'324'}
        self.assertEqual(classify({'media_time':10,'bib':'4'},reference),('false','partial_reading'))
        self.assertEqual(classify({'media_time':10,'bib':'0324'},reference),('false','extra_digit'))

    def test_mixed_track_reference_is_not_backprojected(self):
        reference={'state':'readable_paper','observed_bib':'312','valid_from_media_time':10}
        self.assertEqual(classify({'media_time':9,'bib':'312'},reference)[0],'unknown')
        self.assertEqual(classify({'media_time':10,'bib':'312'},reference)[0],'correct')
        self.assertEqual(classify({'media_time':10,'bib':'312'},None)[0],'unknown')

    def test_cache_does_not_round_a_score_or_crop_boundary(self):
        a=BibAttempt(None,1,(.049,0,100.049,200),(0,0,120,220),Producer('test','1'),
            (BibEvidence((.049,1.23456,30.12345,20.9876),None,'text',(TextHypothesis('13',.99991),)),))
        restored=BibAttempt.from_dict(exact_attempt(a))
        self.assertEqual(restored,a)


if __name__=='__main__':unittest.main()
