"""Hash external reference media and export measured resource time series."""
import csv
import hashlib
import json
from pathlib import Path
import time
from live_v2_align import ROOT,rows
from live_v2_finalize import ATTEMPTS,FROZEN

FINAL=ROOT/'final_20261006'


def main():
    refs=json.loads((FROZEN/'annotation_index.json').read_text())['source_sha256']
    paths=list((ROOT/'comparison_recordings').glob('source_*.mkv'))+[Path(p) for p in refs]
    paths+=list((ROOT/'cache/doctr/models').glob('*.pt'))
    paths+=list((ROOT/'cache/huggingface/hub/models--PekingU--rtdetr_v2_r18vd/snapshots').glob('*/*'))
    entries=[]
    for path in sorted(set(paths)):
        with path.open('rb') as handle:digest=hashlib.file_digest(handle,'sha256').hexdigest()
        if str(path) in refs and digest!=refs[str(path)]:raise ValueError('annotation source changed')
        entries.append({'path':str(path),'size_bytes':path.stat().st_size,'sha256':digest,'archived':False})
    destination=FINAL/'external_sources.manifest.json'
    destination.write_text(json.dumps({'created_wall':time.time(),'source_identity':'operator OBS stream finish-live; original OBS video unavailable',
       'scope':'external stream-copy segments and model weights; retained at listed local example paths; media is not duplicated in raw-data archive',
       'files':entries},indent=2)+'\n')
    with (FINAL/'process_resources.csv').open('w') as handle:
        writer=csv.writer(handle);writer.writerow(['attempt','wall_time','run_media_time','pid','process_name','cpu_percent_100_per_core','rss_bytes'])
        for name in ATTEMPTS:
            for row in rows(ROOT/name/'api/api_resources.jsonl'):
                for process in row['payload']['processes']:
                    writer.writerow([name,row['wall_time'],row.get('media_time'),process['pid'],process['name'],process.get('cpu_percent'),process['rss_bytes']])
    print(json.dumps({'hashed_files':len(entries),'external_size_bytes':sum(e['size_bytes'] for e in entries),'manifest':str(destination)}))


if __name__=='__main__':main()
