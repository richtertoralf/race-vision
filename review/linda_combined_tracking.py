#!/usr/bin/env python3
"""Run unchanged detection, duplicate suppression and tracking on frozen inputs."""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from PIL import Image
from racevision.context import SourceContext
from racevision.live import default_tracking
from racevision.pipeline import TrackingPipeline
from racevision.video import Frame


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():parser.error('output must be new')
    inputs=json.loads(args.inputs.read_text());detector,factory=default_tracking('cpu',6)
    outputs=[]
    for ep in inputs['episodes']:
        context=SourceContext('linda_combined',ep['episode_id'])
        pipeline=TrackingPipeline(detector,factory(),width=1280,height=720,context=context,retain_history=False)
        def frames():
            last=None
            for row in ep['frames']:
                pixels=np.asarray(Image.open(args.inputs.parent/row['file']).convert('RGB'))
                if hashlib.sha256(pixels.tobytes()).hexdigest()!=row['pixel_sha256']:raise ValueError('input pixels changed')
                t=row['media_time']
                yield Frame(row['frame_index'],t,pixels,row['native_frame_index'],0 if last is None else t-last,context,'source_pts')
                last=t
        records=[]
        iterator=iter(pipeline.run(frames()))
        while True:
            wall,cpu=time.perf_counter(),time.process_time()
            try:frame,obs=next(iterator)
            except StopIteration:break
            records.append({'media_time':frame.timestamp,'frame_index':frame.index,
                'observations':[{**o.to_dict(),'bbox':list(o.bbox),'timestamp':o.timestamp,
                                 'confidence':o.confidence} for o in obs],
                'wall_s_including_png_io':time.perf_counter()-wall,'cpu_s':time.process_time()-cpu})
        outputs.append({'episode_id':ep['episode_id'],'frames':records,'stats':vars(pipeline.stats)})
        print(ep['episode_id'],len(records),flush=True)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps({'inputs_sha256':hashlib.sha256(args.inputs.read_bytes()).hexdigest(),
        'code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'episodes':outputs},indent=2)+'\n')


if __name__=='__main__':main()
