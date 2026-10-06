"""Render captured stream segments at native frame rate with causal ASS overlays.

No models run. Source packet times are checked before encoding; each output
frame uses only geometry/knowledge acquired by its own run time plus delay.
"""
import argparse
import base64
from bisect import bisect_left,bisect_right
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import subprocess
import time
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))

import numpy as np
from live_v2_align import ROOT,inputs
from live_v2_finalize import ATTEMPTS,rows
from racevision.monitor import STATUS_COLORS,TrackLabel,label_layout
from PIL import Image,ImageDraw


def probe(path):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
        '-show_entries','stream=width,height,r_frame_rate,avg_frame_rate:format=start_time',
        '-of','json',str(path)]))


def source_metadata(destination):
    if destination.exists():return json.loads(destination.read_text())
    segments=[]
    capture=ROOT/'comparison_recordings'
    for name,start,end in csv.reader((capture/'segments.csv').read_text().splitlines()):
        path=capture/name;info=probe(path)
        packet_text=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
            '-show_entries','packet=pts_time','-of','csv=p=0',str(path)],text=True)
        times=sorted(float(x) for x in packet_text.splitlines() if x.strip())
        stream=info['streams'][0]
        if (stream['width'],stream['height'],stream['r_frame_rate'])!=(1280,720,'50/1'):
            raise ValueError('source resolution/frame rate changed')
        segments.append({'path':str(path),'format_start':float(info['format']['start_time']),
          'first_pts':times[0],'last_pts':times[-1],'frames':len(times),'packet_pts':times})
    previous=None;bad=[]
    for s in segments:
        for pts in s['packet_pts']:
            if previous is not None and abs(pts-previous-.02)>.002:bad.append([previous,pts])
            previous=pts
    result={'width':1280,'height':720,'fps':50,'packet_gaps_or_duplicates':bad,'segments':segments}
    destination.write_text(json.dumps(result)+'\n')
    if bad:raise ValueError(f'source packet discontinuities: {bad[:5]}')
    return result


def align_source(name,segments):
    frames,sigs=inputs(name)
    capture=json.loads((ROOT/'capture_comparison_20261005.json').read_text())
    anchor=statistics.median(f['wall_time']-f['media_time'] for f in frames)
    prediction=anchor-capture['started_wall']
    targets=[(i,f) for i,f in enumerate(frames) if 100<f['media_time']<7600 and i in sigs
       and any(o['bbox'][3]-o['bbox'][1]>180 for o in f['observations'])]
    selected=targets[::max(1,len(targets)//12)][:12]
    matches=[]
    for index,f in selected:
        expected=f['media_time']+prediction
        segment=next((s for s in segments if s['first_pts']+4<expected<s['last_pts']-4),None)
        if segment is None:continue
        seek=expected-3-segment['format_start']
        cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','info','-threads','2','-copyts',
          '-ss',str(seek),'-i',segment['path'],'-an','-frames:v','300',
          '-vf','scale=32:18:flags=bicubic,showinfo','-fps_mode','passthrough',
          '-pix_fmt','rgb24','-f','rawvideo','-']
        proc=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
        pixels=np.frombuffer(proc.stdout,dtype=np.uint8).reshape(-1,1728).astype(np.float32)
        pts=[float(v) for v in re.findall(r' n:\s*\d+ pts:\s*-?\d+ pts_time:([\d.e+-]+)',proc.stderr.decode())][:len(pixels)]
        if len(pts)!=len(pixels):raise ValueError('source timestamp/frame mismatch')
        target=np.frombuffer(base64.b64decode(sigs[index]['pixels_b64']),dtype=np.uint8).astype(np.float32)
        errors=((pixels-target)**2).mean(axis=1);best=int(errors.argmin())
        if errors[best]>40:continue
        matches.append({'run_media_time':f['media_time'],'source_pts':pts[best],
                        'offset_s':pts[best]-f['media_time'],'mse':float(errors[best])})
    if len(matches)<4:raise ValueError(f'{name}: insufficient recording alignment matches')
    center=statistics.median(m['offset_s'] for m in matches)
    consistent=[m for m in matches if abs(m['offset_s']-center)<.35]
    if len(consistent)<4:raise ValueError('recording alignment mismatch')
    return {'run':name,'source_minus_run_s':statistics.median(m['offset_s'] for m in consistent),
            'max_residual_s':max(abs(m['offset_s']-center) for m in consistent),
            'method':'decoded moving scene signatures with actual source PTS; no BIB labels',
            'matches':consistent}


def ass_time(seconds):
    # ASS centiseconds are rounded upwards: never disclose future knowledge early.
    ticks=max(0,math.ceil(seconds*100-1e-7))
    return f'{ticks//360000}:{ticks//6000%60:02d}:{ticks//100%60:02d}.{ticks%100:02d}'


def color(rgb):
    return f'&H{rgb[2]:02X}{rgb[1]:02X}{rgb[0]:02X}&'


def escape(text):
    return str(text).replace('\\','/').replace('{','(').replace('}',')').replace('\n','\\N')


def state_intervals(frames,events,start,end,delay):
    """Only last geometry already acquired at known_at<=picture+delay is visible."""
    marks={start,end}
    for f in frames:
        visible=max(f['media_time'],f['known_at']-delay)
        expiry=f['media_time']+1.5
        if start<visible<end:marks.add(visible)
        if start<expiry<end:marks.add(expiry)
    for e in events:
        if e.get('known_at') is not None and start<e['known_at']-delay<end:
            marks.add(e['known_at']-delay)
    times=[f['media_time'] for f in frames]
    states={};cross={};j=0
    ordered=sorted((e for e in events if e.get('known_at') is not None),key=lambda e:(e['known_at'],e['sequence']))
    marks=sorted(marks)
    for a,b in zip(marks,marks[1:]):
        known=a+delay
        while j<len(ordered) and ordered[j]['known_at']<=known+1e-8:
            e=ordered[j]
            if e['type']=='bib_candidates_changed':states[e['track_id']]=e
            if e['type']=='line_crossed':cross[e['track_id']]=e
            j+=1
        i=bisect_right(times,a+1e-8)-1
        geometry=[]
        if i>=0 and a-times[i]<1.5 and frames[i]['known_at']<=known+1e-8:
            geometry=frames[i]['observations']
        # If newest geometry is not acquired yet, retain the latest eligible frame.
        elif i>=0 and a-times[i]<1.5:
            while i>=0 and frames[i]['known_at']>known+1e-8:i-=1
            if i>=0 and a-times[i]<1.5:geometry=frames[i]['observations']
        yield a,b,geometry,states,cross


def write_ass(path,frames,events,start,end,delay):
    head='''[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Text,DejaVu Sans,16,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,3,2,0,7,0,0,0,1
Style: Shape,DejaVu Sans,16,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
'''
    entries=0
    layout_draw=ImageDraw.Draw(Image.new('RGB',(1,1)))
    with path.open('w') as handle:
        handle.write(head)
        def dialogue(a,b,style,text,layer=0):
            nonlocal entries
            begin,finish=ass_time(a-start),ass_time(b-start)
            if begin==finish:return
            handle.write(f'Dialogue: {layer},{begin},{finish},{style},,0,0,0,,{text}\n');entries+=1
        # Draw actual fixed scene and test-only capture corridor; all outputs identical.
        dialogue(start,end,'Shape',r'{\an7\pos(0,0)\1c&H1EB4FF&\p1}m 455 425 l 968 455 l 968 458 l 455 428')
        for a,b in [((800,200),(1110,200)),((1110,200),(900,600)),((900,600),(80,600)),((80,600),(800,200))]:
            dialogue(start,end,'Shape',f'{{\\an7\\pos(0,0)\\1c&HFFB446&\\bord1\\3c&HFFB446&\\p1}}m {a[0]} {a[1]} l {b[0]} {b[1]}')
        dialogue(start,end,'Text',f'{{\\pos(8,8)}}{escape(name_from_path(path))} / LIVE-WISSEN +{delay}s\\N'
                 'Grau: keine Lesung | Rot: Kandidat ? | Gruen: plausibel (keine Wahrheitsbestaetigung)')
        for a,b,geometry,states,cross in state_intervals(frames,events,start,end,delay):
            for o in geometry:
                x1,y1,x2,y2=o['bbox'];x1=max(0,min(1278,x1));y1=max(0,min(718,y1));x2=max(x1+1,min(1279,x2));y2=max(y1+1,min(719,y2))
                tid=o['track_id'];state=states.get(tid,{})
                rgb=STATUS_COLORS.get(state.get('status','no_attempt'),(150,150,150));c=color(rgb)
                # A filled ring gives a predictable two-pixel border without filling the athlete.
                shape=f'm {x1:.1f} {y1:.1f} l {x2:.1f} {y1:.1f} l {x2:.1f} {y2:.1f} l {x1:.1f} {y2:.1f} l {x1:.1f} {y1:.1f} '
                inner=f'm {x1+2:.1f} {y1+2:.1f} l {x1+2:.1f} {y2-2:.1f} l {x2-2:.1f} {y2-2:.1f} l {x2-2:.1f} {y1+2:.1f} l {x1+2:.1f} {y1+2:.1f}'
                dialogue(a,b,'Shape',f'{{\\pos(0,0)\\1c{c}\\p1}}{shape}{inner}',1)
                event=cross.get(tid)
                details=[f"CROSS: ✓ {event['media_time']:.2f}s"] if event else ['CROSS: —']
                label=TrackLabel(tid,(x1,y1,x2,y2),o['state'],state.get('leader'),
                                 state.get('status','no_attempt'),details=details)
                panel,lines,font=label_layout(layout_draw,label,(x1,y1,x2,y2),(1280,720),16)
                text='\\N'.join(escape(line) for line in lines)
                dialogue(a,b,'Text',f'{{\\pos({panel[0]+3:.1f},{panel[1]+3:.1f})\\fs{font.size}\\3c&H101010&}}{text}',2)
                fx=(x1+x2)/2;fy=y2
                dialogue(a,b,'Shape',f'{{\\pos(0,0)\\1c&H1EB4FF&\\p1}}m {fx-3:.1f} {fy-3:.1f} l {fx+3:.1f} {fy-3:.1f} l {fx+3:.1f} {fy+3:.1f} l {fx-3:.1f} {fy+3:.1f}',1)
        # Media and knowledge time every second; never replace status with final result.
        for s in range(math.ceil(end-start)):
            dialogue(start+s,min(end,start+s+1),'Text',f'{{\\pos(8,680)}}Bildzeit {start+s:.2f}s | Wissensgrenze {start+s+delay:.2f}s | Verzögerung {delay}s')
    return entries


def name_from_path(path):return path.name.split('_delay')[0]


def parse_ass_time(value):
    hour,minute,seconds=value.split(':')
    return int(hour)*3600+int(minute)*60+float(seconds)


def optimized_shapes(line):
    """Keep geometry identical but avoid large mostly transparent ASS bitmaps."""
    if '\\p1}' not in line:return [line]
    prefix,shape=line.split('\\p1}',1)
    points=[(float(x),float(y)) for x,y in re.findall(r'[ml] ([\d.-]+) ([\d.-]+)',shape)]
    if len(points)>=10:
        x1,y1=points[0];x2,y2=points[2]
        if x2-x1>4 and y2-y1>4:
            rectangles=[(x1,y1,x2,y1+2),(x1,y2-2,x2,y2),(x1,y1+2,x1+2,y2-2),(x2-2,y1+2,x2,y2-2)]
            return [prefix+f'\\p1}}m {a:.1f} {b:.1f} l {c:.1f} {b:.1f} l {c:.1f} {d:.1f} l {a:.1f} {d:.1f}\n'
                    for a,b,c,d in rectangles]
    if len(points)==2 and '\\bord1' in prefix:
        (x1,y1),(x2,y2)=points
        count=max(1,math.ceil(max(abs(x2-x1),abs(y2-y1))/20))
        return [prefix+f'\\p1}}m {x1+(x2-x1)*i/count:.3f} {y1+(y2-y1)*i/count:.3f} '
                +f'l {x1+(x2-x1)*(i+1)/count:.3f} {y1+(y2-y1)*(i+1)/count:.3f}\n'
                for i in range(count)]
    return [line]


def chunk_ass(source,out,chunk_s=30):
    """Reduce libass's active-event search while preserving absolute cycle times."""
    folder=out/source.stem
    marker=folder/'complete.json'
    if marker.exists():return folder
    folder.mkdir(exist_ok=True)
    header=[];buckets={}
    with source.open() as handle:
        for line in handle:
            if not line.startswith('Dialogue:'):
                header.append(line);continue
            fields=line.split(',',9)
            start,end=parse_ass_time(fields[1]),parse_ass_time(fields[2])
            for index in range(int(start//chunk_s),math.ceil(end/chunk_s)):
                if index not in buckets:
                    buckets[index]=(folder/f'chunk{index:03d}.ass').open('w')
                    buckets[index].writelines(header)
                buckets[index].writelines(optimized_shapes(line))
    for handle in buckets.values():handle.close()
    marker.write_text(json.dumps({'chunks':len(buckets),'source':str(source),'chunk_s':chunk_s})+'\n')
    return folder


def render_attempt(name,metadata,alignment,final,out):
    result=json.loads((final/f'{name}.json').read_text())
    start,end=result['cycle']['start_s'],result['cycle']['end_s']
    offset=alignment['source_minus_run_s']
    first_source=start+offset;end_source=end+offset
    frames=rows(ROOT/name/'storage/analysis_frames.jsonl')
    events=rows(ROOT/name/f"storage/runs/{result['run_id']}/events.jsonl")
    ass={}
    for delay in (0,15,60):
        path=out/f'{name}_delay{delay}.ass'
        if not path.exists():write_ass(path,frames,events,start,end,delay)
        ass[delay]=path
    chunks={d:chunk_ass(path,out) for d,path in ass.items()}
    pieces=[]
    for segment in metadata['segments']:
        pts=segment['packet_pts'];left=bisect_left(pts,first_source);right=bisect_left(pts,end_source)
        while left<right:
            bucket=int((pts[left]-first_source)//30)
            stop=min(right,bisect_left(pts,first_source+(bucket+1)*30))
            if stop<=left:raise ValueError('empty source chunk')
            pieces.append((segment,left,stop,bucket));left=stop
    parts=[];total=0
    for si,(segment,left,right,bucket) in enumerate(pieces):
        pts=segment['packet_pts']
        begin=pts[left];finish=pts[right-1]+.02;expected=right-left;total+=expected
        part_paths={delay:out/f'{name}_part{si:03d}_delay{delay}.mp4' for delay in ass}
        if not all(p.exists() for p in part_paths.values()):
            cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','warning','-threads','2','-copyts',
                '-ss',str(max(0,begin-segment['format_start'])),'-i',segment['path']]
            split='[0:v]trim=start='+str(begin)+':end='+str(finish)+',setpts=(PTS*TB-'+str(first_source)+')/TB,split=3'+''.join(f'[v{d}]' for d in ass)+';'
            chains=[]
            for delay,path in ass.items():
                clipped=chunks[delay]/f'chunk{bucket:03d}.ass'
                chains.append(f'[v{delay}]ass=filename={clipped},setpts=PTS-STARTPTS[o{delay}]')
            cmd+=['-filter_complex_threads','1','-filter_complex',split+';'.join(chains)]
            for delay,path in part_paths.items():
                cmd+=['-map',f'[o{delay}]','-an','-c:v','libx264','-threads','2','-preset','veryfast',
                      '-crf','23','-pix_fmt','yuv420p','-fps_mode','passthrough',
                      '-progress',str(out/f'{name}_part{si:03d}_delay{delay}.progress'),'-y',str(path.with_suffix('.partial.mp4'))]
            with (out/f'{name}_part{si:03d}.log').open('w') as log:
                subprocess.run(cmd,stdout=log,stderr=log,check=True)
            for delay,path in part_paths.items():path.with_suffix('.partial.mp4').replace(path)
        for delay,path in part_paths.items():
            count=int(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-count_packets','-show_entries','stream=nb_read_packets','-of','csv=p=0',str(path)],text=True))
            if count!=expected:raise ValueError(f'{path}: frame count {count} != {expected}')
        parts.append({'segment':segment['path'],'first_pts':begin,'end_pts':finish,'frames':expected,
                      'parts':{str(d):str(p) for d,p in part_paths.items()}})
        (out/f'{name}_render_status.json').write_text(json.dumps({'attempt':name,'completed_segment':si,'frames_completed':total,'updated_wall':time.time()},indent=2)+'\n')
        print(json.dumps({'attempt':name,'segment':si,'frames':expected}),flush=True)
    for delay in ass:
        dest=out/f'{name}_delay{delay}.mp4'
        if dest.exists():continue
        concat=out/f'{name}_delay{delay}.concat'
        concat.write_text(''.join("file '"+p['parts'][str(delay)]+"'\n" for p in parts))
        subprocess.run(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-f','concat','-safe','0','-i',str(concat),
            '-map','0:v','-c','copy','-movflags','+faststart',str(dest.with_suffix('.partial.mp4'))],check=True)
        dest.with_suffix('.partial.mp4').replace(dest)
        count=int(subprocess.check_output(['ffprobe','-v','error','-count_packets','-select_streams','v:0','-show_entries','stream=nb_read_packets','-of','csv=p=0',str(dest)],text=True))
        if count!=total:raise ValueError('assembled frame count differs')
        with dest.open('rb') as handle:digest=hashlib.file_digest(handle,'sha256').hexdigest()
        manifest={'video':str(dest),'sha256':digest,'frames':total,'fps':50,'width':1280,'height':720,
            'run_id':result['run_id'],'delay_s':delay,'cycle':result['cycle'],'source_alignment':alignment,
            'first_source_pts':parts[0]['first_pts'],'last_source_end_pts':parts[-1]['end_pts'],
            'knowledge_rule':'known_at <= run media time of source frame + delay; no final-state projection',
            'geometry_rule':'last acquired analysed frame, up to 1.5s; no interpolation/inference',
            'overlay_time_quantization_s':.01,'audio':'omitted','parts':parts}
        dest.with_suffix('.mp4.manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        print(json.dumps({'completed_video':str(dest),'frames':count,'sha256':digest}),flush=True)
    # Final videos and source stream are retained; verified intermediate encodes are disposable.
    for part in parts:
        for path in part['parts'].values():Path(path).unlink()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--final',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--align-only',action='store_true')
    parser.add_argument('--attempt',choices=ATTEMPTS)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    metadata=source_metadata(args.final/'source_packets.json')
    if metadata['packet_gaps_or_duplicates']:raise ValueError('source has frame gaps')
    for name in ([args.attempt] if args.attempt else ATTEMPTS):
        path=args.final/f'{name}_source_alignment.json'
        if path.exists():alignment=json.loads(path.read_text())
        else:
            alignment=align_source(name,metadata['segments']);path.write_text(json.dumps(alignment,indent=2)+'\n')
        print(json.dumps({'source_alignment':name,'offset':alignment['source_minus_run_s'],'residual':alignment['max_residual_s']}),flush=True)
        if not args.align_only:render_attempt(name,metadata,alignment,args.final,args.out)
    if not args.align_only:(args.out/f'{args.attempt or 'all'}_render_status.json').write_text(json.dumps({'state':'completed','updated_wall':time.time()},indent=2)+'\n')


if __name__=='__main__':main()
