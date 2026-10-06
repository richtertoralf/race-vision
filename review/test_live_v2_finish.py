"""Causal checks for bounded finish-window capture without OCR or video decoding."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from live_v2_finish import FinishWindowFlow
from racevision.context import FrameContext
from racevision.moments import CapturePolicy, MomentStore
from racevision.scheduler import Job, Scheduler
from racevision.test_moments import moment


class TestFinishWindow(unittest.TestCase):
    def flow(self):
        return FinishWindowFlow(CapturePolicy(), MomentStore(), Scheduler(order='promise'))

    def person(self,t,y,track=1):
        return (track,(660,y-240,760,y),FrameContext(None,t,0,None,1280,720))

    def test_only_crossing_window_becomes_jobs_and_all_persons_remain_in_geometry(self):
        flow=self.flow()
        for i in range(18):
            t=i/3
            # Crossing at y~441, t~4.5; buffers before t~1.5 must not become jobs.
            y=350+20*t
            flow.capture(t,[self.person(t,y),self.person(t,350,2)])
            if t<4.3:
                self.assertEqual(sum(flow.scheduler.pending().values()),0)
        crossing=flow._crossed[1]
        jobs=flow.scheduler._live()
        self.assertTrue(jobs)
        self.assertTrue(all(crossing-3<=j.moment.media_time<=crossing+2 for j in jobs))
        self.assertTrue(all(len(j.moment.persons)==2 for j in jobs))
        self.assertLessEqual(len(jobs),15)
        self.assertNotIn(2,flow._crossed)
        for i in range(18,60):
            t=i/3
            flow.capture(t,[self.person(t,min(590,350+20*t))])
        self.assertLessEqual(flow._selected[1],15)

    def test_head_at_border_and_stationary_person_never_generate_jobs(self):
        flow=self.flow()
        for i in range(120):
            t=i/3
            head=(3,(400,310,820,715),FrameContext(None,t,0,None,1280,720))
            flow.capture(t,[head,self.person(t,350)])
        self.assertEqual(sum(flow.scheduler.pending().values()),0)
        self.assertNotIn(3,flow._buffer)
        self.assertLessEqual(len(flow._buffer[1]),9)

    def test_started_budget_is_shared_and_finished_tracks_release_buffers(self):
        flow=self.flow()
        for i in range(20):
            flow.scheduler.submit(Job(moment(1,i/3),'base',i/3))
        started=[]
        while True:
            job=flow.scheduler.next(10)
            if job is None:break
            started.append(job)
        self.assertLessEqual(len(started),15)
        flow.forget(1)
        self.assertNotIn(1,flow._used)

    def test_geometry_rejects_changed_source_resolution(self):
        flow=self.flow()
        with self.assertRaisesRegex(ValueError,'1280x720'):
            flow.capture(0,[(1,(100,100,200,400),FrameContext(None,0,0,None,640,480))])


if __name__=='__main__':unittest.main()
