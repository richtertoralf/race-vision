"""Safeguards for camera discontinuities, actual OCR pixels and region voting."""
import tempfile,json,unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np
from PIL import Image
from biathlon_live import CutWatch,BiathlonFlow,BiathlonReader,Exact3,mask,select_regions,active_masks
from racevision.bib_evidence import BibAttempt,BibEvidence,TextHypothesis,Producer,BibQuery
from racevision.context import FrameContext,SourceContext
from racevision.moments import CapturePolicy,MomentStore
from racevision.scheduler import Scheduler
from racevision.bib_flow import BibFlow
from racevision.bib_track import NumberReading
from racevision.doctr_reader import DoctrSpotter
from racevision.tracking import ByteTracker


class TestBiathlon(unittest.TestCase):
    def person(self,t):return [(1,(200,80,420,530),FrameContext(SourceContext('test','run'),t,int(t*50),int(t*50),640,540))]
    def flow(self,root):return BiathlonFlow(CapturePolicy(),MomentStore(),Scheduler(),output=root)
    def test_mask_preserves_detector_image(self):
        image=np.full((100,100,3),255,np.uint8);result=mask(image,(0,0),(100,100),[(0,.8,1,1)])
        self.assertTrue(np.all(image==255));self.assertTrue(np.all(result[85]==127))
    def test_cut_not_small_moving_subject_or_gradual_weather(self):
        watch=CutWatch();image=np.zeros((540,640,3),np.uint8);self.assertFalse(watch.update(image,0,[])[0]);image[250:310,200:260]=255;self.assertFalse(watch.update(image,1,[])[0])
        for i in range(2,10):
            image=np.full((540,640,3),i,np.uint8);self.assertFalse(watch.update(image,i,[])[0])
        self.assertTrue(watch.update(np.full_like(image,180),11,[])[0])
    def test_panel_edges_activate_mask_without_reading_overlay_text(self):
        cfg={'masks':[],'conditional_panels':[{'rect':[.195,.2,.805,.665],'mask_rect':[.19,.19,.81,.68]}]}
        image=np.full((540,960,3),180,np.uint8)
        self.assertEqual(active_masks(image,cfg),[])
        image[int(.2*540):int(.665*540),int(.195*960):int(.805*960)]=80
        self.assertEqual(active_masks(image,cfg),[[.19,.19,.81,.68]])
        watch=CutWatch();watch.update(np.full_like(image,180),0,[])
        self.assertFalse(watch.update(image,3,active_masks(image,cfg))[0])
        self.assertTrue(watch.update(np.full_like(image,30),6,[])[0])
    def test_prone_width_can_qualify_without_standing_height(self):
        with tempfile.TemporaryDirectory() as root:
            flow=self.flow(root);frame=self.person(0)[0][2]
            self.assertEqual(len(flow.capture(0,[(1,(200,300,420,350),frame)],np.full((540,640,3),100,np.uint8))),1)
    def test_cut_closes_tracks_and_never_reuses_id(self):
        tracker=ByteTracker();box=np.array([[200,80,420,530]],dtype=np.float32);score=np.array([.95])
        first=tracker.update(box,score,0)[0].track_id;tracker.close()
        tracker.update(box,score,1);new=tracker.update(box,score,2)[0].track_id;self.assertNotEqual(first,new)
    def test_capture_actual_pixels_and_no_repeat_or_more_than_window_budget(self):
        with tempfile.TemporaryDirectory() as root:
            flow=self.flow(root);image=np.full((540,640,3),100,np.uint8);moment=flow.capture(0,self.person(0),image)[0]
            self.assertGreater(BibFlow.query(SimpleNamespace(moment=moment)).pixels.mean(),90)
            self.assertEqual(flow.capture(1,self.person(1),image),[])
            for i in range(1,20):flow.capture(i,self.person(i),np.full_like(image,100+i*4))
            self.assertEqual(flow.base_moments,2) # Two waiting jobs; avoids unbounded queue.
    def test_old_job_is_skipped_before_reader_and_capture_metadata_survives(self):
        with tempfile.TemporaryDirectory() as root:
            flow=self.flow(root);image=np.full((540,640,3),100,np.uint8);moment=flow.capture(0,self.person(0),image)[0]
            query=BiathlonFlow.query(SimpleNamespace(moment=moment))
            self.assertEqual(query.capture_quality['camera_segment'],1)
            self.assertIsNone(flow.scheduler.next(4))
            self.assertEqual(flow.scheduler.finished[-1].reason,'stale')
    def test_inflight_old_scene_cannot_create_readings(self):
        with tempfile.TemporaryDirectory() as root:
            flow=self.flow(root);image=np.full((540,640,3),100,np.uint8);flow.capture(0,self.person(0),image);job=flow.scheduler.next(0);flow.cut(1)
            attempt=BibAttempt(job.moment.frame,1,job.moment.person_bbox,job.moment.crop_bbox,Producer('test','1'),(BibEvidence((250,200,310,230),.9,hypotheses=(TextHypothesis('123',.99),)),))
            result=flow.apply(job,attempt,2);self.assertEqual(result.readings,[]);self.assertEqual(result.attempt.status,'error');self.assertEqual(job.reason,'camera_cut_inflight')
    def test_exact_three_requires_three_separated_frames_not_three_placements(self):
        agg=Exact3(min_frames=3,min_separation=.75)
        def r(t):return NumberReading(1,'104',.99,t,t,1,0,'query_person','test')
        self.assertNotEqual(agg.state(1,[r(0),r(0),r(0)],[(0,True)],2).status,'plausible')
        self.assertNotEqual(agg.state(1,[r(0),r(.1),r(.2)],[(0,True)],2).status,'plausible')
        self.assertEqual(agg.state(1,[r(0),r(1),r(2)],[(0,True)],3).status,'plausible')
    def test_both_regions_saved_losslessly_and_duplicate_number_not_extra_evidence(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'layout.json';path.write_text(json.dumps({'version':1,'masks':[]}));reader=object.__new__(BiathlonReader);reader.output=Path(root);reader.layout_path=path;reader.producer=Producer('test','1');(reader.output/'ocr_inputs').mkdir()
            frame=self.person(0)[0][2];query=BibQuery(frame,1,(200,80,420,530),(200,80,420,530),np.full((450,220,3),180,np.uint8))
            def extract(self,queries):
                q=queries[0];x,y,_,_=q.crop_bbox;e=BibEvidence((x+30,y+20,x+110,y+40),.99,hypotheses=(TextHypothesis('104',.99),))
                return [BibAttempt(q.frame,q.track_id,q.person_bbox,q.crop_bbox,self.producer,(e,))]
            with patch.object(DoctrSpotter,'extract',extract):answers=reader.extract([query])
            self.assertEqual(len(answers[0].evidence),1);files=list((reader.output/'ocr_inputs').glob('*.png'));self.assertEqual(len(files),2)
            for p in files:self.assertTrue(np.all(np.asarray(Image.open(p))==180))


if __name__=='__main__':unittest.main()
