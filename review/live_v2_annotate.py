#!/usr/bin/env python3
"""Prepare a blind annotation batch from a closed stream segment; never invoke OCR."""
import argparse
import hashlib
import json
import os
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PIL import Image
from racevision.live import default_tracking
from racevision.pipeline import TrackingPipeline
from racevision.video import FrameReader, probe_video
from racevision.context import SourceContext


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--video', type=Path, required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if not args.name.replace('_','').isalnum():
        parser.error('invalid set name')
    directory = ROOT / 'review/annotation_sets' / args.name
    if directory.exists():
        parser.error('annotation set already exists; refuse to overwrite')
    args.out.mkdir(parents=True,exist_ok=False)
    info = probe_video(str(args.video))
    detector, factory = default_tracking('cpu',6)
    pipeline = TrackingPipeline(detector, factory(), width=info.width, height=info.height,
                                context=SourceContext('live-v2-reference',args.name),retain_history=False)
    options={}
    with (args.out/'reference_observations.jsonl').open('x',buffering=1) as sink:
        for frame, observations in pipeline.run(FrameReader(info,cadence=5,
                context=SourceContext('live-v2-reference',args.name))):
            for obs in observations:
                sink.write(json.dumps(obs.to_dict())+'\n')
                box=tuple(float(v) for v in obs.bbox)
                h=box[3]-box[1]
                if h<150:continue
                x1=max(0,int(box[0]-.15*(box[2]-box[0])))
                y1=max(0,int(box[1]-.08*h))
                x2=min(info.width,int(box[2]+.15*(box[2]-box[0])))
                y2=min(info.height,int(box[3]+.08*h))
                if x2<=x1 or y2<=y1:continue
                rows=options.setdefault(obs.track_id,[])
                item={'time':frame.timestamp,'height':h,'person_box':box,'crop_box':(x1,y1,x2,y2),
                      'pixels':frame.image[y1:y2,x1:x2].copy()}
                # Keep three large views at least 0.5 s apart; no number or role influences selection.
                nearby=[r for r in rows if abs(r['time']-frame.timestamp)<.5]
                if nearby:
                    if max(r['height'] for r in nearby)>=h:continue
                    rows[:]=[r for r in rows if abs(r['time']-frame.timestamp)>=.5]
                rows.append(item)
                rows.sort(key=lambda r:r['height'],reverse=True)
                del rows[3:]
    items=[(track,row) for track,rows in options.items() for row in rows]
    random.Random(20261004).shuffle(items)
    crops=directory/'crops'/'r';crops.mkdir(parents=True)
    images=[];index=[]
    for i,(track,row) in enumerate(items,1):
        name=f'img_{i:05d}.jpg';p=crops/name
        Image.fromarray(row['pixels']).save(p,quality=95)
        x1,y1,_,_=row['crop_box'];box=row['person_box']
        images.append({'scene':'r','crop':name,'track_id':i,'timestamp':0.0,'frame':None,
                       'height_px':round(row['height'],1),
                       'person_in_crop':[round(box[0]-x1,1),round(box[1]-y1,1),round(box[2]-x1,1),round(box[3]-y1,1)],
                       'crop_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'order':i-1})
        index.append({'key':'r/'+name,'reference_track':track,'source_time':row['time'],
                      'source_box':row['person_box'],'crop_box':row['crop_box']})
    worklist={'version':2,'name':args.name,'description':
        'Blindes Live-v2-Vorlaufmaterial. Jede BIB der Zielperson markieren; Zielperson/andere Person, '
        'lesbar/unlesbar und bei lesbar Nummer. Keine BIB sichtbar: N; unklar: U. '
        'Im Notizfeld stets Rolle A (Athlet/in), K (kein Athlet) oder ? angeben. '
        'Keine OCR-Vorhersagen. Einzelbilder sind keine vollständige Personenbewertung; '
        'dieser Satz ist ein vorläufiger Teil der späteren Referenzpopulation.',
        'schema':{'require_owner':True,'require_readability':True,'require_number':True},
        'image_root':f'review/annotation_sets/{args.name}/crops','images':images,'seed':20261004,
        'created_wall':time.time()}
    (directory/'worklist.json').write_text(json.dumps(worklist,indent=2,ensure_ascii=False)+'\n')
    with args.video.open('rb') as handle:digest=hashlib.file_digest(handle,'sha256').hexdigest()
    (args.out/'annotation_index.json').write_text(json.dumps({'set':args.name,'video':str(args.video),
        'video_sha256':digest,'source_duration_s':info.duration,'annotation_min_height_px':150,
        'reference_hz':5,'images':index},indent=2)+'\n')
    print(json.dumps({'set':args.name,'images':len(images),'reference_tracks':len(options),'sha256':digest}),flush=True)

if __name__=='__main__':main()
