import copy
import unittest
import numpy as np

from .capture_regions import RegionEvaluator, validate
from .bib_flow import BibFlow
from .moments import CapturePolicy, MomentStore
from .scheduler import Scheduler
from .test_live import frame_context, reading_attempt


def area(**kw):
    return {'id':'course','polygon':[[.1,.1],[.9,.1],[.9,.95],[.1,.95]],**kw}


def person(x=.5,y=.7,t=0,tid=1):
    return (tid,(x*1280-40,y*720-200,x*1280+40,y*720),frame_context(t))


class RegionsTest(unittest.TestCase):
    def test_validate_rejects_invalid_geometry_and_numbers(self):
        for a in [area(polygon=[[0,0],[1,1],[0,1],[1,0]]),area(direction=[[0,0],[0,0]]),
                  area(speed={'min':1,'max':0}),area(stationary=True,direction=[[0,0],[1,0]]),
                  area(polygon=[[0,0],[1,0],[float('nan'),1]])]:
            with self.subTest(a=a),self.assertRaises(ValueError):validate({'version':1,'areas':[a]})

    def test_unknown_direction_then_reversal_recovers(self):
        e=RegionEvaluator({'version':1,'motion_window':.4,'areas':[area(direction=[[.2,.5],[.8,.5]])]})
        self.assertEqual(e.evaluate(0,[person(.6)]) [1]['relevance'],'unclear')
        for t,x in [(.2,.55),(.4,.5),(.6,.45)]:r=e.evaluate(t,[person(x,t=t)])[1]
        self.assertEqual(r['areas'][0]['direction'],'mismatch')
        for t,x in [(.8,.5),(1,.55),(1.2,.6),(1.4,.65)]:r=e.evaluate(t,[person(x,t=t)])[1]
        self.assertEqual(r['relevance'],'relevant')

    def test_stationary_uses_path_not_zero_net_displacement(self):
        e=RegionEvaluator({'version':1,'areas':[area(stationary=True)]})
        for t,x in [(0,.5),(.2,.6),(.4,.5)]:r=e.evaluate(t,[person(x,t=t)])[1]
        self.assertEqual(r['areas'][0]['stationary'],'mismatch')
        for t in [1,1.2,1.4,1.6,1.8,2]:r=e.evaluate(t,[person(.5,t=t)])[1]
        self.assertEqual(r['areas'][0]['stationary'],'match')

    def test_line_is_event_not_gate_and_polygons_are_or(self):
        e=RegionEvaluator({'version':1,'areas':[area(line=[[.5,.1],[.5,.95]])]})
        self.assertEqual(e.evaluate(0,[person(.4)])[1]['relevance'],'relevant')
        r=e.evaluate(.2,[person(.6,t=.2)])[1]
        self.assertAlmostEqual(r['areas'][0]['crossed_at'],.1)
        a=area();b=area(id='second',polygon=[[.9,0],[1,0],[1,1],[.9,1]])
        e=RegionEvaluator({'version':1,'areas':[a,b]})
        self.assertEqual(e.evaluate(0,[person(.95)])[1]['relevance'],'relevant')

    def test_ocr_avoided_but_all_boxes_retained_and_unknown_admitted(self):
        rules=RegionEvaluator({'version':1,'areas':[area(direction=[[.2,.5],[.8,.5]])]})
        flow=BibFlow(CapturePolicy(),MomentStore(),Scheduler(),regions=rules)
        moments=flow.capture(0,[person(),person(.99,tid=2)],np.zeros((720,1280,3),np.uint8))
        self.assertEqual(len(moments),1)
        self.assertEqual(len(moments[0].persons),2)
        self.assertEqual(moments[0].quality['capture_allowed'],[1])
        self.assertEqual(flow.avoided_base,1)

    def test_gap_blocks_late_ocr_and_discards_old_reserves(self):
        flow=BibFlow(CapturePolicy(),MomentStore(),Scheduler(),regions=RegionEvaluator({'version':1,'areas':[area()]}))
        flow.capture(0,[person()]);job=flow.scheduler.next(0)
        flow.capture(2,[person(t=2)])
        r=flow.apply(job,reading_attempt(job),2.1)
        self.assertFalse(r.readings)
        self.assertEqual(job.reason,'identity_discontinuity')
        self.assertEqual(flow.identity_resets,[1])

    def test_ten_outside_tracks_do_not_receive_jobs_but_remain_attribution_context(self):
        flow=BibFlow(CapturePolicy(),MomentStore(),Scheduler(),regions=RegionEvaluator({'version':1,'areas':[area()]}))
        persons=[person()]+[person(.99,tid=n) for n in range(2,12)]
        moments=flow.capture(0,persons)
        self.assertEqual(len(moments),1)
        self.assertEqual(len(moments[0].persons),11)
        self.assertEqual(flow.avoided_base,10)

    def test_no_regions_preserves_old_flow(self):
        a=BibFlow(CapturePolicy(),MomentStore(),Scheduler())
        b=BibFlow(CapturePolicy(),MomentStore(),Scheduler(),regions=None)
        for t in [0,.2,.6,1,2,12]:
            self.assertEqual([m.to_dict() for m in a.capture(t,[person(t=t)])],
                             [m.to_dict() for m in b.capture(t,[person(t=t)])])


if __name__=='__main__':unittest.main()
