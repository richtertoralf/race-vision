"""Meaningful safeguards for ski-start capture budgets and frozen-image evidence."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np

from racevision.context import FrameContext,SourceContext
from racevision.moments import CapturePolicy,MomentStore
from racevision.scheduler import Scheduler
from racevision.bib_evidence import BibAttempt,BibEvidence,Producer
from ski_start_flow import SkiStartFlow,MaskedV7,mask_overlay
from live_v2_variants import V7


class TestSkiStart(unittest.TestCase):
    def make(self,root):return SkiStartFlow(CapturePolicy(),MomentStore(),Scheduler(),output=root)
    def person(self,t):return [(1,(390,140,650,710),FrameContext(SourceContext('test','run'),t,int(t*50),int(t*50),1280,720))]

    def test_broadcast_mask_does_not_change_tracking_input(self):
        image=np.full((720,1280,3),255,np.uint8);masked=mask_overlay(image)
        self.assertTrue(np.all(image==255));self.assertTrue(np.all(masked[590,400]==127))
        self.assertTrue(np.all(masked[350,400]==255))

    def test_frozen_scene_never_creates_another_read(self):
        with tempfile.TemporaryDirectory() as root:
            flow=self.make(root);image=np.random.default_rng(1).integers(0,256,(720,1280,3),dtype=np.uint8)
            self.assertEqual(len(flow.capture(0,self.person(0),image)),1)
            for t in (1,2,5,10,50):self.assertEqual(flow.capture(t,self.person(t),image),[])
            self.assertEqual(flow._selected[1],1)

    def test_selected_moment_delivers_real_pixels_to_reader(self):
        from racevision.moments import decode_pixels
        with tempfile.TemporaryDirectory() as root:
            flow=self.make(root)
            image=np.full((720,1280,3),180,np.uint8)
            moment=flow.capture(0,self.person(0),image)[0]
            self.assertIsNone(moment.image_ref)
            self.assertIsNotNone(moment.pixels)
            pixels=decode_pixels(moment.pixels)
            self.assertGreater(float(pixels.mean()),100)

    def test_moving_background_does_not_make_same_torso_independent(self):
        with tempfile.TemporaryDirectory() as root:
            flow=self.make(root);image=np.full((720,1280,3),20,np.uint8)
            self.assertEqual(len(flow.capture(0,self.person(0),image)),1)
            other=image.copy();other[:200,:300]=200
            self.assertEqual(flow.capture(1,self.person(1),other),[])
            self.assertEqual(flow._selected[1],1)

    def test_distinct_views_are_bounded_and_forgetting_releases_state(self):
        with tempfile.TemporaryDirectory() as root:
            flow=self.make(root)
            for i in range(25):
                image=np.full((720,1280,3),i*8,np.uint8)
                flow.capture(i*8,self.person(i*8),image)
            self.assertEqual(flow._selected[1],15)
            flow.forget(1,300)
            self.assertNotIn(1,flow._views);self.assertNotIn(1,flow._selected)

    def test_overlay_regions_are_excluded_after_ocr(self):
        from types import SimpleNamespace
        answer=BibAttempt(frame=None,track_id=1,person_bbox=(0,0,1,1),crop_bbox=(0,0,1,1),producer=Producer('test','1'),
            evidence=(BibEvidence((350,580,380,610),.9),BibEvidence((400,300,430,340),.9)))
        reader=object.__new__(MaskedV7)
        query=SimpleNamespace(frame=SimpleNamespace(width=1280,height=720))
        with patch.object(V7,'extract',return_value=[answer]):
            result=reader.extract([query])
        self.assertEqual(len(result[0].evidence),1)
        self.assertEqual(result[0].evidence[0].region,(400,300,430,340))


if __name__=='__main__':unittest.main()
