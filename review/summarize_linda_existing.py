"""Read existing Linda runs only; no inference or original-video writes."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def main():
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    ids=['4125c97d875d4256bccd8498c0a77ec9','dcfe0d40f9c64629bb76498b632c76a5']
    runs=[json.loads((args.data/'workbench/runs'/i/'result.json').read_text()) for i in ids];a,b=runs
    fields=['sha256','source_stat','start','duration','source_start','width','height','analysis_hz','analysis','detector','ocr_producer','flow_settings']
    equality={k:a[k]==b[k] for k in fields}
    matched=0;different=[]
    with (args.data/'workbench/runs'/ids[0]/'samples.jsonl').open() as af,(args.data/'workbench/runs'/ids[1]/'samples.jsonl').open() as bf:
        from itertools import zip_longest
        for index,(al,bl) in enumerate(zip_longest(af,bf)):
            if al is None or bl is None:different.append(index);continue
            ar,br=json.loads(al),json.loads(bl)
            def geometry(row):return (row['media_time'],[(t['track_id'],t['bbox'],t['decision']) for t in row['tracks']])
            if geometry(ar)==geometry(br):matched+=1
            else:different.append(index)
    ak={(m['track_id'],m['number']) for m in a['messages']};bk={(m['track_id'],m['number']) for m in b['messages']}
    # Track/BIB candidates are differences to review, not ground truth.
    absent=[m for m in a['messages'] if (m['track_id'],m['number']) not in bk]
    added=[m for m in b['messages'] if (m['track_id'],m['number']) not in ak]
    selected=[m for m in absent if m['number'] in ['13','508','551']]
    examples=[]
    for r in runs:
        targets={m['media_time']:m for m in selected};nearest={}
        for line in (args.data/'workbench/runs'/r['id']/'samples.jsonl').open():
            row=json.loads(line)
            for t,m in targets.items():
                if t not in nearest or abs(row['media_time']-t)<abs(nearest[t]['media_time']-t):
                    nearest[t]={'media_time':row['media_time'],'tracks':[v for v in row['tracks'] if v['track_id']==m['track_id']]}
        examples.append({'id':r['id'],'selected_samples':[{**m,'sample':nearest[t]} for t,m in targets.items()]})
    raw=[]
    for rid in ids:
        dest=args.out/'existing_runs'/rid;dest.mkdir(parents=True,exist_ok=True)
        for source in sorted((args.data/'workbench/runs'/rid).iterdir()):
            if source.suffix not in ['.json','.jsonl']:continue
            target=dest/source.name
            if target.exists():assert digest(target)==digest(source)
            else:shutil.copyfile(source,target)
            raw.append({'source':str(source),'snapshot':str(target),'sha256':digest(target),'bytes':target.stat().st_size})
    def count_readings(rid):
        readings=0
        for line in (args.data/'workbench/runs'/rid/'attempts.jsonl').open():
            row=json.loads(line)
            # Evidence hypotheses are OCR output, not necessarily attributed number readings.
            readings+=len(row.get('evidence',[]))
        return readings
    summary={'reference':a['id'],'configured':b['id'],'metadata_equal':equality,
        'matching_sample_geometry_and_decisions':matched,'different_sample_rows':different,
        'source_hash_matches':digest(a['path'])==a['sha256'],'source_path':a['path'],
        'code_hash_differences':[k for k,v in a['code_sha256'].items() if b['code_sha256'].get(k)!=v],
        'metrics':{r['variant']:r['metrics'] for r in runs},
        'messages':{r['variant']:{'events':len(r['messages']),'distinct_track_number_pairs':len({(m['track_id'],m['number']) for m in r['messages']}),'numbers':sorted({m['number'] for m in r['messages']})} for r in runs},
        'ocr_evidence_items':{r['variant']:count_readings(r['id']) for r in runs},
        'reference_only_messages':absent,'configured_only_messages':added,'selected_loss_samples':examples,
        'raw_files':raw,'quality_scope':'No independent quality labels in these runs; differences are not correctness judgments.'}
    (args.out/'existing-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({k:summary[k] for k in ['metadata_equal','matching_sample_geometry_and_decisions','different_sample_rows','source_hash_matches','messages']},indent=2))

if __name__=='__main__':main()
