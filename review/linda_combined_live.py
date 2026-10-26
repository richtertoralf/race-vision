#!/usr/bin/env python3
"""Paced local native video through unchanged LiveService, with review-only components."""

import argparse
from dataclasses import replace
import hashlib
import json
import resource
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from racevision.context import SourceContext
from racevision.live_config import LiveConfig,SourceConfig,AnalysisConfig,ApiConfig,StorageConfig
from racevision.stream import LatestFrame
from racevision.video import FrameReader,VideoInfo
from review.linda_combined_components import CombinedExtractor,aggregation_and_owner


class PacedSource:
    def __init__(self,episode):self.episode=episode

    def start(self,info):
        ep=self.episode;context=SourceContext('course01','offline-'+ep['episode_id']);slot=LatestFrame()
        offset=ep['frames'][0]['media_time']-ep['frames'][0]['native_pts_s']
        start=ep['start']-offset
        def pump():
            try:
                wall_start=time.monotonic();first=None
                for frame in FrameReader(info,start=start,duration=ep['end']-ep['start'],context=context):
                    if first is None:first=frame.timestamp;wall_start=time.monotonic()
                    due=wall_start+frame.timestamp-first
                    delay=due-time.monotonic()
                    if delay>0:time.sleep(delay)
                    if slot.closed:break
                    slot.put(replace(frame,timestamp=frame.timestamp+offset),time.time())
                slot.close('end of offline clip')
            except Exception as exc:slot.close('offline source error: '+type(exc).__name__)
        thread=threading.Thread(target=pump,daemon=True);thread.start()
        return context,slot,thread


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',type=Path,required=True)
    parser.add_argument('--variant',required=True)
    parser.add_argument('--runner-weights',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():parser.error('output must be new')
    args.out.mkdir(parents=True)
    import torch,psutil
    torch.set_num_threads(6)
    import racevision.live as live
    detector,factory=live.default_tracking('cpu',6)
    if 'softgate' in args.variant:
        from review.linda_combined_softgate import SoftGateExtractor
        extractor=SoftGateExtractor(args.runner_weights)
    else:
        mode='runner_gate_v3' if args.variant=='runner_gate_exact_unique' else args.variant
        extractor=CombinedExtractor(mode,args.runner_weights)
    selected=[r for r in json.loads(args.inputs.read_text())['episodes'] if r['episode_id'] in ('D02','D05','D08')]
    results=[];observations=[];timings=[];memory=[];sampling_stop=threading.Event()
    def sample():
        process=psutil.Process()
        while not sampling_stop.wait(.2):
            children=process.children(recursive=True)
            child_rss=0
            for c in children:
                try:child_rss+=c.memory_info().rss
                except psutil.NoSuchProcess:pass
            memory.append({'rss_mib':process.memory_info().rss/1024**2,'children_rss_mib':child_rss/1024**2})
    thread=threading.Thread(target=sample,daemon=True);thread.start()
    cpu,wall=time.process_time(),time.perf_counter();child_before=resource.getrusage(resource.RUSAGE_CHILDREN)
    real_bib_flow=live.BibFlow
    for ep in selected:
        aggregation,owner=aggregation_and_owner(args.variant)
        class ReviewFlow(real_bib_flow):
            def __init__(self,*a,**kw):kw['attributor']=owner;super().__init__(*a,**kw)
        live.BibFlow=ReviewFlow
        config=LiveConfig(SourceConfig('course01','offline://'+ep['episode_id']),
            analysis=AnalysisConfig(threads=0,max_rate_hz=10),api=ApiConfig(enabled=False),
            storage=StorageConfig(str(args.out/ep['episode_id'])))
        service=live.LiveService(config,detector,factory,extractor,PacedSource(ep))
        service.aggregation=service.state.aggregation=aggregation
        original_observe=service.state.observe
        def observe(run_id,t,rows,edge):
            original_observe(run_id,t,rows,edge)
            observations.append({'episode_id':ep['episode_id'],'media_time':t,'known_at':edge,
                'observations':[{**o.to_dict(),'bbox':list(o.bbox)} for o in rows]})
        service.state.observe=observe
        ticker=threading.Thread(target=service._ticker,daemon=True);ticker.start()
        info=VideoInfo(ep['source_path'],1280,720,29.42,0)
        reason=service.run_once(info);service.stop.set();ticker.join(timeout=3)
        slot=service.slot
        results.append({'episode_id':ep['episode_id'],'reason':reason,'received':slot.received,
            'replaced':slot.replaced,'rate_skipped':slot.rate_skipped,'analysed':service.analysed_frames,
            'source_fps_nominal':29.42,'analysis_cap':10,'run_id':service.run_id})
        print(args.variant,ep['episode_id'],service.analysed_frames,reason,flush=True)
    live.BibFlow=real_bib_flow
    sampling_stop.set();thread.join(timeout=2)
    child_after=resource.getrusage(resource.RUSAGE_CHILDREN)
    (args.out/'analysis-observations.json').write_text(json.dumps(observations,indent=2)+'\n')
    manifest={'variant':args.variant,'code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'inputs_sha256':hashlib.sha256(args.inputs.read_bytes()).hexdigest(),'results':results,
        'wall_s':time.perf_counter()-wall,'process_cpu_s':time.process_time()-cpu,
        'child_cpu_s':child_after.ru_utime+child_after.ru_stime-child_before.ru_utime-child_before.ru_stime,
        'peak_process_rss_mib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
        'sampled_max_process_plus_children_rss_mib':max((r['rss_mib']+r['children_rss_mib'] for r in memory),default=0),
        'scope':'Actual native-paced local stream through unchanged LiveService latest-frame/main/worker paths. No API/monitor. Threads6 effective; no real RTSP/network. Finite clips reset tracks and end pending work. EOF live-edge can freeze during final inflight result; terminal latency is not an infinite-stream guarantee.'}
    (args.out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    (args.out/'memory-samples.json').write_text(json.dumps(memory,indent=2)+'\n')


if __name__=='__main__':main()
