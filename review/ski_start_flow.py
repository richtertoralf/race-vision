"""Test-only start-zone capture with bounded, image-distinct OCR evidence."""
from collections import defaultdict
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from PIL import Image

from racevision.bib import crop_box
from racevision.bib_flow import BibFlow
from racevision.moments import TrackMoment, encode_pixels
from racevision.scheduler import Job
from racevision.scene import Zone
from live_v2_variants import V7

ZONE = Zone('start_reading', ((.22,.20),(.57,.20),(.57,.75),(.22,.75)))
MASK = (.20,.79,.81,.94)


def mask_overlay(image, origin=(0,0), full_size=None):
    result=image.copy()
    height,width=(image.shape[:2] if full_size is None else full_size)
    x0,y0=origin
    a,b,c,d=(int(MASK[0]*width)-x0,int(MASK[1]*height)-y0,
             int(MASK[2]*width)-x0,int(MASK[3]*height)-y0)
    a,b=max(0,a),max(0,b);c,d=min(result.shape[1],c),min(result.shape[0],d)
    if a<c and b<d:result[b:d,a:c]=127
    return result


def signature(image,size):
    return np.asarray(Image.fromarray(image).convert('L').resize(size),dtype=np.float32)


def different(a,b,mean=.25,maximum=2):
    delta=np.abs(a-b)
    return float(delta.mean())>mean or (maximum is not None and float(delta.max())>maximum)


def torso_signature(image,box):
    x1,y1,x2,y2=box
    a=max(0,int(x1+.05*(x2-x1)));c=min(image.shape[1],int(x1+.95*(x2-x1)))
    b=max(0,int(y1+.15*(y2-y1)));d=min(image.shape[0],int(y1+.85*(y2-y1)))
    if a>=c or b>=d:return None
    return signature(image[b:d,a:c],(32,48))


class MaskedV7(V7):
    def __init__(self):
        super().__init__()
        self.producer=replace(self.producer,name='ski_start_v7',version='1',
            settings={**self.producer.settings,'excluded_overlay_normalized':MASK})

    def extract(self,queries):
        answers=super().extract(queries)
        output=[]
        for query,answer in zip(queries,answers):
            w,h=query.frame.width,query.frame.height
            x1,y1,x2,y2=MASK[0]*w,MASK[1]*h,MASK[2]*w,MASK[3]*h
            def allowed(e):
                if e.region is None:return False
                a,b,c,d=e.region
                return min(c,x2)<=max(a,x1) or min(d,y2)<=max(b,y1)
            output.append(replace(answer,evidence=tuple(e for e in answer.evidence if allowed(e))))
        return output


class SkiStartFlow(BibFlow):
    def __init__(self,*args,output,**kwargs):
        super().__init__(*args,**kwargs)
        self.output=Path(output)
        self.output.mkdir(parents=True,exist_ok=True)
        (self.output/'reference_views').mkdir(exist_ok=True)
        self._selected=defaultdict(int);self._used=defaultdict(int)
        self._last={};self._views=defaultdict(list)
        self._reference_last={};self._reference_count=defaultdict(int)
        self._scene=None;self._scene_changed=None;self._run_id=None
        self.scheduler.per_track=15
        original_next=self.scheduler.next
        def next_job(now):
            while (job:=original_next(now)) is not None:
                track=job.moment.track_id
                if self._used[track]>=15:
                    self.scheduler.skip(job,'track_read_budget');continue
                self._used[track]+=1
                return job
            return None
        self.scheduler.next=next_job

    def _record(self,name,row):
        with (self.output/f'{name}.jsonl').open('a') as handle:
            handle.write(json.dumps({'wall_time':time.time(),**row})+'\n')

    def capture(self,t,persons,image=None,captured_at=None):
        if image is None:return []
        now=t if captured_at is None else captured_at
        masked=mask_overlay(image)
        sig=signature(masked,(64,36))
        fresh=self._scene is None or different(sig,self._scene)
        if fresh:self._scene=sig;self._scene_changed=t
        static=t-self._scene_changed
        if persons and persons[0][2].source:self._run_id=persons[0][2].source.run_id
        run=self._run_id
        self._record('content',{'run_id':run,'media_time':t,'known_at':now,
            'different_scene':fresh,'similar_since_s':static,'static_interval':static>1.5,
            'signature_sha256':hashlib.sha256(sig.astype(np.uint8).tobytes()).hexdigest()})
        secured=[];decisions=[]
        boxes=tuple((track,tuple(box)) for track,box,_ in persons)
        for track,box,frame in persons:
            x1,y1,x2,y2=box;w=x2-x1;h=y2-y1
            eligible=w>0 and h>=.2*frame.height and ZONE.contains(((x1+x2)/2/frame.width,(y1+.45*h)/frame.height))
            reason='outside_or_small'
            if eligible and fresh:
                # Save blind geometry-selected views independently of OCR output and budget.
                if self._reference_count[track]<20 and t-self._reference_last.get(track,-1e9)>=10:
                    pad=(max(0,int(x1-.2*w)),max(0,int(y1-.08*h)),
                         min(frame.width,int(x2+.2*w)),min(frame.height,int(y2+.08*h)))
                    a,b,c,d=pad
                    filename=f'{frame.source.run_id}_T{track}_{t:.3f}.jpg'
                    path=self.output/'reference_views'/filename
                    if path.exists():raise ValueError('reference view already exists')
                    Image.fromarray(masked[b:d,a:c]).save(path,quality=95)
                    self._reference_count[track]+=1;self._reference_last[track]=t
                    self._record('reference_index',{'run_id':frame.source.run_id,'track_id':track,
                        'media_time':t,'known_at':now,'person_box':box,'crop_box':pad,'file':filename,
                        'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
                count=self._selected[track]
                interval=.5 if count<3 else 7
                view=torso_signature(masked,box)
                if count>=15:reason='track_read_budget'
                elif t-self._last.get(track,-1e9)<interval:reason='cadence'
                elif view is None:reason='empty_torso'
                elif any(not different(view,old,1.5,None) for old in self._views[track]):reason='duplicate_person_view'
                else:
                    crop=crop_box(box,frame.width,frame.height,self.crop_config)
                    if crop is not None:
                        a,b,c,d=crop
                        moment=TrackMoment(f'{track}@{t:.3f}',frame,track,tuple(box),tuple(crop),boxes,now,
                            'base',{'height_px':h,'overlay_masked':True},pixels=encode_pixels(masked[b:d,a:c]))
                        self.scheduler.submit(Job(moment,'base',now))
                        self.base_moments+=1;self._selected[track]+=1;self._last[track]=t
                        self._views[track].append(view);secured.append(moment);reason='selected'
            elif eligible:reason='duplicate_scene'
            decisions.append({'track_id':track,'eligible':eligible,'reason':reason,
                'selected':self._selected[track],'started':self._used[track]})
        self._record('selection',{'run_id':run,'media_time':t,'known_at':now,'decisions':decisions})
        return secured

    def apply(self,job,attempt,finish):
        result=super().apply(job,attempt,finish)
        # No reserve path: a reading cannot implicitly schedule extra images.
        self.follow_until.clear()
        return result

    def forget(self,track_id,now=None):
        super().forget(track_id,now)
        for table in (self._selected,self._used,self._last,self._views,self._reference_last,self._reference_count):
            table.pop(track_id,None)
