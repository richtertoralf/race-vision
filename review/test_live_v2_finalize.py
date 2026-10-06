"""Integrity and causal-render checks for completed live-v2 processing."""
import json
from pathlib import Path
import tempfile
import unittest
from live_v2_finalize import event_integrity,distribution
from live_v2_render_recording import ass_time,state_intervals,optimized_shapes
from live_v2_supplement import partial_compatible


class TestFinalization(unittest.TestCase):
    def test_partial_truth_can_exclude_a_truncated_number_without_guessing(self):
        self.assertTrue(partial_compatible('?59','159'))
        self.assertTrue(partial_compatible('?59','259'))
        self.assertFalse(partial_compatible('?59','59'))
        self.assertFalse(partial_compatible('?59','158'))

    def test_shutdown_status_is_not_mistaken_for_an_event_batch(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'api').mkdir();(root/'storage').mkdir()
            event={'sequence':1,'type':'run_ended','known_at':100}
            (root/'api/api_events.jsonl').write_text(json.dumps({'payload':{'events':[]}})+'\n')
            (root/'api/api_errors.jsonl').write_text('')
            (root/'storage/api_shutdown.jsonl').write_text(json.dumps({'payload':{'events':{'latest_sequence':1}}})+'\n'+json.dumps({'payload':{'events':[event]}})+'\n')
            result=event_integrity(root,[event])
            self.assertEqual(result['missing'],[])
            self.assertTrue(result['run_ended_present'])
            (root/'storage/api_shutdown.jsonl').write_text('')
            with self.assertRaises(ValueError):event_integrity(root,[event])

    def test_ass_quantization_never_discloses_knowledge_early(self):
        self.assertEqual(ass_time(1.001),'0:00:01.01')
        self.assertEqual(ass_time(3600),'1:00:00.00')

    def test_delayed_geometry_and_bib_cannot_leak_final_knowledge(self):
        frames=[{'media_time':1,'known_at':1.5,'observations':[{'track_id':7}]},
                {'media_time':2,'known_at':2.3,'observations':[{'track_id':8}]}]
        events=[{'sequence':1,'known_at':2.1,'type':'bib_candidates_changed','track_id':7,
                 'leader':'7','status':'plausible'}]
        snapshots=[]
        for a,b,geometry,states,cross in state_intervals(frames,events,1,4,0):
            snapshots.append((a,list(geometry),dict(states)))
        self.assertEqual(snapshots[0][1],[])
        at_15=next(row for row in snapshots if row[0]==1.5)
        self.assertEqual(at_15[1],[{'track_id':7}]);self.assertEqual(at_15[2],{})
        at_21=next(row for row in snapshots if row[0]==2.1)
        self.assertEqual(at_21[2][7]['leader'],'7')
        self.assertEqual(at_21[1],[{'track_id':7}])
        self.assertEqual(snapshots[-1][1],[])
        with_delay=list(state_intervals(frames,events,1,4,15))
        self.assertEqual(with_delay[0][2],[{'track_id':7}])

    def test_shape_optimization_preserves_event_time_and_border_extents(self):
        original='Dialogue: 1,0:00:01.00,0:00:02.00,Shape,,0,0,0,,{\\pos(0,0)\\p1}m 10 20 l 110 20 l 110 220 l 10 220 l 10 20 m 12 22 l 12 218 l 108 218 l 108 22 l 12 22\n'
        lines=optimized_shapes(original)
        self.assertEqual(len(lines),4)
        for line in lines:
            self.assertEqual(line.split(',')[:3],original.split(',')[:3])
        self.assertIn('m 10.0 20.0 l 110.0 20.0',lines[0])
        self.assertIn('l 110.0 220.0',lines[1])

    def test_metric_distribution_retains_extreme_delays(self):
        self.assertEqual(distribution([1,2,100])['max'],100)


if __name__=='__main__':unittest.main()
