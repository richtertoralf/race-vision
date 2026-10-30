"""Acquisition sections on one real decoder; deterministic existing model substitutes."""
import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
import subprocess

from .live import LiveService
from .live_api import LiveApi, ApiError, serve
from .live_config import parse
from .tracking import ByteTracker, ByteTrackConfig
from .test_workbench import Detector, Reader


class UnifiedSessionTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.video=self.root/'clip.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=320x240:r=10:d=15',
                        '-c:v','libx264','-pix_fmt','yuv420p',str(self.video)],check=True)
        cfg=parse({'source':{'id':'cam','url':'rtsp://127.0.0.1:1/unused'},'api':{'enabled':False},
                   'storage':{'dir':str(self.root/'data')},'workbench':{'video_root':str(self.root)},'analysis':{'max_rate_hz':10}})
        self.detector=Detector();self.reader=Reader()
        self.s=LiveService(cfg,detector=self.detector,extractor=self.reader,
                           tracker_factory=lambda:ByteTracker(ByteTrackConfig(low_thresh=.25)))
        self.w=self.s.workbench;self.w.paused.set();self.thread=threading.Thread(target=self.s._source_loop)
        self.thread.start();self.api=LiveApi(self.s.state,self.s.status)
        self.w.post('source',{'kind':'file','path':str(self.video)})
        self.wait(lambda:self.w.view().get('image'))

    def tearDown(self):
        self.s.stop.set()
        if self.s.slot:self.s.slot.close('test complete')
        self.thread.join(15)
        self.assertFalse(self.thread.is_alive())
        self.tmp.cleanup()

    def wait(self,fn,timeout=8):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            value=fn()
            if value:return value
            time.sleep(.02)
        self.fail('condition timed out')

    def resume(self,mode='test',areas=None):
        return self.w.post('acquisition/resume',{'mode':mode,'config':{'version':1,'areas':areas or []}})

    def test_pause_keeps_picture_and_connection_and_resume_resets_identity(self):
        self.assertFalse(self.w.capture_enabled);self.assertEqual(self.detector.calls,0)
        self.resume();self.wait(lambda:self.w.view()['tracks'])
        run=self.s.run_id;connection=self.w.connection_id
        self.w.post('acquisition/pause',{})
        self.wait(lambda:self.s.state.runs[run].ended_wall)
        calls=self.detector.calls;first=self.w.view()['image_time'];time.sleep(.3)
        view=self.w.view();self.assertGreater(view['image_time'],first);self.assertEqual(view['tracks'],[])
        self.assertEqual(self.detector.calls,calls);self.assertEqual(self.w.connection_id,connection)
        self.assertFalse(self.s.slot.closed)
        self.resume();self.wait(lambda:self.s.run_id!=run and self.w.view()['tracks'])
        self.assertEqual(self.w.connection_id,connection)
        self.assertEqual(self.s.state.runs[self.s.run_id].mode,'test')
        # Existing RunFiles uses run.json, not a new format.
        self.assertGreaterEqual(len(list((self.root/'data/runs').iterdir())),2)

    def test_test_observations_never_enter_public_history_or_lookup(self):
        self.resume();self.wait(lambda:any(e['type']=='bib_reading' for e in self.s.state.events.since(None)['events']))
        test_run=self.s.run_id
        for route in ['tracks','bibs']:
            self.assertEqual(self.api.handle('/api/v1/'+route,{})['tracks'],[])
        self.assertEqual(self.api.handle('/api/v1/events',{})['events'],[])
        self.assertTrue(self.w.get('observe/events',{})['events'])
        self.assertEqual(self.api.handle('/api/v1/lookup',{'media_time':['.3'],'run_id':[test_run]})['tracks'],[])
        tid=next(v.track_id for v in self.s.state.tracks.values())
        with self.assertRaises(ApiError):self.api.handle(f'/api/v1/tracks/{tid}',{'run_id':[test_run]})
        self.w.post('acquisition/pause',{});self.resume('production')
        self.wait(lambda:self.s.run_id!=test_run and self.w.view()['tracks'])
        self.assertTrue(self.api.handle('/api/v1/tracks',{})['tracks'])
        self.assertTrue(all(e.get('mode')=='production' for e in self.api.handle('/api/v1/events',{})['events']))
        self.assertTrue(all(t['run_id']!=test_run for t in self.api.handle('/api/v1/tracks',{})['tracks']))
        # Pruning a run cannot turn its retained historic events public.
        del self.s.state.runs[test_run]
        self.assertTrue(all(e.get('run_id')!=test_run for e in self.api.handle('/api/v1/events',{})['events']))

    def test_inflight_ocr_is_archived_but_not_applied_after_pause(self):
        entered=threading.Event();release=threading.Event();original=self.reader.extract
        def blocked(queries):
            entered.set();release.wait(4);return original(queries)
        self.reader.extract=blocked
        self.resume();self.assertTrue(entered.wait(4));run=self.s.run_id
        self.w.post('acquisition/pause',{});release.set()
        self.wait(lambda:self.s.state.runs[run].ended_wall)
        self.assertFalse(any(e['type'].startswith('bib_') for e in self.s.state.events.since(None)['events']))
        attempts=(self.root/'data/runs'/run/'attempts.jsonl').read_text()
        self.assertIn('capture_section_changed',attempts)

    def test_media_pause_seek_and_invalid_config_are_independent(self):
        self.resume();self.wait(lambda:self.w.view()['tracks']);old_run=self.s.run_id
        self.w.post('media',{'paused':True});time.sleep(.2)
        t=self.w.view()['image_time'];calls=self.detector.calls;time.sleep(.25)
        self.assertEqual(self.w.view()['image_time'],t);self.assertEqual(self.detector.calls,calls)
        self.w.post('media',{'paused':False});self.wait(lambda:self.w.view()['image_time']>t)
        self.w.post('media',{'seek':5});self.wait(lambda:self.s.run_id!=old_run and self.w.view().get('image_time',0)>=5)
        self.w.post('acquisition/pause',{})
        with self.assertRaises(ValueError):self.w.post('acquisition/resume',{'config':{'version':999,'areas':[]}})
        self.assertFalse(self.w.capture_enabled);self.assertFalse(self.s.slot.closed)

    def test_seek_while_media_paused_and_config_version_is_immutable(self):
        self.resume();self.wait(lambda:self.w.view()['tracks']);version=self.w.config_version
        snapshot=self.w.root/'config-versions'/f'{version}.json';original=snapshot.read_bytes()
        self.w.post('media',{'paused':True});self.w.post('acquisition/pause',{})
        self.w.post('media',{'seek':8});self.wait(lambda:self.w.view().get('image_time',0)>=8)
        time.sleep(.2);t=self.w.view()['image_time'];time.sleep(.2)
        self.assertEqual(self.w.view()['image_time'],t)
        self.assertTrue(self.w.session_status()['media_paused'])
        self.resume();self.assertEqual(snapshot.read_bytes(),original)
        self.assertEqual(self.w.session_status()['source']['duration'],15)

    def test_source_switch_never_exposes_previous_image_and_file_templates_are_scoped(self):
        from .test_capture_regions import area
        config={'version':1,'areas':[area()]}
        self.w.post('config',{'name':'camera','config':config,'path':str(self.video)})
        self.assertEqual(len(self.w.get('source-config',{'path':[str(self.video)]})['areas']),1)
        other=self.root/'other.mp4';other.symlink_to(self.video)
        # Canonical paths identify the same file; unrelated sources have no template.
        self.assertEqual(len(self.w.get('source-config',{'path':[str(other)]})['areas']),1)
        self.w.post('source',{'kind':'rtsp','url':'rtsp://127.0.0.1:1/unavailable'})
        self.assertIsNone(self.w.view()['image']);self.assertEqual(self.w.view()['tracks'],[])
        self.w.post('disconnect',{})
        self.assertFalse(self.w.session_status()['source_open'])

    def test_file_end_is_not_an_automatic_repeat(self):
        self.w.post('media',{'seek':14.6})
        self.wait(lambda:(self.w.session_status()['media_time'] or 0)>=14.6)
        self.wait(lambda:self.w.paused.is_set())
        connection=self.w.connection_id;time.sleep(.2)
        self.assertEqual(self.w.connection_id,connection)
        self.assertFalse(self.w.capture_enabled);self.assertFalse(self.w.session_status()['connected'])

    def test_file_position_is_distinct_from_original_pts(self):
        shifted=self.root/'shifted.mp4'
        subprocess.run(['ffmpeg','-v','error','-i',str(self.video),'-vf','setpts=PTS+10/TB',
                        '-c:v','libx264',str(shifted)],check=True)
        self.w.post('source',{'kind':'file','path':str(shifted)})
        view=self.wait(lambda:self.w.view() if self.w.view().get('image') else None)
        self.assertGreaterEqual(view['image_time'],10)
        self.assertLess(view['image_position'],2)
        self.assertEqual(view['image_time']-view['image_position'],view['source']['pts_offset'])

    def test_reset_preserves_connection_history_and_versions(self):
        from .test_capture_regions import area
        from .capture_regions import DEFAULT
        for phase in ('ready','running','paused'):
            if phase!='ready':
                self.resume('production',[area()]);self.wait(lambda:self.w.view()['tracks'])
                run=self.s.run_id;version=self.w.config_version
                path=self.w.root/'config-versions'/f'{version}.json';snapshot=path.read_bytes()
                meta=json.loads((self.root/'data/runs'/run/'run.json').read_text())
                self.assertEqual(meta['config_version'],version)
                self.assertTrue(meta['started_at']);self.assertEqual(meta['capture_regions'],self.w.active)
                if phase=='paused':self.w.post('acquisition/pause',{})
            connection=self.w.connection_id;t=self.w.view()['image_time']
            result=self.w.post('acquisition/reset',{})
            self.assertFalse(result['capture_enabled']);self.assertEqual(result['mode'],'test')
            self.assertEqual(result['active'],DEFAULT);self.assertIsNone(result['config_version'])
            self.assertEqual(self.w.connection_id,connection)
            self.wait(lambda:self.w.view()['image_time']>t)
            if phase!='ready':
                self.wait(lambda:self.s.state.runs[run].ended_wall)
                self.assertEqual(path.read_bytes(),snapshot)
                self.assertTrue((self.root/'data/runs'/run/'run.json').exists())

    @unittest.skipUnless(os.environ.get('PLAYWRIGHT_MODULE'),'Playwright required')
    def test_operator_setup_browser(self):
        server=serve(LiveApi(self.s.state,self.s.status,workbench=self.w),'127.0.0.1',0)
        try:
            proc=subprocess.run(['node',str(Path(__file__).resolve().parent.parent/'review/test_operator_setup.cjs'),
                                 f'http://127.0.0.1:{server.server_port}'],capture_output=True,text=True,timeout=65)
            self.assertEqual(proc.returncode,0,proc.stdout+'\n'+proc.stderr)
        finally:server.shutdown();server.server_close()

    @unittest.skipUnless(os.environ.get('PLAYWRIGHT_MODULE'),'existing Playwright installation required')
    def test_unified_browser_capture_pause_resume_and_aliases(self):
        server=serve(LiveApi(self.s.state,self.s.status,workbench=self.w),'127.0.0.1',0)
        try:
            proc=subprocess.run(['node',str(Path(__file__).resolve().parent.parent/'review/test_unified_capture.cjs'),
                                 f'http://127.0.0.1:{server.server_port}'],capture_output=True,text=True,timeout=65)
            self.assertEqual(proc.returncode,0,proc.stdout+'\n'+proc.stderr)
        finally:
            server.shutdown();server.server_close()


if __name__=='__main__':unittest.main()
