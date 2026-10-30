#!/usr/bin/env python3
"""Prepare a blind geometry-only sample; never read OCR output or human labels."""
import csv
import hashlib
import json
import os
import random
import subprocess
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from live_v2_finish import LINE
from racevision.scene import line_crossing

REPO=Path(__file__).resolve().parent.parent
ROOT = Path(os.environ.get('RACE_VISION_DATA', Path.home() / 'race-vision-data')) / 'live-v2'
NAME='live_v2_shared_60'


def main():
    destination=REPO/'review/annotation_sets'/NAME
    if destination.exists():raise RuntimeError('refuse to overwrite an annotation set')
    private=ROOT/'shared_reference_60';private.mkdir(exist_ok=False)
    capture=datetime.fromisoformat(json.loads((ROOT/'capture.json').read_text())['started_wall']).timestamp()
    segments=[(n,float(a),float(b)) for n,a,b in csv.reader((ROOT/'recordings/segments.csv').open())]
    pool=[]
    for name in ('A1_attempt02','A1_attempt03'):
        storage=ROOT/name/'storage'
        frames=[json.loads(s) for s in (storage/'analysis_frames.jsonl').open()]
        signatures={r['analysis_index']:r['pixels_b64'] for r in
                    (json.loads(s) for s in (storage/'image_signatures.jsonl').open())}
        previous={};crossed={};views={}
        for index,row in enumerate(frames):
            for obs in row['observations']:
                track=obs['track_id'];t=row['media_time'];box=obs['bbox']
                if track in previous:
                    event=line_crossing(LINE,previous[track],(t,box))
                    if event and event['direction']==1:crossed.setdefault(track,event['media_time'])
                previous[track]=(t,box)
                if box[3]-box[1]>=150:
                    views.setdefault(track,[]).append({'time':t,'box':box,'wall':row['wall_time'],
                                                       'signature':signatures.get(index)})
        for track,t in crossed.items():
            available=[v for v in views.get(track,[]) if abs(v['time']-t)<=2]
            if not available:continue
            chosen=[]
            for delta in (-1,0,1):
                view=min(available,key=lambda v:abs(v['time']-t-delta))
                if view not in chosen:chosen.append(view)
            pool.append({'attempt':name,'reference_track':track,'crossing':t,'views':chosen})
    random.Random(20261005).shuffle(pool)
    chosen=pool[:60]
    if len(chosen)!=60:raise RuntimeError('not enough reference tracks')
    (private/'selection_plan.json').write_text(json.dumps({'seed':20261005,'pool_size':len(pool),
         'sample':chosen},indent=2)+'\n')
    cropdir=destination/'crops/r';cropdir.mkdir(parents=True)
    starts={};hashes={};images=[];index=[]
    import base64
    for number,person in enumerate(chosen,1):
        panels=[];mapping=[]
        for view in person['views']:
            expected=view['wall']-capture
            segment=next(row for row in segments if row[1]<=expected<row[2])
            path=ROOT/'recordings'/segment[0]
            if path not in starts:
                info=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
                    '-show_entries','stream=start_time','-of','json',str(path)]))
                starts[path]=float(info['streams'][0]['start_time'])
                with path.open('rb') as handle:hashes[str(path)]=hashlib.file_digest(handle,'sha256').hexdigest()
            begin=max(0,expected-starts[path]-3)
            raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-ss',str(begin),'-i',str(path),
                '-t','6','-vf','fps=10,scale=32:18:flags=bicubic','-pix_fmt','rgb24','-f','rawvideo','-'])
            frames=np.frombuffer(raw,dtype=np.uint8).reshape(-1,18,32,3)
            if not view['signature']:raise RuntimeError('reference frame signature missing')
            signature=np.frombuffer(base64.b64decode(view['signature']),dtype=np.uint8).reshape(18,32,3)
            errors=((frames.astype(float)-signature.astype(float))**2).mean(axis=(1,2,3))
            best=int(errors.argmin());offset=begin+best/10
            pixels=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-ss',str(offset),'-i',str(path),
                '-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-'])
            image=Image.fromarray(np.frombuffer(pixels,dtype=np.uint8).reshape(720,1280,3))
            x1,y1,x2,y2=view['box'];w=x2-x1;h=y2-y1
            crop=(max(0,int(x1-.2*w)),max(0,int(y1-.08*h)),min(1280,int(x2+.2*w)),min(720,int(y2+.08*h)))
            panel=image.crop(crop);panels.append(panel)
            mapping.append({'source':str(path),'source_pts':starts[path]+offset,'source_box':view['box'],
                            'crop_box':crop,'alignment_mse':float(errors[best])})
        sheet=Image.new('RGB',(sum(p.width for p in panels)+8*(len(panels)-1),max(p.height for p in panels)+24),'white')
        draw=ImageDraw.Draw(sheet);left=0
        for i,panel in enumerate(panels,1):
            sheet.paste(panel,(left,24));draw.text((left+4,4),f'Ansicht {i}',fill='black');left+=panel.width+8
        filename=f'person_{number:03d}.jpg';out=cropdir/filename;sheet.save(out,quality=95)
        first=mapping[0];x1,y1,x2,y2=first['source_box'];cx,cy,_,_=first['crop_box']
        images.append({'scene':'r','crop':filename,'track_id':number,'timestamp':0,'frame':None,
            'order':number-1,'height_px':round(y2-y1,1),
            'person_in_crop':[x1-cx,y1-cy+24,x2-cx,y2-cy+24],
            'crop_sha256':hashlib.sha256(out.read_bytes()).hexdigest()})
        index.append({'key':'r/'+filename,'attempt':person['attempt'],'reference_track':person['reference_track'],
                      'reference_crossing':person['crossing'],'views':mapping})
        print(json.dumps({'prepared_person':number,'total':60}),flush=True)
    worklist={'version':2,'name':NAME,'description':
        'Gemeinsame blinde Live-v2-Stichprobe: Jede Bildtafel zeigt dieselbe Zielperson in bis zu drei Ansichten. '
        'BIB in einer gut lesbaren Ansicht markieren; Zielperson und Lesbarkeit wählen, bei lesbar Nummer eingeben. '
        'Rolle A (Athlet/in), K (kein Athlet) oder ? wählen. N nur wenn in keiner Ansicht eine BIB sichtbar ist; '
        'sichtbare unlesbare BIB als Box mit X markieren; bei Zweifel U. Keine Modelllesungen werden angezeigt.',
        'schema':{'require_owner':True,'require_readability':True,'require_number':True},
        'image_root':f'review/annotation_sets/{NAME}/crops','images':images,'seed':20261005,
        'target_size':60,'pool_size':len(pool),'max_per_track':1}
    (destination/'worklist.json').write_text(json.dumps(worklist,indent=2,ensure_ascii=False)+'\n')
    (private/'annotation_index.json').write_text(json.dumps({'set':NAME,'source_sha256':hashes,
        'scope':'random sample of detected geometric crossing tracks in recorded reference intervals',
        'images':index},indent=2)+'\n')
    print(json.dumps({'ready':True,'set':NAME,'persons':60}),flush=True)


if __name__=='__main__':main()
