"""Supplement completed-cycle results with bounded metrics and raw API slices."""
from collections import Counter,defaultdict
import hashlib
import json
import math
from pathlib import Path
import statistics
import time
from live_v2_align import ROOT,rows
from live_v2_finalize import ATTEMPTS,FROZEN,distribution

FINAL=ROOT/'final_20261006'


def wilson(success,total):
    if not total:return None
    z=1.95996398454;p=success/total;scale=1+z*z/total
    center=(p+z*z/(2*total))/scale
    radius=z*math.sqrt(p*(1-p)/total+z*z/(4*total*total))/scale
    return [center-radius,center+radius]


def partial_compatible(pattern,number):
    """One question mark is one unknown digit, never a missing digit."""
    return len(pattern)==len(number) and all(a=='?' or a==b for a,b in zip(pattern,number))


def main():
    result=json.loads((FINAL/'results.json').read_text())
    index={p['key']:p for p in json.loads((FROZEN/'annotation_index.json').read_text())['images']}
    annotations=json.loads((FROZEN/'ground_truth.json').read_text())['images']
    original={name:rows(ROOT/name/'storage/analysis_frames.jsonl') for name in ('A1_attempt02','A1_attempt03')}
    supplement={'scope':'same frozen sample; first readable annotated sample image is not true first video readability',
                'created_wall':time.time(),'runs':{},'pooled':{}}
    for run in result['runs']:
        name=run['attempt'];start,end=run['cycle']['start_s'],run['cycle']['end_s'];directory=ROOT/name
        first_read=[];first_read_persons=[]
        for person in run['persons']:
            if person.get('human_number') is None:continue
            private=index[person['key']];readable=[];left=0
            for view in private['views']:
                width=view['crop_box'][2]-view['crop_box'][0]
                boxes=[b for b in annotations[person['key']]['boxes'] if b.get('target_track') is True
                    and b.get('readable') is True and b.get('number')==person['human_number']
                    and left<=b['x1']<b['x2']<=left+width]
                if boxes:
                    candidate=[f['media_time'] for f in original[private['attempt']]
                        if abs(f['media_time']-private['reference_crossing'])<2
                        for o in f['observations'] if o['track_id']==private['reference_track']
                        and o['bbox']==view['source_box']]
                    if candidate:
                        t=min(candidate,key=lambda t:abs(t-private['reference_crossing']))
                        readable.append(person['expected_crossing']+t-private['reference_crossing'])
                left+=width+8
            if readable:
                known=person['evaluation']['known_at'];first=min(readable)
                first_read_persons.append({'key':person['key'],'first_annotated_readable_sample_media_time':first,
                    'known_at':known,'delay_s':None if known is None else known-first})
                if known is not None:first_read.append(known-first)
        crossing={}
        for row in rows(directory/'storage/selection.jsonl'):
            for d in row['decisions']:
                t=d['crossing_media_time']
                if t is not None and start<=t<end:crossing[d['track_id']]=t
        jobs=rows(directory/f"storage/runs/{run['run_id']}/jobs.jsonl")
        samples=defaultdict(list)
        for job in jobs:
            if job['started_at'] is not None and job['track_id'] in crossing:samples[job['track_id']].append(job['media_time'])
        cover=[];illegal=[]
        for tid,t in crossing.items():
            ts=sorted(samples[tid]);count=len(ts)
            if ts:
                if ts[0]<t-3-.002 or ts[-1]>t+2+.002 or count>15:illegal.append(tid)
            cover.append({'track_id':tid,'crossing':t,'attempts':count,
              'first_relative_s':ts[0]-t if ts else None,'last_relative_s':ts[-1]-t if ts else None})
        q=run['quality'];checkable=q['correct_pairs']+q['false_pairs'];allpairs=q['all_pairs_on_matched_sample']
        unjudged=allpairs-checkable
        partial_contradictions=[]
        for person in run['persons']:
            if person.get('truth_class')!='partial_only':continue
            patterns={b['number'] for b in annotations[person['key']]['boxes']
                if b.get('target_track') is True and b.get('readable') is True
                and '?' in b.get('number','')}
            for number,known in person.get('plausible_outputs',{}).items():
                if patterns and not any(partial_compatible(p,number) for p in patterns):
                    partial_contradictions.append({'key':person['key'],'track_id':person['track_id'],
                        'human_patterns':sorted(patterns),'output':number,'known_at':known})
        api_out=FINAL/'cycle_api'/name;api_out.mkdir(parents=True,exist_ok=True)
        counts={};source_digests={}
        for source in sorted((directory/'api').glob('api_*.jsonl')):
            output=api_out/source.name
            count=0
            with source.open('rb') as inp,output.open('wb') as dst:
                digest=hashlib.sha256()
                for line in inp:
                    digest.update(line);row=json.loads(line);media=row.get('media_time')
                    if media is not None and start<=media<end+60:dst.write(line);count+=1
                source_digests[str(source)]=digest.hexdigest()
            counts[source.name]=count
        (api_out/'slice_manifest.json').write_text(json.dumps({'scope':'unchanged raw response rows selected by receipt live-edge within complete cycle plus 60s tail; full prehistory retained in original archive',
             'start_s':start,'end_s':end,'tail_end_s':end+60,'records':counts,'source_sha256':source_digests},indent=2)+'\n')
        rss=[]
        pid=json.loads((directory/'process.json').read_text())['pid']
        for row in rows(directory/'api/api_resources.jsonl'):
            if row.get('media_time') is None or row['media_time']<30:continue
            for p in row['payload']['processes']:
                if p['pid']==pid:rss.append((row['media_time'],p['rss_bytes']))
        tenminutes=[]
        for minute in range(0,140,10):
            values=[v for t,v in rss if minute*60<=t<(minute+10)*60]
            if values:tenminutes.append({'start_minute':minute,'median_rss_bytes':statistics.median(values)})
        supplement['runs'][name]={'correct_15_fraction':q['correct_by_15s']/46,
          'correct_15_wilson_95':wilson(q['correct_by_15s'],46),
          'false_checkable_pair_fraction':q['false_pairs']/checkable,
          'false_checkable_pair_wilson_95':wilson(q['false_pairs'],checkable),
          'false_among_all_sample_pairs_lower_bound':q['false_pairs']/allpairs,
          'uncheckable_pairs':unjudged,'uncheckable_pair_fraction':unjudged/allpairs,
          'partial_pattern_contradictions':partial_contradictions,
          'known_false_among_all_sample_pairs_including_partial':(q['false_pairs']+len(partial_contradictions))/allpairs,
          'global_stream_false_fraction':None,'all_truth_number_lengths':{'3':46,'1':0,'2':0},
          'known_after_first_annotated_readable_sample_image_s':distribution(first_read),
          'first_readable_sample_persons':first_read_persons,
          'finish_window':{'tracks':len(cover),'attempt_count':distribution(c['attempts'] for c in cover),
             'first_relative_s':distribution(c['first_relative_s'] for c in cover),
             'last_relative_s':distribution(c['last_relative_s'] for c in cover),'violations':illegal,'tracks_detail':cover},
          'whole_attempt_rss_10minute_medians':tenminutes}
        if illegal:raise ValueError(f'finish budget/window violation: {illegal}')
    for variant,names in {'v3':['F_A1','F_A2'],'exact2':['F_B']}.items():
        selected=[r for r in result['runs'] if r['attempt'] in names]
        totals=Counter()
        for r in selected:totals.update(r['quality'])
        supplement['pooled'][variant]={'attempts':names,'person_observations':60*len(names),
          'unique_readable_source_persons':46,'readable_person_observations':46*len(names),
          'counts':dict(totals),'note':'v3 repeats the same source persons; pooled counts are not independent trials'}
    (FINAL/'supplement.json').write_text(json.dumps(supplement,indent=2)+'\n')
    print(json.dumps({name:{k:v for k,v in r.items() if k not in ['first_readable_sample_persons','finish_window','whole_attempt_rss_10minute_medians']} for name,r in supplement['runs'].items()},indent=2))


if __name__=='__main__':main()
