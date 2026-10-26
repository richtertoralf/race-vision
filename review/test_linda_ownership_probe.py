"""Regressions for distinct object and owner evidence in the offline probe."""

import unittest

from racevision.bib_attribution import PersonBox
from racevision.bib_evidence import BibAttempt,BibEvidence,Producer
from racevision.context import FrameContext
from review.linda_ownership_probe import decide


def attempt(region,query=2):
    return BibAttempt(FrameContext(None,1,0,None,1280,720),query,(0,0,1,1),
        (0,0,1280,720),Producer('test','1'),(BibEvidence(region,None,'text'),))


class TestOwnershipProbe(unittest.TestCase):
    def test_foreground_box_cannot_resolve_ownership_competition(self):
        people=[PersonBox(1,(100,100,300,700)),PersonBox(2,(150,150,250,400))]
        decisions,baseline,_=decide(attempt((180,250,200,270)),people,[(180,250,200,270)])
        self.assertEqual(baseline.candidates,(1,2))
        self.assertEqual(decisions['baseline'],1)
        self.assertIsNone(decisions['object_and_unique'])

    def test_single_holder_does_not_reject_background_plate(self):
        decisions,_,_=decide(attempt((180,250,200,270)),[PersonBox(2,(100,100,300,700))],[])
        self.assertEqual(decisions['unique_holder'],2)
        self.assertIsNone(decisions['object_support'])

    def test_false_object_proposal_is_still_not_an_owner_proof(self):
        region=(180,250,200,270)
        decisions,_,_=decide(attempt(region),[PersonBox(2,(100,100,300,700))],[region])
        # A detector false positive can pass both simplistic gates.
        self.assertEqual(decisions['object_and_unique'],2)

    def test_lower_leg_region_is_not_silently_excluded(self):
        region=(180,650,200,680)
        decisions,_,_=decide(attempt(region),[PersonBox(2,(100,100,300,700))],[region])
        self.assertEqual(decisions['object_and_unique'],2)


if __name__=='__main__':unittest.main()
