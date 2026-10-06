"""Verify finished native-rate videos and record their reproducible inputs."""
import hashlib
import json
from pathlib import Path
import subprocess
import time

from live_v2_align import ROOT


def sha256(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle,'sha256').hexdigest()


def main():
    final=ROOT/'final_20261006'
    output=ROOT/'rendered_20261006'
    videos=[]
    for name in ('F_A1','F_B','F_A2'):
        for delay in (0,15,60):
            path=output/f'{name}_delay{delay}.mp4'
            manifest_path=path.with_suffix('.mp4.manifest.json')
            manifest=json.loads(manifest_path.read_text())
            if sha256(path)!=manifest['sha256']:
                raise ValueError(f'video hash mismatch: {path}')
            info=json.loads(subprocess.check_output(['ffprobe','-v','error',
                '-select_streams','v:0','-show_entries',
                'stream=width,height,r_frame_rate,avg_frame_rate,nb_frames,duration',
                '-of','json',str(path)]))['streams'][0]
            if (info['width'],info['height'],info['r_frame_rate'],info['avg_frame_rate'])!=(1280,720,'50/1','50/1'):
                raise ValueError(f'video format changed: {path}')
            packet_text=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
                '-show_entries','packet=pts_time','-of','csv=p=0',str(path)],text=True)
            pts=sorted(float(x) for x in packet_text.splitlines() if x.strip())
            if len(pts)!=manifest['frames'] or int(info['nb_frames'])!=len(pts):
                raise ValueError(f'video frame count mismatch: {path}')
            deviations=[abs(b-a-.02) for a,b in zip(pts,pts[1:])]
            if max(deviations)>1e-5:
                raise ValueError(f'video frame discontinuity: {path}: {max(deviations)}')
            if abs(float(info['duration'])-len(pts)/50)>1e-5:
                raise ValueError(f'video duration mismatch: {path}')
            inputs=[output/f'{name}_delay{delay}.ass',
                ROOT/name/'storage/analysis_frames.jsonl',
                ROOT/name/f"storage/runs/{manifest['run_id']}/events.jsonl",
                final/f'{name}_source_alignment.json',
                final/'external_sources.manifest.json',
                Path(__file__).with_name('live_v2_render_recording.py')]
            videos.append({'video':str(path),'manifest':str(manifest_path),
                'sha256':manifest['sha256'],'manifest_sha256':sha256(manifest_path),
                'run':name,'delay_s':delay,'frames':len(pts),'duration_s':float(info['duration']),
                'fps':50,'width':1280,'height':720,'first_pts':pts[0],'last_pts':pts[-1],
                'max_frame_spacing_deviation_s':max(deviations),
                'inputs_sha256':{str(p):sha256(p) for p in inputs}})
            print(json.dumps({'verified':str(path),'frames':len(pts)}),flush=True)
    index={'verified_wall':time.time(),'scope':'all nine complete-cycle native-rate videos; no model rerun',
        'videos':videos}
    (output/'video_index.manifest.json').write_text(json.dumps(index,indent=2)+'\n')
    (final/'video_verification.json').write_text(json.dumps(index,indent=2)+'\n')


if __name__=='__main__':
    main()
