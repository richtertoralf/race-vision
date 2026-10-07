"""Reuse existing live runner/API/storage with test-only camera-cut isolation."""
import argparse,json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from PIL import Image
import racevision.live as live_module
import racevision.pipeline as pipeline_module
from racevision.live_config import load
from biathlon_live import BiathlonFlow,BiathlonReader,CutWatch,Exact3,layout,record,active_masks
import live_v2_run


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',required=True);p.add_argument('--layout',required=True);p.add_argument('--label',default='P1');args=p.parse_args()
    config=load(args.config);output=Path(config.storage.dir);output.mkdir(parents=True,exist_ok=True);bound={}
    class Flow(BiathlonFlow):
        def __init__(self,*a,**kw):super().__init__(*a,output=output,layout_path=args.layout,**kw)
    live_module.BibFlow=Flow
    original_pipeline=pipeline_module.TrackingPipeline
    class CutPipeline(original_pipeline):
        def run(self,frames,batch_size=1):
            def prepared():
                for frame in frames:
                    bound['service'].before_frame(frame)
                    yield frame
            yield from super().run(prepared(),batch_size=1)
    pipeline_module.TrackingPipeline=CutPipeline
    original_service=live_v2_run.LiveService
    class Service(original_service):
        def __init__(self,*a,**kw):
            super().__init__(*a,**kw);bound['service']=self;self.cut_watch=CutWatch();self.segment_by_track={};self.last_scene_snapshot=-1e9
            original_detail=self.state.track_detail
            def detail(track_id,run_id=None):
                row=original_detail(track_id,run_id)
                if row is not None:row['camera_segment']=self.segment_by_track.get((row['run_id'],track_id))
                return row
            self.state.track_detail=detail
        def before_frame(self,frame):
            cfg=layout(args.layout);cut,scores=self.cut_watch.update(frame.image,frame.timestamp,active_masks(frame.image,cfg))
            if cut:
                with self.state.lock:
                    for track in self.pipeline.tracker.close():self.pipeline.finalize(track.track_id)
                    for track in list(self.pipeline.records):self.pipeline.finalize(track)
                    self._flush_summaries(self.slot.edge)
                    if self.flow is not None:self.flow.cut(frame.timestamp)
                    self._drain_jobs()
                record(output/'camera_cuts.jsonl',{'run_id':self.run_id,'media_time':frame.timestamp,'known_at':self.slot.edge,'camera_segment':self.flow.segment,'scores':scores,'layout_version':cfg['version']})
                self.last_scene_snapshot=-1e9
            if frame.timestamp-self.last_scene_snapshot>=60:
                directory=output/'scene_views';directory.mkdir(exist_ok=True)
                filename=f'{self.run_id}_{frame.timestamp:.3f}.jpg';Image.fromarray(frame.image).resize((960,540)).save(directory/filename,quality=90)
                record(output/'scene_index.jsonl',{'run_id':self.run_id,'media_time':frame.timestamp,'camera_segment':self.flow.segment if self.flow else None,'file':filename,'layout_version':cfg['version']});self.last_scene_snapshot=frame.timestamp
        def _labels(self,observations,t):
            result=super()._labels(observations,t)
            for label in result:label.details.insert(0,f'Kameraabschnitt {self.flow.segment}')
            for obs in observations:self.segment_by_track[self.run_id,obs.track_id]=self.flow.segment
            return result
        def _header(self):
            return super()._header()+f'\nBiathlon {args.label} | Kameraabschnitt {self.flow.segment if self.flow else 0} | Maske v{layout(args.layout)["version"]} | kein Kamera-ReID'
        def status(self):
            status=super().status();status['experiment']={'name':'biathlon-live-v1','variant':args.label,'camera_segment':self.flow.segment if self.flow else 0,'overlay_layout_version':layout(args.layout)['version'],'camera_reidentification':False};return status
        def run_once(self,info):
            self.cut_watch=CutWatch();self.last_scene_snapshot=-1e9
            return super().run_once(info)
    live_v2_run.LiveService=Service
    live_v2_run.V7=lambda:BiathlonReader(output,args.layout,args.label)
    live_v2_run.Aggregation=lambda:Exact3(min_frames=3,min_separation=.75)
    sys.argv=['live_v2_run','--config',args.config,'--variant','v7-v3','--allow-configured-threads']
    return live_v2_run.main()


if __name__=='__main__':raise SystemExit(main())
