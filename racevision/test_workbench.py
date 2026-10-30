"""Real decoder, tracker, scheduler, HTTP and persistence; deterministic inference doubles."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import numpy as np

from .live import LiveService
from .live_api import LiveApi, serve
from .live_config import parse
from .detection import Detection
from .tracking import ByteTracker, ByteTrackConfig
from .bib_evidence import BibAttempt, BibEvidence, Producer, TextHypothesis
from .video import FrameReader, probe_video
from .test_capture_regions import area


class Detector:
    def __init__(self):self.calls=0
    def detect_batch(self,images):
        out=[]
        for im in images:
            assert im.shape==(240,320,3)
            self.calls+=1;x=80+(self.calls%10)*6
            out.append([Detection(np.array([x,20,x+60,230],np.float32),.95)])
        return out


class Reader:
    def __init__(self):self.calls=0
    def extract(self,queries):
        self.calls+=len(queries);out=[]
        for q in queries:
            assert q.pixels.size>0
            x1,y1,x2,y2=q.person_bbox;cx=(x1+x2)/2;cy=y1+(y2-y1)*.4
            out.append(BibAttempt(q.frame,q.track_id,q.person_bbox,q.crop_bbox,Producer('test','1'),
                                 (BibEvidence((cx-10,cy-5,cx+10,cy+5),None,'text',(TextHypothesis('7',.99),)),)))
        return out


class WorkbenchTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.video=self.root/'source.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=red:s=320x240:r=10:d=2',
                        '-c:v','libx264','-pix_fmt','yuv420p',str(self.video)],check=True)
        config=parse({'source':{'id':'test','url':'rtsp://unused/live'},'storage':{'dir':str(self.root/'data')},
                      'workbench':{'video_root':str(self.root)},'analysis':{'max_rate_hz':10}})
        self.service=LiveService(config,detector=Detector(),tracker_factory=lambda:ByteTracker(ByteTrackConfig(low_thresh=.25)),extractor=Reader())
        self.w=self.service.workbench
        self.server=serve(LiveApi(self.service.state,self.service.status,workbench=self.w),'127.0.0.1',0)
        self.base=f'http://127.0.0.1:{self.server.server_port}'
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.tmp.cleanup()
    def request(self,route,data=None,headers=None):
        req=Request(self.base+'/api/v1/capture/'+route,data=json.dumps(data).encode() if data is not None else None,
                    headers=headers or ({'Content-Type':'application/json'} if data is not None else {}))
        with urlopen(req,timeout=30) as f:return json.load(f)
    def test_native_video_ranges_head_and_path_allowlist(self):
        data=self.video.read_bytes();url=self.base+'/api/v1/capture/video?path=source.mp4'
        for headers,expected,status in [({},data,200),({'Range':'bytes=10-29'},data[10:30],206),
                                        ({'Range':'bytes=100-'},data[100:],206),({'Range':'bytes=-20'},data[-20:],206)]:
            with urlopen(Request(url,headers=headers)) as response:
                self.assertEqual(response.status,status);self.assertEqual(response.read(),expected)
                self.assertEqual(response.headers['Accept-Ranges'],'bytes')
                self.assertEqual(int(response.headers['Content-Length']),len(expected))
                if status==206:self.assertTrue(response.headers['Content-Range'].endswith('/'+str(len(data))))
        with urlopen(Request(url,method='HEAD',headers={'Range':'bytes=0-1'})) as response:
            self.assertEqual(response.status,200);self.assertEqual(response.read(),b'')
            self.assertEqual(int(response.headers['Content-Length']),len(data))
        for value in ['bytes=999999999-','bytes=10-2','bytes=-0','bytes=0-1,3-4','bytes=-']:
            with self.assertRaises(HTTPError) as caught:urlopen(Request(url,headers={'Range':value}))
            self.assertEqual(caught.exception.code,416);caught.exception.close()
        (self.root/'escape.mp4').symlink_to('/etc/passwd')
        for value in ['../outside.mp4','/etc/passwd','escape.mp4']:
            with self.assertRaises(HTTPError) as caught:urlopen(self.base+'/api/v1/capture/video?path='+value)
            self.assertEqual(caught.exception.code,400);caught.exception.close()
        self.assertEqual(self.video.read_bytes(),data)

    def test_metadata_audio_only_corrupt_and_cache_invalidation(self):
        info=self.w.info('source.mp4');self.assertEqual(info['status'],'video')
        self.assertEqual(info['video_codec'],'h264');self.assertAlmostEqual(info['duration'],2,places=1)
        self.assertEqual(info['audio'],[])
        p=self.root/'audio.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=duration=1','-c:a','aac',str(p)],check=True)
        audio=self.w.info(str(p));self.assertEqual(audio['status'],'audio_only');self.assertEqual(audio['audio'][0]['codec'],'aac')
        with self.assertRaises(ValueError):self.w.preview(str(p),0)
        with self.assertRaises(ValueError):self.w.post('start',{'path':str(p),'config':{'version':1,'areas':[]}})
        p.write_bytes(b'broken mp4')
        self.assertEqual(self.w.info(str(p))['status'],'invalid')
        p.write_bytes(self.video.read_bytes())
        self.assertEqual(self.w.info(str(p))['status'],'video')

    def test_empty_declared_video_track_is_not_a_usable_video(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        probe={'streams':[{'codec_type':'audio','codec_name':'aac','channels':2},
                          {'codec_type':'video','codec_name':'h264','width':1280,'height':720,'avg_frame_rate':'0/0'}],
               'format':{'duration':'17','start_time':'0','format_name':'mov,mp4'}}
        outputs=[SimpleNamespace(stdout=json.dumps(probe)),SimpleNamespace(stdout='{"streams":[{"nb_read_packets":"N/A"}]}')]
        with patch('racevision.workbench.subprocess.run',side_effect=outputs):
            self.assertEqual(self.w.info('source.mp4')['status'],'audio_only')

    def test_config_roundtrip_validation_and_origin(self):
        c={'version':1,'areas':[area()]}
        saved=self.request('config',{'name':'test','config':c})
        self.assertEqual(self.request('config?name=test'),saved['config'])
        self.request('activate',{'config':c})
        self.assertEqual(self.w.active,saved['config'])
        with self.assertRaises(HTTPError) as e:self.request('config',{'name':'test','config':c},{'Content-Type':'application/json','Origin':'http://evil.example'})
        self.assertEqual(e.exception.code,403);e.exception.close()
        for path in ['../outside.mp4','/etc/passwd']:
            with self.assertRaises(ValueError):self.w.path(path)
        (self.root/'escape.mp4').symlink_to('/etc/passwd')
        with self.assertRaises(ValueError):self.w.path('escape.mp4')
    def test_delete_named_template_preserves_source_active_and_history(self):
        config={'version':1,'areas':[area()]}
        saved=self.request('config',{'name':'remove-me','config':config,'path':'source.mp4'})
        self.request('config',{'name':'keep-me','config':config})
        self.request('activate',{'config':config})
        history=self.w.root/'config-versions'/'previous.json'
        history.parent.mkdir(parents=True,exist_ok=True);history.write_text(json.dumps(saved))
        preserved={p:p.read_bytes() for p in self.w.root.rglob('*.json')
                   if p.name!='remove-me.json'}
        session=self.w.session_status()
        for name in ['../active','/tmp/other','',None]:
            with self.assertRaises(HTTPError) as err:self.request('config/delete',{'name':name})
            self.assertEqual(err.exception.code,400);err.exception.close()
        with self.assertRaises(HTTPError) as err:
            self.request('config/delete',{'name':'remove-me'},
                         {'Content-Type':'application/json','Origin':'http://evil.example'})
        self.assertEqual(err.exception.code,403);err.exception.close()
        self.w.busy=True  # Removing a template must not cancel a running comparison.
        self.assertEqual(self.request('config/delete',{'name':'remove-me'}),{'deleted':'remove-me'})
        self.assertTrue(self.w.busy);self.w.busy=False
        self.assertEqual(self.w.session_status(),session)
        self.assertEqual(self.w.active,saved['config'])
        self.assertEqual(self.request('status')['configs'],['keep-me'])
        self.assertFalse((self.w.root/'config-sources/remove-me.json').exists())
        for p,data in preserved.items():self.assertEqual(p.read_bytes(),data)
        with self.assertRaises(HTTPError) as err:self.request('config/delete',{'name':'remove-me'})
        self.assertEqual(err.exception.code,400);err.exception.close()

    def test_open_file_and_rtsp_never_restore_saved_rules(self):
        from .capture_regions import DEFAULT
        config={'version':1,'areas':[area()]}
        self.request('config',{'name':'saved','path':'source.mp4','config':config})
        files={p:p.read_bytes() for p in self.w.root.rglob('*.json')}
        for source in ({'kind':'file','path':'source.mp4'},{'kind':'rtsp','url':'rtsp://camera/live'}):
            self.w.active=config
            result=self.request('source',source)
            self.assertEqual(result['active'],DEFAULT)
            self.assertEqual(result['suggested_config'],DEFAULT)
            self.assertFalse(result['capture_enabled']);self.assertEqual(result['mode'],'test')
        for p,data in files.items():self.assertEqual(p.read_bytes(),data)

    def test_additional_video_root_and_trailing_slash(self):
        from dataclasses import replace
        from .workbench import Workbench
        with tempfile.TemporaryDirectory() as other:
            p=Path(other)/'other.mp4';p.write_bytes(self.video.read_bytes())
            self.service.config=replace(self.service.config,workbench=replace(self.service.config.workbench,additional_video_roots=(other,)))
            w=Workbench(self.service)
            self.assertEqual(w.path(str(p)),p)
            listing=w.get('files',{'path':[other]})
            self.assertIsNone(listing['parent'])
            self.assertEqual(listing['entries'][0]['path'],str(p))
            with self.assertRaises(ValueError):w.path('/etc/passwd')
        with urlopen(self.base+'/monitor') as f:self.assertEqual(f.status,200)

    def test_pair_actual_frames_no_parallel_jobs_and_persistence(self):
        digest=self.video.read_bytes()
        c={'version':1,'areas':[area(polygon=[[0,0],[.1,0],[.1,1],[0,1]])]}
        task={'path':'source.mp4','config':c,'mode':'pair','start':0,'duration':1.5}
        self.request('start',task)
        with self.assertRaises(HTTPError) as err:self.request('start',task)
        err.exception.close()
        self.w.execute_pending()
        runs=self.request('runs')['runs'];self.assertEqual(len(runs),2)
        for r in runs:self.assertEqual(r['state'],'completed',r.get('error'))
        a=next(r for r in runs if r['variant']=='reference');b=next(r for r in runs if r['variant']=='configured')
        self.assertEqual(a['flow_settings']['stale_after'],max(self.service.config.telemetry.consumer_delays_s))
        self.assertEqual(a['flow_settings']['attribution'],b['flow_settings']['attribution'])
        self.assertGreater(a['metrics']['ocr_executed'],0)
        self.assertEqual(b['metrics']['ocr_executed'],0)
        self.assertGreater(b['metrics']['avoided_base'],0)
        self.assertEqual(a['metrics']['frames'],b['metrics']['frames'])
        self.assertEqual(self.video.read_bytes(),digest)
        self.assertGreater(self.service.detector.calls,0);self.assertGreater(self.service.extractor.calls,0)
        self.assertIn('warning',self.request(f"compare?a={a['id']}&b={b['id']}"))
        self.assertTrue(self.request(f"sample?id={a['id']}&time=0")['tracks'])
        self.assertTrue(self.w.paused.is_set())
    def test_inference_failure_is_saved_and_all_jobs_have_terminal_outcomes(self):
        from unittest.mock import Mock
        self.service.extractor.extract=Mock(side_effect=RuntimeError('synthetic extractor failure'))
        self.w.post('start',{'path':'source.mp4','config':{'version':1,'areas':[]},'duration':1})
        self.w.execute_pending()
        r=self.w.get('runs',{})['runs'][0]
        self.assertEqual(r['state'],'failed')
        self.assertIn('synthetic extractor failure',r['error'])
        self.assertEqual(sum(r['metrics']['pending_end'].values()),0)
        jobs=[json.loads(x) for x in (self.w.run_path(r['id'])/'jobs.jsonl').read_text().splitlines()]
        self.assertTrue(any(x['reason']=='extractor_error' for x in jobs))

    def test_nonzero_pts_decoder_window(self):
        p=self.root/'offset.mkv'
        subprocess.run(['ffmpeg','-v','error','-i',str(self.video),'-vf','setpts=PTS+10/TB','-c:v','libx264',str(p)],check=True)
        info=self.w.info(str(p));self.assertAlmostEqual(info['start_time'],10)
        frames=list(FrameReader(probe_video(str(p)),start=.5,duration=.5,pts_offset=10,cadence=10))
        self.assertGreater(len(frames),0)
        self.assertGreaterEqual(frames[0].timestamp,10.5)
        self.assertLess(frames[-1].timestamp,11)
    def test_loss_review_requires_verified_reference_and_keeps_history(self):
        c={'version':1,'areas':[]}
        self.w.post('start',{'path':'source.mp4','config':c,'mode':'pair','duration':1.5})
        self.w.execute_pending()
        runs=self.w.get('runs',{})['runs'];a=next(r for r in runs if r['variant']=='reference');b=next(r for r in runs if r['variant']=='configured')
        # Explicit fixture messages isolate review storage, not recognition quality.
        from .workbench import atomic_json
        a['messages']=[{'id':'0','track_id':1,'number':'7','media_time':.5}]
        b['messages']=[]
        atomic_json(self.w.run_path(a['id'])/'result.json',a)
        atomic_json(self.w.run_path(b['id'])/'result.json',b)
        loss={'a':a['id'],'b':b['id'],'event_id':'0','verdict':'lost','reviewer':'test fixture','note':'not a real visual label'}
        with self.assertRaises(ValueError):self.w.post('review_loss',loss)
        self.w.post('review',{'run_id':a['id'],'event_id':'0','verdict':'correct','reviewer':'fixture','note':'synthetic review test'})
        self.w.post('review_loss',loss)
        self.assertEqual(self.w.compare(a['id'],b['id'])['verified_lost_correct_messages'],1)
        self.w.post('review',{'run_id':a['id'],'event_id':'0','verdict':'unclear','reviewer':'fixture','note':'revised test judgement'})
        self.assertEqual(self.w.compare(a['id'],b['id'])['verified_lost_correct_messages'],0)
        self.assertEqual(len((self.w.run_path(a['id'])/'reviews.jsonl').read_text().splitlines()),2)

    def test_cancel_and_restart_preserve_explicit_failure_states(self):
        self.w.post('start',{'path':'source.mp4','config':{'version':1,'areas':[]},'duration':1})
        self.w.post('cancel',{})
        self.w.execute_pending()
        self.assertEqual(self.w.current['state'],'cancelled')
        self.assertFalse(self.w.busy)
        from .workbench import Workbench,atomic_json
        key='a'*32;path=self.w.root/'runs'/key
        atomic_json(path/'result.json',{'id':key,'state':'running'})
        Workbench(self.service)
        self.assertEqual(json.loads((path/'result.json').read_text())['state'],'interrupted')

    def test_live_regions_record_crossings_and_avoid_ocr(self):
        from .test_live import FakeSource,FakeDetector,FakeReader
        from .video import VideoInfo
        detector=FakeDetector();self.service.detector=detector
        self.service.extractor=FakeReader();self.service.source=FakeSource(detector,frames=25)
        self.w.post('activate',{'config':{'version':1,'areas':[area(polygon=[[.4,.1],[.6,.1],[.6,1],[.4,1]],line=[[.4,.7],[.6,.7]])]}})
        reason=self.service.run_once(VideoInfo('fake',1280,720,10,0))
        self.assertEqual(reason,'end of stream')
        capture=self.service.storage/'runs'/'run-test'/'capture.jsonl'
        self.assertTrue(capture.read_text())
        events=self.service.state.events.since(None)['events']
        self.assertTrue(any(e['type']=='line_crossed' and e.get('origin')=='capture_regions' for e in events))
        self.assertIsNone(self.w.raw_frame)

    @unittest.skipUnless(os.environ.get('PLAYWRIGHT_MODULE'),'existing Playwright installation required')
    def test_browser_editor_and_replay(self):
        (self.root/'other.mp4').write_bytes(self.video.read_bytes())
        stop=threading.Event()
        def work():
            while not stop.wait(.02):
                if self.w.pending:self.w.execute_pending()
        worker=threading.Thread(target=work,daemon=True);worker.start()
        try:
            proc=subprocess.run(['node',str(Path(__file__).resolve().parent.parent/'review/test_capture_gui.cjs'),self.base],
                                capture_output=True,text=True,timeout=120)
            self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
        finally:stop.set();worker.join(20)


if __name__=='__main__':unittest.main()
