"""Test-only multi-region OCR, cut isolation and bounded live capture."""
from collections import defaultdict,deque
from dataclasses import replace,dataclass
import hashlib,json,time
from pathlib import Path
import numpy as np
from PIL import Image
from racevision.bib import crop_box
from racevision.bib_flow import BibFlow,Applied
from racevision.bib_evidence import BibQuery
from racevision.bib_track import Aggregation,PLAUSIBLE,UNRESOLVED,number_of
from racevision.moments import TrackMoment,encode_pixels
from racevision.scheduler import Job
from racevision.doctr_reader import DoctrSpotter
from live_v2_variants import V7

REGIONS={'torso':(.05,.12,.95,.68),'lower':(.05,.55,.95,.97)}


def record(path,row):
    with Path(path).open('a') as f:f.write(json.dumps({'wall_time':time.time(),**row})+'\n')


def layout(path):return json.loads(Path(path).read_text())


def mask(image,origin,full_size,rectangles):
    output=image.copy();height,width=full_size;x,y=origin
    for a,b,c,d in rectangles:
        a,b,c,d=int(a*width)-x,int(b*height)-y,int(c*width)-x,int(d*height)-y
        a,b=max(0,a),max(0,b);c,d=min(output.shape[1],c),min(output.shape[0],d)
        if a<c and b<d:output[b:d,a:c]=127
    return output


def overlaps(region,rectangles,width,height):
    a,b,c,d=region
    return any(min(c,z*width)>max(a,x*width) and min(d,v*height)>max(b,y*height) for x,y,z,v in rectangles)


def active_masks(image,cfg):
    rectangles=list(cfg['masks']);height,width=image.shape[:2]
    gray=np.asarray(Image.fromarray(image).convert('L'),dtype=np.float32)
    for rule in cfg.get('conditional_panels',[]):
        x0,y0,x1,y1=rule['rect'];ys=np.linspace(int((y0+.02)*height),int((y1-.02)*height),30).astype(int);xs=np.linspace(int((x0+.02)*width),int((x1-.02)*width),40).astype(int)
        left=gray[ys,int((x0-.013)*width)]-gray[ys,int((x0+.013)*width)]
        right=gray[ys,int((x1+.013)*width)]-gray[ys,int((x1-.013)*width)]
        top=gray[int((y0-.012)*height),xs]-gray[int((y0+.012)*height),xs]
        if np.mean(left>12)>=.55 and np.mean(right>12)>=.55 and np.mean(top>12)>=.6:rectangles.append(rule['mask_rect'])
    return rectangles


@dataclass(frozen=True)
class CapturedQuery(BibQuery):
    capture_quality:dict=None


def fingerprint(image):return np.asarray(Image.fromarray(image).convert('L').resize((96,54)),dtype=np.float32)


class CutWatch:
    def __init__(self):self.previous=None;self.previous_masks=[];self.last_cut=-1e9
    def update(self,image,t,rectangles):
        current=fingerprint(image)
        if self.previous is None:self.previous=current;self.previous_masks=rectangles;return False,{'mean':0,'changed_fraction':0}
        union=self.previous_masks+rectangles
        delta=np.abs(mask(current,(0,0),current.shape,union)-mask(self.previous,(0,0),current.shape,union))
        valid=mask(np.full(current.shape,255,np.uint8),(0,0),current.shape,union)==255
        self.previous=current;self.previous_masks=rectangles
        pixels=valid[8:40].reshape(4,8,6,16).sum(axis=(1,3))
        sums=delta[8:40].reshape(4,8,6,16).sum(axis=(1,3))
        usable=pixels>=64;blocks=sums[usable]/pixels[usable]
        changed=float(np.mean(blocks>12)) if blocks.size else 0;mean=float(blocks.mean()) if blocks.size else 0
        cut=blocks.size>=6 and changed>=.55 and mean>=16 and t-self.last_cut>=2
        if cut:self.last_cut=t
        return cut,{'mean':mean,'changed_fraction':changed,'usable_tiles':int(blocks.size)}


class Exact3(Aggregation):
    def state(self,track_id,readings,attempts,as_of):
        state=super().state(track_id,readings,attempts,as_of)
        counts={}
        for r in readings:
            if r.known_at<=as_of and r.score>=self.min_score:counts.setdefault(r.number,set()).add(r.media_time)
        counts={number:self._separated(times) for number,times in counts.items()}
        if not counts:return state
        leader=max(counts,key=lambda n:(counts[n],len(n)))
        competitors=[v for n,v in counts.items() if n!=leader and len(n)==len(leader)]
        plausible=counts[leader]>=3 and all(counts[leader]>=2*v for v in competitors)
        return replace(state,leader=leader,status=PLAUSIBLE if plausible else UNRESOLVED)


def select_regions(attempt,person,rectangles,frame_size):
    x,y,c,d=person;w,h=c-x,d-y;width,height=frame_size
    if w<=0 or h<=0:return ()
    choices=[]
    for e in attempt.evidence:
        if e.region is None or overlaps(e.region,rectangles,width,height):continue
        hypotheses=tuple(v for v in e.hypotheses if number_of(v.text) is not None and v.score>=.5)
        if not hypotheses:continue
        a,b,c,d=e.region;rw,rh=(c-a)/w,(d-b)/h;cx,cy=((a+c)/2-x)/w,((b+d)/2-y)/h
        if .05<=rw<=.95 and .015<=rh<=.25 and .05<=cx<=.95 and .12<=cy<=.97:
            choices.append(replace(e,hypotheses=hypotheses))
    if not choices:return ()
    return (max(choices,key=lambda e:(e.region[3]-e.region[1],max(v.score for v in e.hypotheses))),)


class BiathlonReader(V7):
    def __init__(self,output,layout_path,variant='P1'):
        super().__init__();self.output=Path(output);self.layout_path=layout_path
        (self.output/'ocr_inputs').mkdir(parents=True,exist_ok=True)
        self.producer=replace(self.producer,name='biathlon_multi_region',version=variant,settings={'detector':'db_mobilenet_v3_large','size':384,'recognizer':'parseq','regions':REGIONS,'horizontal_body':(.05,.05,.95,.95)})
    def extract(self,queries):
        answers=[]
        for query in queries:
            cfg=layout(self.layout_path);quality=getattr(query,'capture_quality',None) or {};rectangles=quality.get('overlay_masks',cfg['masks']);version=quality.get('overlay_layout_version',cfg['version']);parts=[];raw=[];inputs=[]
            x,y,c,d=query.person_bbox;w,h=c-x,d-y;ox,oy,_,_=query.crop_bbox
            regions=REGIONS if w<=1.2*h else {'horizontal_body':(.05,.05,.95,.95)}
            for name,(a,b,z,v) in regions.items():
                box=(max(query.crop_bbox[0],int(x+a*w)),max(query.crop_bbox[1],int(y+b*h)),min(query.crop_bbox[2],int(x+z*w)),min(query.crop_bbox[3],int(y+v*h)))
                a,b,c,d=box
                if a>=c or b>=d:continue
                pixels=query.pixels[b-oy:d-oy,a-ox:c-ox].copy()
                pixels=mask(pixels,(a,b),(query.frame.height,query.frame.width),rectangles)
                region_query=BibQuery(query.frame,query.track_id,query.person_bbox,box,pixels)
                basename=f'{query.frame.source.run_id}_T{query.track_id}_{query.frame.timestamp:.3f}_{name}.png'
                dest=self.output/'ocr_inputs'/basename
                if dest.exists():raise ValueError('Refuse to overwrite OCR input')
                Image.fromarray(pixels).save(dest)
                if float(np.mean(pixels==127))>=.85:
                    from racevision.bib_evidence import BibAttempt
                    attempt=BibAttempt(query.frame,query.track_id,query.person_bbox,box,self.producer,())
                else:attempt=DoctrSpotter.extract(self,[region_query])[0]
                raw.append({'kind':name,'crop_bbox':box,'evidence':[e.to_dict() for e in attempt.evidence]})
                inputs.append({'kind':name,'file':basename,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'crop_bbox':box})
                parts.extend(select_regions(attempt,query.person_bbox,rectangles,(query.frame.width,query.frame.height)))
            # One strongest observation per number in this frame; repeated placements are not extra votes.
            unique={}
            for e in parts:
                n=e.hypotheses[0].text.strip()
                if n not in unique or e.hypotheses[0].score>unique[n].hypotheses[0].score:unique[n]=e
            from racevision.bib_evidence import BibAttempt
            answer=BibAttempt(query.frame,query.track_id,query.person_bbox,query.crop_bbox,self.producer,tuple(unique.values()))
            record(self.output/'raw_ocr.jsonl',{'run_id':query.frame.source.run_id,'track_id':query.track_id,'media_time':query.frame.timestamp,'layout_version':version,'overlay_masks':rectangles,'inputs':inputs,'raw':raw,'selected_evidence':[e.to_dict() for e in answer.evidence]})
            answers.append(answer)
        return answers


class BiathlonFlow(BibFlow):
    def __init__(self,*args,output,layout_path=None,**kwargs):
        super().__init__(*args,**kwargs);self.output=Path(output);self.layout_path=layout_path;self.segment=1;self._last={};self._recent=defaultdict(deque);self._scene=None
        self.scheduler.per_track=2;self.scheduler.max_pending=16;self.scheduler.stale_after=3;self.scheduler.order='media_time'
    @staticmethod
    def query(job):
        base=BibFlow.query(job)
        return CapturedQuery(base.frame,base.track_id,base.person_bbox,base.crop_bbox,base.pixels,job.moment.quality)
    def cut(self,t):
        self.segment+=1
        for track in list(self._last):self.scheduler.cancel_track(track,'camera_cut')
        self.attributor._seen.clear();self.follow_until.clear();self._scene=None
    def capture(self,t,persons,image=None,captured_at=None):
        if image is None:return []
        cfg=layout(self.layout_path) if self.layout_path else {'version':0,'masks':[]};rectangles=active_masks(image,cfg);masked=mask(image,(0,0),image.shape[:2],rectangles)
        sig=fingerprint(masked);fresh=self._scene is None or float(np.abs(sig-self._scene).mean())>.25
        if fresh:self._scene=sig
        result=[];decisions=[];boxes=tuple((track,tuple(box)) for track,box,_ in persons)
        pending=defaultdict(int)
        for job in self.scheduler._live():pending[job.moment.track_id]+=1
        for track,box,frame in persons:
            recent=self._recent[track]
            while recent and t-recent[0]>=20:recent.popleft()
            if box[3]-box[1]<.04*frame.height or max((box[3]-box[1])/frame.height,(box[2]-box[0])/frame.width)<.12:reason='small_person'
            elif not fresh:reason='repeated_scene'
            elif pending[track]>=2:reason='pending_limit'
            elif len(recent)>=12:reason='window_budget'
            elif t-self._last.get(track,-1e9)<.6:reason='cadence'
            else:
                crop=crop_box(box,frame.width,frame.height,self.crop_config)
                if crop is None:reason='empty_crop'
                else:
                    a,b,c,d=crop;now=t if captured_at is None else captured_at
                    moment=TrackMoment(f'{track}@{t:.3f}',frame,track,tuple(box),tuple(crop),boxes,now,'base',{'height_px':box[3]-box[1],'camera_segment':self.segment,'overlay_masks':rectangles,'overlay_layout_version':cfg['version']},pixels=encode_pixels(masked[b:d,a:c]))
                    self.scheduler.submit(Job(moment,'base',now));self.base_moments+=1;recent.append(t);self._last[track]=t;result.append(moment);reason='selected'
            decisions.append({'track_id':track,'reason':reason,'selected_in_20_s':len(recent),'camera_segment':self.segment})
        run=persons[0][2].source.run_id if persons else None
        record(self.output/'selection.jsonl',{'run_id':run,'media_time':t,'known_at':captured_at,'camera_segment':self.segment,'overlay_layout_version':cfg['version'],'overlay_masks':rectangles,'decisions':decisions})
        return result
    def apply(self,job,attempt,finish):
        if job.moment.quality['camera_segment']!=self.segment:
            self.scheduler.skip(job,'camera_cut_inflight')
            return Applied(replace(attempt,evidence=(),known_at=finish,status='error'))
        result=super().apply(job,attempt,finish);self.follow_until.clear();return result
    def forget(self,track_id,now=None):
        super().forget(track_id,now);self._last.pop(track_id,None);self._recent.pop(track_id,None)
