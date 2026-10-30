"""Local capture configuration and serial replay control for the existing HTTP service."""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import base64
from urllib.parse import urlsplit
import json
import math
from fractions import Fraction
import os
from pathlib import Path
import re
import resource
import subprocess
import threading
import time
import uuid

from .capture_regions import DEFAULT, RegionEvaluator, validate, number
from .context import SourceContext
from .bib_flow import BibFlow
from .bib_attribution import TorsoAttributor
from .moments import CapturePolicy, MomentStore
from .scheduler import Scheduler
from .pipeline import TrackingPipeline
from .resources import ResourceUsage
from .video import FrameReader, probe_video


def atomic_json(path, data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        with temp.open('w') as f:
            json.dump(data,f,ensure_ascii=False,allow_nan=False,indent=2);f.flush();os.fsync(f.fileno())
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)


def read_json(path, default=None):
    return json.loads(Path(path).read_text()) if Path(path).is_file() else default


def sha256(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()


def child_rss_bytes():
    """Sample descendants, including ffmpeg; Linux /proc, no extra dependency."""
    seen={os.getpid()};pending=[os.getpid()];total=0
    while pending:
        pid=pending.pop()
        for file in Path(f'/proc/{pid}/task').glob('*/children'):
            try: children=[int(v) for v in file.read_text().split()]
            except (OSError,ValueError): continue
            for child in children:
                if child in seen:continue
                seen.add(child);pending.append(child)
                try:total+=int(Path(f'/proc/{child}/statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE')
                except (OSError,ValueError,IndexError):pass
    return total


class Workbench:
    def __init__(self, service):
        self.service=service
        self.root=service.storage/'workbench'
        self.videos=Path(service.config.workbench.video_root or service.storage/'videos').resolve()
        self.video_roots=list(dict.fromkeys([self.videos, *(Path(p).resolve() for p in service.config.workbench.additional_video_roots)]))
        self.lock=threading.RLock()
        self.info_cache={}
        self.paused=threading.Event()
        self.cancel=threading.Event()
        self.pending=None
        self.busy=False
        self.current=None
        self.capture_enabled=True  # Preserve unattended legacy startup; GUI source opening starts paused.
        self.capture_generation=0
        self.capture_mode='production'
        self.connection_id=None
        self.source_request=None
        self.selected_source={'kind':'rtsp','value':service.config.source.url,'id':service.config.source.id,'start':0}
        self.analysis_packet=None
        self.view_cache=None
        self.config_version=None
        self.active=validate(read_json(self.root/'active.json',DEFAULT))
        self.raw_frame=None
        self.preview_until=0
        self.preview_at=0
        self.live_decisions={}
        # A process crash cannot leave a job apparently running forever.
        for p in (self.root/'runs').glob('*/result.json'):
            r=read_json(p)
            if r.get('state') in ('running','queued'):
                r.update(state='interrupted',error='service restarted before completion');atomic_json(p,r)

    def path(self, value, directory=False):
        p=Path(value or '.')
        p=(self.videos/p).resolve() if not p.is_absolute() else p.resolve()
        if not any(p.is_relative_to(root) for root in self.video_roots):raise ValueError('video path outside configured video directories')
        if directory:
            if not p.is_dir():raise ValueError('directory not found')
        elif not p.is_file() or p.suffix.lower() not in {'.mp4','.mkv','.mov','.avi','.ts','.m4v'}:
            raise ValueError('local video file not found or unsupported extension')
        return p

    def run_path(self,key):
        if not re.fullmatch(r'[0-9a-f]{32}',key):raise ValueError('invalid run id')
        p=self.root/'runs'/key
        if not p.is_dir():raise ValueError('unknown run')
        return p

    def status(self):
        with self.lock:
            return {'paused':self.paused.is_set(),'current':self.current,'video_root':str(self.videos),
                    'video_roots':[str(p) for p in self.video_roots],
                    'active':self.active,'live_decisions':self.live_decisions,
                    'ready':self.service.detector is not None,'busy':self.busy,
                    'configs':[p.stem for p in sorted((self.root/'configs').glob('*.json'))]}

    def source_key(self):
        return hashlib.sha256((self.selected_source['kind']+':'+self.selected_source['value']).encode()).hexdigest()

    def session_status(self):
        from .live_config import redact
        slot=self.service.slot
        source={**self.selected_source,'value':redact(self.selected_source['value'])}
        return {'source':source,'source_key':self.source_key(),'connection_id':self.connection_id,
                'connected':bool(slot and not slot.closed),'source_open':not self.paused.is_set() and not self.busy,'capture_enabled':self.capture_enabled,
                'mode':self.capture_mode,'generation':self.capture_generation,'config_version':self.config_version,
                'active':self.active,'run_id':self.service.run_id,
                'media_paused':bool(getattr(self.service.source,'media_paused',None) and self.service.source.media_paused.is_set()),
                'media_time':slot.edge if slot else None,'busy':self.busy,'pending_source':self.source_request is not None,
                'configured_live_url':redact(self.service.config.source.url),
                'error':self.service.state.source_status.get('error')}

    def view(self):
        from .moments import encode_pixels
        with self.service.state.lock:
            session=self.session_status();slot=self.service.slot
            latest=slot.peek() if slot and not slot.closed and not self.source_request and hasattr(slot,'peek') else None
            if latest and latest.frame.context.source_id!=self.selected_source['id']:latest=None
            packet=self.analysis_packet if self.capture_enabled and slot and not slot.closed and not self.source_request else None
            if packet and packet['generation']==self.capture_generation:
                frame=packet['frame'];run_id=packet['run_id'];tracks=[]
                for row in packet['tracks']:
                    view=self.service.state.tracks.get((run_id,row['track_id']))
                    tracks.append({**row,'bib':view.summary()['bib'] if view else None})
            elif latest:
                frame=latest.frame;run_id=None;tracks=[]
            else:return {**session,'image':None,'tracks':[]}
            key=(self.connection_id,frame.timestamp,id(frame.image))
            cached=self.view_cache
        if not cached or cached[0]!=key:
            cached=(key,base64.b64encode(encode_pixels(frame.image)).decode())
            self.view_cache=cached
        return {**session,'image':cached[1],'width':frame.image.shape[1],'height':frame.image.shape[0],
                'image_time':frame.timestamp,'image_position':frame.timestamp-self.selected_source.get('pts_offset',0),'image_run_id':run_id,'tracks':tracks,
                'image_kind':'analysis' if run_id else 'preview'}

    def session_command(self,route,data):
        from .live_config import redact
        # One source and model owner. Offline comparison cannot be mutated mid-run.
        if self.busy or self.pending:raise ValueError('Wait for the offline comparison, or cancel it explicitly')
        if route=='source':
            kind=data.get('kind','rtsp')
            if kind=='file':
                value=str(self.path(data['path']));info=self.info(value)
                if info['status']!='video':raise ValueError('No usable video stream')
                start=number(data.get('start',0),0,max(0,info['duration']-.001),'start')
                offset=info['start_time']
            elif kind=='rtsp':
                value=str(data.get('url') or self.service.config.source.url).strip()
                if urlsplit(value).scheme not in ('rtsp','rtsps') or not urlsplit(value).hostname:raise ValueError('Expected an RTSP source URL')
                start=offset=0
            else:raise ValueError('source kind: rtsp or file')
            source_id=data.get('id') or (self.service.config.source.id if kind=='rtsp' and value==self.service.config.source.url else ('file-' if kind=='file' else 'camera-')+hashlib.sha256(value.encode()).hexdigest()[:12])
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}',source_id):raise ValueError('Invalid source id')
            selected={'kind':kind,'value':value,'id':source_id,'start':start,'pts_offset':offset}
            if kind=='file':selected.update(duration=info['duration'],fps=info['fps'])
            with self.service.state.lock:
                self.capture_enabled=False;self.capture_generation+=1;
                if self.service.monitor:self.service.monitor.set_enabled(False)
                self.capture_mode='test';self.analysis_packet=None
                self.selected_source=selected;self.source_request=dict(selected);self.paused.clear()
                if self.service.slot:self.service.slot.close('operator changed source')
            with self.service.state.lock:
                self.active=validate(DEFAULT);self.config_version=None
            return {**self.session_status(),'suggested_config':self.active}
        if route=='disconnect':
            with self.service.state.lock:
                self.capture_enabled=False;self.capture_generation+=1;
                if self.service.monitor:self.service.monitor.set_enabled(False)
                self.analysis_packet=None;self.paused.set();self.source_request=None
                if self.service.slot:self.service.slot.close('operator disconnected source')
            return self.session_status()
        if route=='acquisition/pause':
            with self.service.state.lock:
                self.capture_enabled=False;self.capture_generation+=1;
                if self.service.monitor:self.service.monitor.set_enabled(False)
                self.analysis_packet=None
            self.service.work.set()
            return self.session_status()
        if route=='acquisition/reset':
            with self.service.state.lock:
                self.capture_enabled=False;self.capture_generation+=1
                if self.service.monitor:self.service.monitor.set_enabled(False)
                self.analysis_packet=None;self.active=validate(DEFAULT)
                self.config_version=None;self.capture_mode='test'
            self.service.work.set()
            return self.session_status()
        if route=='acquisition/resume':
            config=validate(data['config']);mode=data.get('mode','test')
            if mode not in ('test','production'):raise ValueError('mode: test or production')
            if self.capture_enabled and self.service.slot and not self.service.slot.closed:raise ValueError('Pause acquisition before changing its configuration')
            if not self.source_request and (not self.service.slot or self.service.slot.closed):raise ValueError('Open a source before starting acquisition')
            version=hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest()
            snapshot={'version':version,'source_key':self.source_key(),'config':config,'created_at':datetime.now(timezone.utc).isoformat()}
            version_path=self.root/'config-versions'/f'{version}.json'
            if not version_path.exists():atomic_json(version_path,snapshot)
            atomic_json(self.root/'source-configs'/f'{self.source_key()}.json',snapshot)
            atomic_json(self.root/'active.json',config)
            with self.service.state.lock:
                self.active=config;self.capture_mode=mode;self.config_version=version
                self.capture_generation+=1;self.capture_enabled=True;self.analysis_packet=None
            return self.session_status()
        if route=='media':
            if self.selected_source['kind']!='file':raise ValueError('Media pause/seek is only available for a file')
            if 'seek' in data:
                info=self.info(self.selected_source['value']);target=number(data['seek'],0,max(0,info['duration']-.001),'seek')
                with self.service.state.lock:
                    self.capture_generation+=1;self.analysis_packet=None
                    self.selected_source={**self.selected_source,'start':target}
                    self.source_request={**self.selected_source,'media_paused':self.service.source.media_paused.is_set()}
                    if self.service.slot:self.service.slot.close('file seek')
                return self.session_status()
            if not isinstance(data.get('paused'),bool):raise ValueError('paused must be boolean')
            if data['paused']:self.service.source.media_paused.set()
            else:self.service.source.media_paused.clear()
            return self.session_status()
        raise ValueError('Unknown session command')

    def info(self,value):
        path=self.path(value);stat=path.stat();key=(str(path),stat.st_size,stat.st_mtime_ns)
        with self.lock:
            if key in self.info_cache:return dict(self.info_cache[key])
        def numeric(value, default=0):
            try:
                n=float(Fraction(str(value)))
                return n if math.isfinite(n) else default
            except (ValueError,ZeroDivisionError):return default
        result={'path':str(path),'bytes':stat.st_size,'width':0,'height':0,'fps':0,
                'duration':0,'start_time':0,'video_duration':0,'audio':[],
                'video_codec':None,'status':'invalid','warning':''}
        try:
            run=subprocess.run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)],
                               capture_output=True,text=True,timeout=15,check=True)
            raw=json.loads(run.stdout);fmt=raw.get('format',{});streams=raw.get('streams',[])
            videos=[v for v in streams if v.get('codec_type')=='video' and not v.get('disposition',{}).get('attached_pic')]
            audios=[a for a in streams if a.get('codec_type')=='audio']
            origin=numeric(fmt.get('start_time'))
            duration=numeric(fmt.get('duration'))
            # Matroska duration can be an absolute end PTS; MP4 duration is a span.
            if 'matroska' in fmt.get('format_name',''):duration=max(0,duration-origin)
            result.update(start_time=origin,duration=duration,
                          audio=[{'codec':a.get('codec_name'),'channels':a.get('channels')} for a in audios])
            v=videos[0] if videos else None
            if v:
                fps=numeric(v.get('avg_frame_rate'));has_frames=True
                # MediaMTX may leave a video header even in an audio-only fragment.
                if fps<=0:
                    packets=subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-count_packets',
                                            '-show_entries','stream=nb_read_packets','-of','json',str(path)],
                                           capture_output=True,text=True,timeout=15,check=True)
                    has_frames=any(numeric(x.get('nb_read_packets'))>0 for x in json.loads(packets.stdout).get('streams',[]))
                result.update(width=v.get('width',0),height=v.get('height',0),fps=fps or numeric(v.get('r_frame_rate')),
                              video_codec=v.get('codec_name'),video_start_time=numeric(v.get('start_time'),origin),
                              video_duration=numeric(v.get('duration'),duration))
                if has_frames and result['width']>0 and result['height']>0:
                    result['status']='video'
                    video_end=result['video_start_time']-origin+result['video_duration']
                    if duration-video_end>1:result['warning']='Ton/Container läuft länger als die Videospur; das Segment kann Bildlücken enthalten.'
                else:result.update(status='audio_only' if audios else 'no_video',warning='Keine Videopakete; nur Ton bzw. leere Videospur.')
            else:result.update(status='audio_only' if audios else 'no_video',warning='Keine Videospur vorhanden.')
        except (subprocess.SubprocessError,ValueError) as exc:
            result['warning']='Datei nicht prüfbar: '+str(exc)
        with self.lock:
            if len(self.info_cache)>=128:self.info_cache.pop(next(iter(self.info_cache)))
            self.info_cache[key]=dict(result)
        return result

    def preview(self,value,seconds):
        path=self.path(value);seconds=number(seconds,0,10**7,'preview time')
        if self.info(str(path))['status']!='video':raise ValueError('No usable video stream in this segment')
        data=subprocess.check_output(['ffmpeg','-v','error','-ss',str(seconds),'-i',str(path),'-frames:v','1',
                                        '-vf','scale=1280:-2','-f','image2pipe','-vcodec','mjpeg','-'],timeout=30)
        if not data:raise ValueError('No video frame at the requested time; select another time or segment')
        return data

    def get(self,route,query):
        arg=lambda k,d='':query.get(k,[d])[0]
        if route=='session':return self.session_status()
        if route=='source-config':
            key=hashlib.sha256(('file:'+str(self.path(arg('path')))).encode()).hexdigest()
            return read_json(self.root/'source-configs'/f'{key}.json',{}).get('config',DEFAULT)
        if route=='view':return self.view()
        if route.startswith('observe/'):
            from .live_api import LiveApi
            return LiveApi(self.service.state,self.service.status).handle('/api/v1/'+route.removeprefix('observe/'),query,include_test=True)
        if route=='status':return self.status()
        if route=='files':
            p=self.path(arg('path'),True)
            root=max((r for r in self.video_roots if p.is_relative_to(r)),key=lambda r:len(r.parts))
            rows=[]
            for x in sorted(p.iterdir(),key=lambda x:(not x.is_dir(),x.name.lower())):
                try:
                    if not any(x.resolve().is_relative_to(r) for r in self.video_roots):continue
                    if x.is_dir() or x.suffix.lower() in {'.mp4','.mkv','.mov','.avi','.ts','.m4v'}:
                        rows.append({'name':x.name,'path':str(x),'directory':x.is_dir()})
                except OSError:continue
            return {'path':str(p),'parent':str(p.parent) if p!=root else None,'entries':rows[:2000]}
        if route=='info':return self.info(arg('path'))
        if route=='config':
            name=self.config_name(arg('name'));r=read_json(self.root/'configs'/f'{name}.json')
            if r is None:raise ValueError('unknown configuration')
            return r
        if route=='runs':
            return {'runs':[read_json(p) for p in sorted((self.root/'runs').glob('*/result.json'),reverse=True)]}
        if route=='result':return self.reviewed(arg('id'))
        if route=='sample':
            path=self.run_path(arg('id'));wanted=number(float(arg('time','0')),0,10**9,'time')
            closest=None
            with (path/'samples.jsonl').open() as f:
                for line in f:
                    row=json.loads(line)
                    if closest is None or abs(row['media_time']-wanted)<abs(closest['media_time']-wanted):closest=row
                    if row['media_time']>wanted:break
            return closest or {}
        if route=='compare':return self.compare(arg('a'),arg('b'))
        raise ValueError('unknown workbench endpoint')

    @staticmethod
    def config_name(name):
        if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',name):raise ValueError('name: letters, digits, underscore or hyphen (1..64)')
        return name

    def post(self,route,data):
        with self.lock:
            if route in ('source','disconnect','acquisition/pause','acquisition/resume','acquisition/reset','media'):return self.session_command(route,data)
            if route=='config':
                config=validate(data['config']);name=self.config_name(data['name'])
                atomic_json(self.root/'configs'/f'{name}.json',config)
                key=hashlib.sha256(('file:'+str(self.path(data['path']))).encode()).hexdigest() if data.get('path') else self.source_key()
                saved={'source_key':key,'config':config}
                atomic_json(self.root/'config-sources'/f'{name}.json',saved)
                atomic_json(self.root/'source-configs'/f'{key}.json',saved)
                return {'saved':name,'config':config}
            if route=='config/delete':
                name=self.config_name(data['name'])
                path=self.root/'configs'/f'{name}.json'
                if not path.is_file():raise ValueError('unknown configuration')
                # Remove only the named template. Source snapshots and historical versions are independent.
                path.unlink()
                (self.root/'config-sources'/f'{name}.json').unlink(missing_ok=True)
                return {'deleted':name}
            if route=='activate':
                if self.busy or self.pending or (self.current and self.current.get('state')=='running'):raise ValueError('wait for replay completion')
                config=validate(data['config']);atomic_json(self.root/'active.json',config);self.active=config
                # A new run prevents mixing rule versions and identities.
                if self.service.slot:self.service.slot.close('capture configuration changed')
                return {'active':config,'applies':'next live run'}
            if route=='pause':
                self.paused.set()
                if self.service.slot:self.service.slot.close('operator paused live source')
                return {'paused':True}
            if route=='resume':
                if self.busy or self.pending or (self.current and self.current.get('state') in ('running','queued')):raise ValueError('replay still active')
                self.paused.clear();return {'paused':False}
            if route=='cancel':self.cancel.set();return {'cancelling':True}
            if route=='start':
                if self.busy or self.pending or (self.current and self.current.get('state') in ('running','queued')):raise ValueError('only one replay at a time')
                path=self.path(data['path']);config=validate(data['config'])
                if self.info(str(path))['status']!='video':raise ValueError('No usable video stream in this segment')
                mode=data.get('mode','configured')
                if mode not in ('reference','configured','pair'):raise ValueError('mode: reference, configured, pair')
                start=number(data.get('start',0),0,10**7,'start')
                duration=number(data.get('duration',30),.1,3600,'duration')
                self.cancel.clear();self.paused.set()
                with self.service.state.lock:
                    self.capture_enabled=False;self.capture_generation+=1;self.analysis_packet=None
                    if self.service.monitor:self.service.monitor.set_enabled(False)
                self.pending={'path':str(path),'config':config,'mode':mode,'start':start,'duration':duration}
                self.current={'state':'queued','progress':0,'message':'Livequelle beenden / Modelle bereitstellen'}
                if self.service.slot:self.service.slot.close('switch to local replay')
                return dict(self.current)
            if route=='review_loss':
                a=self.reviewed(data['a']);b=self.reviewed(data['b'])
                self.compare(a['id'],b['id'])
                eid=data['event_id'];verdict=data['verdict']
                if not any(e['id']==eid for e in a['messages']):raise ValueError('unknown reference message')
                if a['reviews'].get(eid,{}).get('verdict')!='correct':raise ValueError('reference message must first be visually verified correct')
                if verdict not in ('lost','retained','unclear'):raise ValueError('loss verdict: lost, retained, unclear')
                reviewer=str(data.get('reviewer','')).strip();note=str(data.get('note','')).strip()
                if not reviewer or not note:raise ValueError('reviewer and cross-run visual evidence required')
                row={'a':a['id'],'b':b['id'],'event_id':eid,'verdict':verdict,'reviewer':reviewer,'note':note,
                     'reviewed_at':datetime.now(timezone.utc).isoformat()}
                with (self.run_path(b['id'])/'loss_reviews.jsonl').open('a') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
                return row
            if route=='review':
                path=self.run_path(data['run_id']);result=read_json(path/'result.json')
                event_id=data['event_id'];verdict=data['verdict']
                if verdict not in ('correct','false','unclear'):raise ValueError('verdict: correct, false, unclear')
                if not any(e['id']==event_id for e in result.get('messages',[])):raise ValueError('unknown message')
                reviewer=str(data.get('reviewer','')).strip();note=str(data.get('note','')).strip()
                if not reviewer or not note:raise ValueError('reviewer and visual evidence note required')
                review={'event_id':event_id,'verdict':verdict,'reviewer':reviewer,'note':note,
                        'reviewed_at':datetime.now(timezone.utc).isoformat()}
                with (path/'reviews.jsonl').open('a') as f:f.write(json.dumps(review,ensure_ascii=False)+'\n')
                return review
        raise ValueError('unknown workbench command')

    def execute_pending(self):
        with self.lock:
            task=self.pending;self.pending=None
            if task:self.busy=True
        if not task:return
        try:
            info=self.info(task['path'])
            if info['status']!='video':raise ValueError('No usable video stream in this segment')
            if task['start']>=info['duration'] and info['duration']>0:raise ValueError('start beyond end of video')
            digest=sha256(task['path']);pair=uuid.uuid4().hex
            variants=['reference','configured'] if task['mode']=='pair' else [task['mode']]
            for variant in variants:
                if self.cancel.is_set() or self.service.stop.is_set():break
                self._run(task,info,digest,pair,variant)
                if self.current.get('state')=='failed':break
        except Exception as exc:
            with self.lock:self.current={'state':'failed','error':f'{type(exc).__name__}: {exc}'}
        finally:
            with self.lock:
                self.busy=False
                if self.cancel.is_set():self.current={**(self.current or {}),'state':'cancelled'}

    def _run(self,task,info,digest,pair,variant):
        key=uuid.uuid4().hex;path=self.root/'runs'/key;path.mkdir(parents=True)
        config=task['config'] if variant=='configured' else DEFAULT
        enabled=any(a['enabled'] for a in config['areas'])
        delays=self.service.config.telemetry.consumer_delays_s
        stale_after=max(delays) if delays else 300
        flow=BibFlow(CapturePolicy(),MomentStore(),Scheduler(per_track=2,order='promise',stale_after=stale_after),
                     attributor=TorsoAttributor(history_s=120.0), regions=RegionEvaluator(config) if enabled else None)
        # A separate evaluator measures the reference against the same spatial definition without filtering it.
        observer=flow.regions or RegionEvaluator(task['config'])
        context=SourceContext('local-video',key)
        pipeline=TrackingPipeline(self.service.detector,self.service.tracker_factory(),info['width'],info['height'],context=context,retain_history=False)
        result={'id':key,'pair':pair,'variant':variant,'state':'running','path':task['path'],'sha256':digest,
                'config':config,'comparison_config':task['config'],'start':task['start'],'duration':task['duration'],
                'source_start':info['start_time'],'width':info['width'],'height':info['height'],
                'source_stat':{'size':Path(task['path']).stat().st_size,'mtime_ns':Path(task['path']).stat().st_mtime_ns},
                'analysis_hz':self.service.config.analysis.max_rate_hz,'extractor':self.service.config.bib.extractor,
                'version':self.service.version,'analysis':asdict(self.service.config.analysis),
                'flow_settings':{'capture':flow.policy.settings(),'stale_after':stale_after,'per_track':2,'order':'promise',
                                 'attribution':flow.attributor.producer.to_dict(),'aggregation':flow.aggregation.producer.to_dict()},
                'detector':{k:getattr(self.service.detector,k,None) for k in ('model_id','revision','input_size','confidence')},
                'ocr_producer':self.service.extractor.producer.to_dict() if hasattr(self.service.extractor,'producer') else None,
                'code_sha256':{p.name:sha256(p) for p in sorted(Path(__file__).parent.glob('*.py')) if not p.name.startswith('test_')},
                'knowledge_time_basis':'offline media order; use available_wall_s for actual processing availability',
                'created_at':datetime.now(timezone.utc).isoformat(),
                'messages':[],'tracks':{},'progress':0,'mode':'offline_sequential',
                'quality':'unreviewed; no automatic correctness or recall claims'}
        atomic_json(path/'manifest.json',result);atomic_json(path/'result.json',result)
        with self.lock:self.current={'id':key,'state':'running','variant':variant,'progress':0}
        reader=FrameReader(probe_video(task['path']),start=task['start'],duration=task['duration'],
                           cadence=self.service.config.analysis.max_rate_hz,context=context,pts_offset=info['start_time'])
        started=time.monotonic();cpu=time.process_time();child0=resource.getrusage(resource.RUSAGE_CHILDREN)
        usage=ResourceUsage();peak=0;tree_peak=0;ocr_s=0;selection_s=0;frames=0;executed=0;max_queue=0;delays=[];waits=[]
        announced={};queued_at={};frame_started={};last_save=0
        handles={name:(path/f'{name}.jsonl').open('w') for name in ('samples','attempts','jobs','telemetry')}
        def write(name,row):handles[name].write(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n')
        stream=pipeline.run(reader)
        try:
            for frame,obs in stream:
                if self.cancel.is_set() or self.service.stop.is_set():break
                tick=time.monotonic();t=frame.timestamp;frame_started[t]=tick;frames+=1
                persons=[(o.track_id,tuple(o.bbox),o.frame_context) for o in obs]
                sel=time.monotonic();flow.capture(t,persons,frame.image)
                states=flow.region_decisions if enabled else observer.evaluate(t,persons)
                selection_s+=time.monotonic()-sel
                for tid in flow.identity_resets:announced.pop(tid,None)
                for job in flow.scheduler._live():queued_at.setdefault(job._seq,time.monotonic())
                max_queue=max(max_queue,sum(flow.scheduler.pending().values()))
                while (job:=flow.scheduler.next(t)) is not None:
                    if self.cancel.is_set() or self.service.stop.is_set():flow.skip(job,'cancelled');break
                    if self.service.extractor is None:flow.skip(job,'extractor_disabled');continue
                    begin=time.monotonic();waits.append(begin-queued_at.pop(job._seq,begin))
                    try:
                        attempt,=self.service.extractor.extract([flow.query(job)])
                    except Exception:
                        flow.skip(job,'extractor_error')
                        raise
                    service=time.monotonic()-begin;ocr_s+=service;executed+=1
                    applied=flow.apply(job,attempt,t)
                    write('attempts',applied.attempt.to_dict())
                    for tid in applied.touched:
                        state=flow.aggregation.state(tid,flow.readings[tid],flow.asked[tid],t).to_dict()
                        if state['status']=='plausible' and announced.get(tid)!=state['leader']:
                            announced[tid]=state['leader'];rs=[r for r in flow.readings[tid] if r.number==state['leader']]
                            event={'id':str(len(result['messages'])),'track_id':tid,'epoch':states.get(tid,{}).get('epoch',0),
                                   'number':state['leader'],'media_time':job.moment.media_time,'known_at':t,
                                   'available_wall_s':time.monotonic()-started,'evidence_media_times':sorted({r.media_time for r in rs})}
                            result['messages'].append(event)
                    delays.append(time.monotonic()-frame_started.get(job.moment.media_time,tick))
                    for pending in flow.scheduler._live():queued_at.setdefault(pending._seq,time.monotonic())
                    max_queue=max(max_queue,sum(flow.scheduler.pending().values()))
                for job in flow.scheduler.finished:write('jobs',job.to_dict())
                flow.scheduler.finished.clear();flow.store.release_older_than(t)
                drawn=[]
                for o in obs:
                    decision=states[o.track_id];tid=str(o.track_id)
                    track=result['tracks'].setdefault(tid,{'track_id':o.track_id,'first':t,'last':t,'states':[],
                                                        'inside':False,'outside':False,'crossings':[]})
                    track['last']=t
                    if decision['relevance'] not in track['states']:track['states'].append(decision['relevance'])
                    track['inside'] |= any(s['inside'] for s in decision['areas'])
                    track['outside'] |= bool(decision['areas']) and not any(s['inside'] for s in decision['areas'])
                    for a in decision['areas']:
                        if a['crossed_at'] is not None:track['crossings'].append({'area':a['area_id'],'time':a['crossed_at']})
                    bib=flow.aggregation.state(o.track_id,flow.readings[o.track_id],flow.asked[o.track_id],t).to_dict()
                    drawn.append({'track_id':o.track_id,'bbox':list(o.bbox),'decision':decision,'bib':bib})
                write('samples',{'media_time':t,'tracks':drawn})
                resources=usage.sample();rss=resources['process']['memory_rss_bytes'] or 0;peak=max(peak,rss)
                resources['child_rss_bytes']=child_rss_bytes();tree_peak=max(tree_peak,rss+resources['child_rss_bytes'])
                write('telemetry',{'media_time':t,'elapsed_s':time.monotonic()-started,'resources':resources,
                                   'queue':flow.scheduler.pending(),'avoided_base':flow.avoided_base})
                result['progress']=min(1,max(0,(t-info['start_time']-task['start'])/task['duration']))
                with self.lock:self.current={'id':key,'state':'running','variant':variant,'progress':result['progress'],'frames':frames,'ocr':executed}
                if time.monotonic()-last_save>2:
                    atomic_json(path/'result.json',result);last_save=time.monotonic()
                    for f in handles.values():f.flush()
                pipeline.summaries.clear()
            result['state']='cancelled' if self.cancel.is_set() or self.service.stop.is_set() else 'completed'
        except Exception as exc:
            result.update(state='failed',error=f'{type(exc).__name__}: {exc}')
        finally:
            stream.close()
            end_time=info['start_time']+task['start']+task['duration']
            while (pending:=flow.scheduler.next(end_time)) is not None:
                flow.skip(pending,'cancelled' if result['state']=='cancelled' else 'run_ended')
            for finished in flow.scheduler.finished:write('jobs',finished.to_dict())
            flow.scheduler.finished.clear()
            for f in handles.values():f.close()
            wall=time.monotonic()-started;children=resource.getrusage(resource.RUSAGE_CHILDREN)
            stat=Path(task['path']).stat()
            if {'size':stat.st_size,'mtime_ns':stat.st_mtime_ns} != result['source_stat']:
                result.update(state='failed',error='source file changed during replay; comparison invalid')
            def dist(values):
                s=sorted(values)
                return {'n':len(s),'p50':s[len(s)//2] if s else None,'p95':s[min(len(s)-1,int(len(s)*.95))] if s else None,'max':max(s) if s else None}
            classification=Counter()
            for track in result['tracks'].values():
                classification['inside']+=int(track['inside']);classification['outside']+=int(track['outside'])
                for state in track['states']:classification[state]+=1
            result['metrics']={'classification_tracks':dict(classification),'frames':frames,'tracks':len(result['tracks']),'ocr_executed':executed,
                               'avoided_base':flow.avoided_base,'wall_s':wall,'process_cpu_s':time.process_time()-cpu,
                               'child_cpu_s':children.ru_utime+children.ru_stime-child0.ru_utime-child0.ru_stime,
                               'process_cpu_percent':100*(time.process_time()-cpu)/wall if wall else None,
                               'sampled_peak_rss_bytes':peak,'sampled_process_tree_peak_rss_bytes':tree_peak,'ocr_s':ocr_s,'selection_s':selection_s,
                               'pipeline':asdict(pipeline.stats),'max_queue':max_queue,'pending_end':flow.scheduler.pending(),
                               'job_outcomes':dict(flow.scheduler.outcomes),'queue_wait_wall_s':dist(waits),
                               'capture_to_ocr_wall_s':dist(delays),'reserve_evicted':flow.store.evicted}
            if result['state']=='completed':result['progress']=1
            atomic_json(path/'result.json',result)
            with self.lock:self.current={k:result[k] for k in ('id','state','variant','progress')}

    def reviewed(self,key):
        p=self.run_path(key);r=read_json(p/'result.json');reviews={}
        if (p/'reviews.jsonl').exists():
            for line in (p/'reviews.jsonl').read_text().splitlines():
                row=json.loads(line);reviews[row['event_id']]=row
        r['reviews']=reviews
        r['quality_counts']=dict(Counter(reviews.get(e['id'],{}).get('verdict','unclear') for e in r.get('messages',[])))
        return r

    def compare(self,a,b):
        a,b=self.reviewed(a),self.reviewed(b)
        for field in ('sha256','start','duration','analysis_hz','extractor','analysis','version','code_sha256','flow_settings','detector','ocr_producer'):
            if a[field]!=b[field]:raise ValueError(f'incomparable runs: {field} differs')
        if a['state']!='completed' or b['state']!='completed':raise ValueError('comparison requires completed runs')
        # Candidate correspondences, not automatic physical identity or correctness.
        missing=[]
        for e in a['messages']:
            match=any(x['number']==e['number'] and abs(x['media_time']-e['media_time'])<=2 for x in b['messages'])
            if not match:missing.append({**e,'reference_review':a['reviews'].get(e['id']),
                                        'meaning':'no same-number message within 2 s; requires cross-run visual identity review'})
        loss_reviews={}
        file=self.run_path(b['id'])/'loss_reviews.jsonl'
        if file.exists():
            for line in file.read_text().splitlines():
                row=json.loads(line)
                if row['a']==a['id']:loss_reviews[row['event_id']]=row
        # A revised source judgement invalidates a previous loss judgement for counting.
        confirmed_losses=[r for eid,r in loss_reviews.items() if r['verdict']=='lost' and a['reviews'].get(eid,{}).get('verdict')=='correct']
        return {'a':a,'b':b,'missing_candidates':missing,'loss_reviews':loss_reviews,'verified_lost_correct_messages':len(confirmed_losses),
                'warning':'Keine automatische Genauigkeit/Recall. Gleiche Nummer/Zeit beweist keine gleiche Person. Offline sequenziell, kein Live-Lastnachweis.'}
