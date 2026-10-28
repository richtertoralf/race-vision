"""Read-only ffprobe inventory; optional hashes, no copying or transcoding."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('output',type=Path,help='New output directory; existing results are never overwritten')
    parser.add_argument('--sha256',action='store_true')
    args=parser.parse_args()
    root=args.root.resolve(strict=True)
    args.output.mkdir(parents=True,exist_ok=False)
    def inspect(path):
        before=path.stat()
        command=['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)]
        run=subprocess.run(command,capture_output=True,text=True,timeout=60)
        row={'path':str(path),'bytes':before.st_size,'mtime_ns':before.st_mtime_ns,
             'command':command,'returncode':run.returncode,'stderr':run.stderr,'probe':json.loads(run.stdout or '{}')}
        if args.sha256:
            with path.open('rb') as stream:row['sha256']=hashlib.file_digest(stream,'sha256').hexdigest()
        after=path.stat();row['stat_unchanged']=(before.st_size,before.st_mtime_ns)==(after.st_size,after.st_mtime_ns)
        return row
    with ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(inspect,sorted(root.rglob('*.mp4'))))
    (args.output/'inventory.json').write_text(json.dumps({'created_at':datetime.now(timezone.utc).isoformat(),'root':str(root),'files':rows},indent=2))
    summaries=[]
    for row in rows:
        streams=row['probe'].get('streams',[]);videos=[s for s in streams if s.get('codec_type')=='video'];audio=[s for s in streams if s.get('codec_type')=='audio']
        summaries.append({'group':Path(row['path']).parent.name,'filename':Path(row['path']).name,'bytes':row['bytes'],
            'duration':row['probe'].get('format',{}).get('duration'),
            'video':'; '.join(f"{s.get('codec_name')} {s.get('width')}x{s.get('height')} avg_fps={s.get('avg_frame_rate')}" for s in videos),
            'audio':'; '.join(f"{s.get('codec_name')} {s.get('channels')}ch" for s in audio),
            'probe_returncode':row['returncode'],'sha256':row.get('sha256','not computed')})
    with (args.output/'inventory.csv').open('w') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(summaries[0]) if summaries else ['filename']);writer.writeheader();writer.writerows(summaries)
    print(f'{len(rows)} files, {sum(r["bytes"] for r in rows)} bytes; unchanged stats: {all(r["stat_unchanged"] for r in rows)}')


if __name__=='__main__':main()
