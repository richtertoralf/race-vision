#!/usr/bin/env python3
"""Freeze source-PTS video inputs and model-blind contact sheets for joint tests."""

import argparse
import bisect
import hashlib
import json
import sys
from datetime import datetime,timezone
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image,ImageDraw
from racevision.video import FrameReader,VideoInfo


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,required=True)
    parser.add_argument('--video-index',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():parser.error('output must be new')
    plan=json.loads(args.plan.read_text());index=json.loads(args.video_index.read_text())
    bases=[datetime.strptime(r['name'][:-4],'%Y-%m-%d_%H-%M-%S-%f').replace(tzinfo=timezone.utc).timestamp() for r in index]
    origin=bases[0]+index[0]['pts'][479]
    args.out.mkdir(parents=True)
    outputs=[]
    for episode in plan['episodes']:
        absolute=origin+episode['start'];part=max(0,bisect.bisect_right(bases,absolute)-1)
        item=index[part];start=absolute-bases[part]
        if origin+episode['end']>bases[part]+item['last_pts']:raise ValueError('episode crosses source segment')
        info=VideoInfo(item['path'],1280,720,29.42,item['last_pts'])
        folder=args.out/episode['episode_id'];folder.mkdir()
        frames=[]
        for frame in FrameReader(info,start=start,duration=episode['end']-episode['start'],cadence=plan['cadence_hz']):
            image=Image.fromarray(frame.image);filename=f'{frame.index:04}.png'
            image.save(folder/filename,compress_level=1)
            native=bisect.bisect_left(item['pts'],frame.timestamp)
            native=min(range(max(0,native-1),min(len(item['pts']),native+2)),key=lambda i:abs(item['pts'][i]-frame.timestamp))
            frames.append({'file':str((folder/filename).relative_to(args.out)),
                'png_sha256':hashlib.sha256((folder/filename).read_bytes()).hexdigest(),
                'pixel_sha256':hashlib.sha256(frame.image.tobytes()).hexdigest(),
                'media_time':bases[part]+frame.timestamp-origin,'native_pts_s':item['pts'][native],
                'native_frame_index':native,'frame_index':frame.index})
        sheet=Image.new('RGB',(1280,780),'#222');draw=ImageDraw.Draw(sheet)
        selected=[]
        for n in range(8):
            row=frames[round(n*(len(frames)-1)/7)];selected.append(row['file'])
            im=Image.open(args.out/row['file']);im.thumbnail((320,180));x,y=n%4*320,n//4*390
            sheet.paste(im,(x,y+35));draw.text((x+3,y+5),f'{episode["episode_id"]} {row["media_time"]:.3f}',fill='white')
        sheet.save(folder/'blind-sheet.jpg',quality=95)
        outputs.append({**episode,'source_video':item['name'],'source_path':item['path'],
                        'frames':frames,'contact_frames':selected})
        print(episode['episode_id'],len(frames),flush=True)
    (args.out/'inputs.json').write_text(json.dumps({'plan_sha256':hashlib.sha256(args.plan.read_bytes()).hexdigest(),
        'video_index_sha256':hashlib.sha256(args.video_index.read_bytes()).hexdigest(),
        'code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'episodes':outputs},indent=2)+'\n')


if __name__=='__main__':main()
