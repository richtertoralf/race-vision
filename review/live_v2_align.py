"""Align repeated video content using geometry and image signatures, never OCR numbers."""
import base64
import json
import os
import statistics
from pathlib import Path

import numpy as np

ROOT = Path(os.environ.get('RACE_VISION_DATA', Path.home() / 'race-vision-data')) / 'live-v2'
PERIOD=3890.4


def rows(path):
    with path.open() as handle:
        return [json.loads(line) for line in handle if line.endswith('\n')]


def inputs(name):
    storage=ROOT/name/'storage'
    frames=rows(storage/'analysis_frames.jsonl')
    signatures={r['analysis_index']:r for r in rows(storage/'image_signatures.jsonl')}
    return frames,signatures


def align(reference,current):
    old,old_signatures=inputs(reference)
    new,new_signatures=inputs(current)
    old_anchor=statistics.median(r['wall_time']-r['media_time'] for r in old)
    new_anchor=statistics.median(r['wall_time']-r['media_time'] for r in new)
    predicted=(old_anchor-new_anchor)%PERIOD
    matches=[]
    # Spread image comparisons over time, avoiding empty static backgrounds.
    candidates=[(i,r) for i,r in enumerate(new) if r['observations'] and i in new_signatures]
    candidates=candidates[::max(1,len(candidates)//40)]
    for index,row in candidates:
        expected=(row['media_time']-predicted)%PERIOD
        nearby=[(i,r) for i,r in enumerate(old) if abs(r['media_time']-expected)<6 and i in old_signatures]
        if not nearby:continue
        target=np.frombuffer(base64.b64decode(new_signatures[index]['pixels_b64']),dtype=np.uint8).astype(float)
        errors=[]
        for i,r in nearby:
            pixels=np.frombuffer(base64.b64decode(old_signatures[i]['pixels_b64']),dtype=np.uint8).astype(float)
            errors.append(float(((pixels-target)**2).mean()))
        best=min(range(len(errors)),key=errors.__getitem__)
        i,r=nearby[best]
        if errors[best]>30:continue
        delta=(row['media_time']-r['media_time'])%PERIOD
        delta=predicted+(delta-predicted+PERIOD/2)%PERIOD-PERIOD/2
        matches.append({'reference_time':r['media_time'],'current_time':row['media_time'],
                        'delta_s':delta,'mse':errors[best]})
    if len(matches)<3:raise ValueError(f'insufficient image matches for {reference}: {len(matches)}')
    center=statistics.median(m['delta_s'] for m in matches)
    consistent=[m for m in matches if abs(m['delta_s']-center)<=.6]
    if len(consistent)<3:raise ValueError('image matches disagree on phase')
    spread=max(m['delta_s'] for m in consistent)-min(m['delta_s'] for m in consistent)
    return {'reference':reference,'current':current,'period_assumed_s':PERIOD,
            'delta_s':statistics.median(m['delta_s'] for m in consistent),
            'match_count':len(consistent),'spread_s':spread,'matches':consistent,
            'method':'moving scene image signatures; no BIB or role labels'}


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--current',required=True)
    args=parser.parse_args()
    result={name:align(name,args.current) for name in ('A1_attempt02','A1_attempt03')}
    destination=ROOT/args.current/'reference_alignment.json'
    if destination.exists():raise RuntimeError('alignment snapshot already exists')
    destination.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({name:{k:v for k,v in value.items() if k!='matches'} for name,value in result.items()},indent=2))
