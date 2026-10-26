#!/usr/bin/env python3
"""Causal joint OCR/ownership/evidence comparison on one shared genuine track trace."""

import argparse
from dataclasses import asdict,replace
import hashlib
import json
import resource
import sys
import time
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from PIL import Image
from racevision.bib_evidence import BibAttempt,BibQuery
from racevision.bib_flow import BibFlow
from racevision.context import FrameContext
from racevision.live_state import EventLog,LiveState
from racevision.moments import CapturePolicy,MomentStore
from racevision.observation import Observation
from racevision.scheduler import Scheduler
from review.linda_combined_components import CombinedExtractor,aggregation_and_owner


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def exact_attempt(attempt):
    row=attempt.to_dict()
    row.update(person_bbox=list(attempt.person_bbox),crop_bbox=list(attempt.crop_bbox),known_at=attempt.known_at)
    row['evidence']=[asdict(e) for e in attempt.evidence]
    return row


class CachedExtractor:
    def __init__(self,extractor,directory,variant,recorded=None):
        self.extractor=extractor;self.directory=directory;self.variant=variant
        self.recorded=recorded
        self.family='softgate' if 'softgate' in variant else 'base' if variant=='baseline_v3' else 'gate' if 'gate' in variant else 'fallback' if 'fallback' in variant else 'crop'
        self.code_hash=sha(Path(__file__).with_name('linda_combined_components.py'))
        if self.family=='softgate':
            self.code_hash+=sha(Path(__file__).with_name('linda_combined_softgate.py'))
        directory.mkdir(parents=True,exist_ok=True);(directory/'images').mkdir(exist_ok=True)
        self.calls=[]

    def evaluate(self,job):
        if self.recorded is not None:
            record=self.recorded[len(self.calls)]
            row=json.loads((self.directory/(record['cache_key']+'.json')).read_text())
            q=row['query'];moment=job.moment
            if q['track_id']!=moment.track_id or q['frame']['timestamp']!=moment.media_time or tuple(q['crop_bbox'])!=moment.crop_bbox:
                raise ValueError('recorded service sequence belongs to different job')
            attempt=BibAttempt.from_dict(row['attempt'])
            self.calls.append(record)
            return attempt,record['decode_wall_s']+record['model_wall_s']
        start,cpu=time.perf_counter(),time.process_time();query=BibFlow.query(job)
        decode_wall,decode_cpu=time.perf_counter()-start,time.process_time()-cpu
        meta={'frame':query.frame.to_dict(),'track_id':query.track_id,'person_bbox':query.person_bbox,
              'crop_bbox':query.crop_bbox,'pixels_sha256':hashlib.sha256(query.pixels.tobytes()).hexdigest()}
        key=hashlib.sha256(json.dumps([self.family,meta],sort_keys=True).encode()).hexdigest()
        path=self.directory/(key+'.json')
        hit=path.exists()
        if hit:
            row=json.loads(path.read_text())
            if row['components_sha256']!=self.code_hash:raise ValueError('cache producer code differs')
            attempt=BibAttempt.from_dict(row['attempt'])
        else:
            start,cpu=time.perf_counter(),time.process_time()
            attempt,=self.extractor.extract([query])
            wall,used_cpu=time.perf_counter()-start,time.process_time()-cpu
            jpeg_sha=hashlib.sha256(job.moment.pixels).hexdigest()
            image=self.directory/'images'/(jpeg_sha+'.jpg')
            if not image.exists():image.write_bytes(job.moment.pixels)
            row={'key':key,'family':self.family,'components_sha256':self.code_hash,
                 'query':meta,'jpeg_sha256':jpeg_sha,'first_measured_variant':self.variant,
                 'model_wall_s':wall,'model_cpu_s':used_cpu,'attempt':exact_attempt(attempt)}
            path.write_text(json.dumps(row,indent=2)+'\n')
        if self.variant!='baseline_v3':attempt=replace(attempt,producer=self.extractor.producer)
        self.calls.append({'cache_key':key,'cache_hit':hit,'decode_wall_s':decode_wall,
            'model_wall_s':row['model_wall_s'],'model_cpu_s':row['model_cpu_s'],
            'required_cpu_s':decode_cpu+row['model_cpu_s']})
        return attempt,decode_wall+row['model_wall_s']


def simulate(ep,trace,inputs_root,extractor,variant):
    aggregation,owner=aggregation_and_owner(variant)
    scheduler=Scheduler(stale_after=60,per_track=2,order='promise')
    flow=BibFlow(CapturePolicy(),MomentStore(),scheduler,owner,aggregation)
    events=[];state=LiveState('linda_combined',aggregation,events=EventLog(sink=events.append))
    state.start_run(ep['episode_id'],1280,720,4)
    free=ep['frames'][0]['media_time'];inflight=None;attempts=[];max_pending=0

    def work_until(limit):
        nonlocal free,inflight
        while True:
            if inflight is not None:
                job,attempt,finish=inflight
                if finish>limit:return
                applied=flow.apply(job,attempt,finish)
                state.bib_applied(ep['episode_id'],applied,finish)
                attempts.append(exact_attempt(applied.attempt))
                free=finish;inflight=None
            if free>limit:return
            job=scheduler.next(free)
            if job is None:free=limit;return
            attempt,service=extractor.evaluate(job)
            inflight=(job,attempt,free+service)

    for row,tracked in zip(ep['frames'],trace['frames']):
        t=row['media_time'];work_until(t)
        observations=[Observation(timestamp=o['timestamp'],track_id=o['track_id'],cls=o['class'],
            confidence=o['confidence'],bbox=tuple(o['bbox']),frame=o['frame'],state=o['state'],
            frame_context=FrameContext.from_dict(o['frame_context'])) for o in tracked['observations']]
        state.observe(ep['episode_id'],t,observations,t)
        pixels=None
        if extractor.recorded is None:
            pixels=np.asarray(Image.open(inputs_root/row['file']).convert('RGB'))
            if hashlib.sha256(pixels.tobytes()).hexdigest()!=row['pixel_sha256']:raise ValueError('input bank changed')
        flow.capture(t,[(o.track_id,o.bbox,o.frame_context) for o in observations],pixels)
        flow.store.release_older_than(t)
        max_pending=max(max_pending,sum(scheduler.pending().values()))
    work_until(ep['end']+15)
    pending_end=sum(scheduler.pending().values())+int(inflight is not None)
    jobs=[j.to_dict() for j in scheduler.finished]
    return {'episode_id':ep['episode_id'],'stratum':ep['stratum'],'events':events,
        'declarations':[e for e in events if e['type']=='bib_plausible'],
        'attempts':attempts,'jobs':jobs,'pending_after_15s_drain':pending_end,'max_pending':max_pending,
        'tracks':[state.track_detail(t,r) for r,t in state.tracks],
        'scope':'Fixed trace, ideal capture clock; measured OCR service queue. Tail<=15s, no historical context.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',type=Path,required=True)
    parser.add_argument('--tracking',type=Path,required=True)
    parser.add_argument('--variant',required=True)
    parser.add_argument('--runner-weights',type=Path)
    parser.add_argument('--cache',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--recorded-services',type=Path,help='Replay preserved attempts and exact queue service sequence without models/images')
    args=parser.parse_args()
    if args.out.exists():parser.error('output must be new')
    inputs=json.loads(args.inputs.read_text());tracking=json.loads(args.tracking.read_text())
    if tracking['inputs_sha256']!=sha(args.inputs):raise ValueError('tracking belongs to different frame bank')
    traces={r['episode_id']:r for r in tracking['episodes']}
    before_cpu,before_wall=time.process_time(),time.perf_counter()
    if args.recorded_services:
        original=json.loads(args.recorded_services.read_text())
        if original['variant']!=args.variant:raise ValueError('wrong recorded variant')
        cached=CachedExtractor(None,args.cache,args.variant,original['calls'])
    else:
        import torch
        torch.set_num_threads(6)
        if 'softgate' in args.variant:
            from review.linda_combined_softgate import SoftGateExtractor
            extractor=SoftGateExtractor(args.runner_weights)
        else:
            mode='runner_gate_v3' if args.variant=='runner_gate_exact_unique' else args.variant
            extractor=CombinedExtractor(mode,args.runner_weights)
        blank=BibQuery(None,1,(0,0,140,300),(0,0,140,300),np.zeros((300,140,3),np.uint8))
        for _ in range(2):extractor.extract([blank])
        cached=CachedExtractor(extractor,args.cache,args.variant)
    args.out.mkdir(parents=True)
    episodes=[]
    for ep in inputs['episodes']:
        result=simulate(ep,traces[ep['episode_id']],args.inputs.parent,cached,args.variant)
        (args.out/(ep['episode_id']+'.json')).write_text(json.dumps(result,indent=2)+'\n')
        episodes.append({'episode_id':ep['episode_id'],'declarations':len(result['declarations']),
                         'pending_after_15s_drain':result['pending_after_15s_drain']})
        print(args.variant,ep['episode_id'],len(result['declarations']),flush=True)
    if args.recorded_services and len(cached.calls)!=len(original['calls']):
        raise ValueError('not all recorded services were consumed')
    manifest={'variant':args.variant,'inputs_sha256':sha(args.inputs),'tracking_sha256':sha(args.tracking),
        'code_sha256':sha(Path(__file__)),'components_sha256':cached.code_hash,
        'threads':None if args.recorded_services else torch.get_num_threads(),'episodes':episodes,'calls':cached.calls,
        'recorded_service_replay':bool(args.recorded_services),
        'actual_new_model_queries':sum(not r['cache_hit'] for r in cached.calls),
        'cache_hits':sum(r['cache_hit'] for r in cached.calls),
        'measured_worker_cpu_s':time.process_time()-before_cpu,'measured_worker_wall_s':time.perf_counter()-before_wall,
        'sum_required_extractor_cpu_s':sum(r['required_cpu_s'] for r in cached.calls),
        'peak_process_rss_mib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
        'scope':'Quality worker uses shared real tracking trace; no person model loaded here. Whole system RSS/real contention measured separately by paced LiveService test.'}
    (args.out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')


if __name__=='__main__':main()
