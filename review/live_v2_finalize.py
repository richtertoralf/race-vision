"""Verify completed live-v2 cycles, causal output quality and raw-data integrity."""
import argparse
import base64
from bisect import bisect_left,bisect_right
from collections import Counter,defaultdict
import hashlib
import json
import math
from pathlib import Path
import statistics
import time

import numpy as np
from live_v2_align import ROOT,PERIOD,inputs,rows
from live_v2_evaluate_sample import iou,timing

ATTEMPTS=('F_A1','F_B','F_A2')
FROZEN=ROOT/'ground_truth_frozen_20261005T170939Z'


def distribution(values):
    values=sorted(v for v in values if v is not None)
    if not values:return None
    return {'count':len(values),'min':values[0],'median':statistics.median(values),
            'mean':statistics.mean(values),'p90':values[math.ceil(.9*len(values))-1],
            'max':values[-1]}


def verify_period(name):
    frames,sigs=inputs(name)
    times=[f['media_time'] for f in frames]
    pixels={i:np.frombuffer(base64.b64decode(s['pixels_b64']),dtype=np.uint8).astype(np.float32)
            for i,s in sigs.items()}
    possible=[]
    for i,f in enumerate(frames):
        if not 30<f['media_time']<PERIOD or i not in pixels:continue
        if not any(o['bbox'][3]-o['bbox'][1]>=150 for o in f['observations']):continue
        other=bisect_left(times,f['media_time']+1)
        if other in pixels and np.mean((pixels[i]-pixels[other])**2)>2:
            possible.append(i)
    selected=possible[::max(1,len(possible)//160)]
    matches=[]
    for i in selected:
        expected=times[i]+PERIOD
        candidates=[j for j in range(bisect_left(times,expected-1),bisect_right(times,expected+1)) if j in pixels]
        if not candidates:continue
        mse,best_j=min((float(np.mean((pixels[i]-pixels[j])**2)),j) for j in candidates)
        if mse>30:continue
        # Reject static/ambiguous scenes with equally good distant matches.
        distractors=[j for j in range(bisect_left(times,expected-5),bisect_right(times,expected+5))
                     if j in pixels and abs(times[j]-times[i]-PERIOD)>1]
        other=min((float(np.mean((pixels[i]-pixels[j])**2)) for j in distractors),default=1e9)
        if other<mse+1:continue
        matches.append({'first':times[i],'second':times[best_j],
                        'period_s':times[best_j]-times[i],
                        'mse':mse,'distractor_min_mse':other})
    if len(matches)<10:raise ValueError(f'{name}: insufficient unambiguous repeat matches ({len(matches)})')
    center=statistics.median(m['period_s'] for m in matches)
    kept=[m for m in matches if abs(m['period_s']-center)<=.5]
    if len(kept)<10 or max(m['first'] for m in kept)-min(m['first'] for m in kept)<1000:
        raise ValueError('repeat evidence does not span enough video content')
    return {'method':'moving-scene RGB signatures, no OCR/ground truth; best match ±1s, static-scene rejection',
            'period_s':statistics.median(m['period_s'] for m in kept),
            'period_distribution':distribution([m['period_s'] for m in kept]),'matches':kept}


def event_integrity(directory,events):
    received={}
    gaps=[]
    for p in [directory/'api/api_events.jsonl',directory/'storage/api_shutdown.jsonl']:
        for row in rows(p):
            payload=row['payload']
            if not isinstance(payload.get('events'),list):continue
            if payload.get('gap') or payload.get('reset'):gaps.append(payload)
            for event in payload['events']:
                seq=event['sequence']
                if seq in received and received[seq]!=event:raise ValueError('conflicting event duplicate')
                received[seq]=event
    missing=[e['sequence'] for e in events if received.get(e['sequence'])!=e]
    sequences=[e['sequence'] for e in events]
    if missing or gaps or sequences!=list(range(sequences[0],sequences[-1]+1)):
        raise ValueError(f'event integrity failed: missing={missing[:10]}, gaps={len(gaps)}')
    errors=rows(directory/'api/api_errors.jsonl')
    during=[e for e in errors if e.get('media_time') is not None and e['media_time']>=30
            and e['media_time']<events[-1]['known_at']-5]
    return {'storage_events':len(events),'api_unique_events':len(received),'missing':missing,
            'gap_or_reset':len(gaps),'api_errors_total':len(errors),'api_errors_during_stable_run':during,
            'run_ended_present':events[-1]['type']=='run_ended'}


def evaluate(name,cycle,period):
    directory=ROOT/name
    frames=rows(directory/'storage/analysis_frames.jsonl')
    times=[f['media_time'] for f in frames]
    run=frames[0]['run_id']
    if len({f['run_id'] for f in frames})!=1:raise ValueError('reconnected run')
    events=rows(directory/f'storage/runs/{run}/events.jsonl')
    integrity=event_integrity(directory,events)
    alignment=json.loads((directory/'reference_alignment.json').read_text())
    index=json.loads((FROZEN/'annotation_index.json').read_text())['images']
    old={key:rows(ROOT/key/'storage/analysis_frames.jsonl') for key in alignment}
    spans={}
    for f in frames:
        for o in f['observations']:
            span=spans.setdefault(o['track_id'],[f['media_time'],f['media_time']])
            span[1]=f['media_time']
    mappings=[];used=set()
    for person in index:
        cross=person['reference_crossing']
        phase=(cross+alignment[person['attempt']]['delta_s'])%period
        expected=phase+math.ceil((cycle[0]-phase)/period)*period
        ref=min((abs(f['media_time']-cross),o['bbox']) for f in old[person['attempt']]
                if abs(f['media_time']-cross)<1 for o in f['observations'] if o['track_id']==person['reference_track'])[1]
        scores={}
        for f in frames[bisect_left(times,expected-.8):bisect_right(times,expected+.8)]:
            for o in f['observations']:
                score=iou(ref,o['bbox'])-.05*abs(f['media_time']-expected)
                scores[o['track_id']]=max(scores.get(o['track_id'],0),score)
        ranked=sorted(scores.items(),key=lambda x:-x[1])
        match={'key':person['key'],'expected_crossing':expected,'state':'unmatched','ranked_geometry':ranked[:3]}
        if ranked and ranked[0][1]>=.5 and (len(ranked)==1 or ranked[0][1]-ranked[1][1]>=.1) and ranked[0][0] not in used:
            track=ranked[0][0];used.add(track)
            match.update(state='matched',track_id=track,iou_time_score=ranked[0][1],track_first=spans[track][0],track_end=spans[track][1])
        mappings.append(match)
    # Freeze geometric associations before reading any human numbers.
    human={p['key']:p for p in json.loads((FROZEN/'classification.json').read_text())['persons']}
    output=defaultdict(dict)
    for e in events:
        if e['type']=='bib_candidates_changed' and e.get('status')=='plausible' and e.get('leader'):
            output[e['track_id']].setdefault(e['leader'],e['known_at'])
    summary=Counter(reference_persons=len(index),unique_readable=46)
    delays=[];false_pairs=correct_pairs=uncheckable_pairs=0
    for m in mappings:
        truth=human[m['key']];m['truth_class']=truth['classification']
        summary[m['state']]+=1
        if m['state']!='matched':continue
        outputs=output[m['track_id']];m['plausible_outputs']=outputs
        if truth['classification']=='unique_full_number':
            result=timing(outputs,truth['number'],m['track_end']);m['evaluation']=result;m['human_number']=truth['number']
            summary['readable_matched']+=1
            summary['correct_in_view']+=result['in_view'];summary['correct_by_15s']+=result['by_15s'];summary['correct_by_60s']+=result['by_60s']
            summary['wrong_number_persons']+=result['had_wrong_output']
            false_pairs+=sum(n!=truth['number'] for n in outputs)
            correct_pairs+=sum(n==truth['number'] for n in outputs)
            if result['known_at'] is not None:delays.append(result['known_at']-m['expected_crossing'])
        else:
            uncheckable_pairs+=len(outputs)
            summary[truth['classification']+'_matched']+=1
            summary[truth['classification']+'_output_persons']+=bool(outputs)
    summary.update(false_pairs=false_pairs,correct_pairs=correct_pairs,uncheckable_pairs=uncheckable_pairs,
                   all_pairs_on_matched_sample=false_pairs+correct_pairs+uncheckable_pairs)
    stable=[f for f in frames if cycle[0]<=f['media_time']<cycle[1]]
    gaps=[b['media_time']-a['media_time'] for a,b in zip(stable,stable[1:])]
    telemetry=rows(directory/f'storage/runs/{run}/telemetry.jsonl')
    tele=[r for r in telemetry if r['live_edge'] is not None and cycle[0]<=r['live_edge']<cycle[1]]
    jobs=rows(directory/f'storage/runs/{run}/jobs.jsonl')
    js=[j for j in jobs if cycle[0]<=j['media_time']<cycle[1]]
    actual=[j for j in js if j['started_at'] is not None]
    resource=rows(directory/'api/api_resources.jsonl')
    pid=json.loads((directory/'process.json').read_text())['pid']
    rss=[];cpus=defaultdict(list)
    for row in resource:
        if row.get('media_time') is None or not cycle[0]<=row['media_time']<cycle[1]:continue
        for proc in row['payload']['processes']:
            key='service' if proc['pid']==pid else f"{proc['name']}:{proc['pid']}"
            cpus[key].append(proc.get('cpu_percent'))
            if proc['pid']==pid:rss.append((row['media_time'],proc['rss_bytes']))
    quarter=(cycle[1]-cycle[0])/4
    rss_quarters=[statistics.median(v for t,v in rss if cycle[0]+i*quarter<=t<cycle[0]+(i+1)*quarter) for i in range(4)]
    attempts=Counter(j['track_id'] for j in actual)
    technical={'analysis_fps_mean':statistics.mean(r['analysis']['fps'] for r in tele),
       'analysis_frames':len(stable),'image_gaps':distribution(gaps),'gaps_gt_1_5s':sum(g>1.5 for g in gaps),
       'queue_jobs_max':max(sum(r['jobs']['pending'].values()) for r in tele),
       'queue_tracks_max':max(r['jobs']['pending_tracks'] for r in tele),
       'oldest_queue_image_s':distribution(r['jobs']['oldest_pending_s'] for r in tele),
       'ocr_service_s':distribution(j['service_s'] for j in actual),
       'age_at_start_s':distribution(j['started_at']-j['media_time'] for j in actual),
       'jobs_outcomes':dict(Counter(j['outcome'] for j in js)),
       'attempts_max_per_track':max(attempts.values(),default=0),
       'cpu_percent_per_process':{k:distribution(v) for k,v in cpus.items()},
       'service_rss_bytes':distribution(v for t,v in rss),'rss_quarter_median_bytes':rss_quarters,
       'rss_first_to_last_quarter_change_bytes':rss_quarters[-1]-rss_quarters[0],
       'monitor_dropped_max':max(r['monitoring']['dropped'] for r in tele),
       'monitor_restarts_max':max(r['monitoring']['restarts'] for r in tele)}
    all_cycle_pairs={(e['track_id'],e['leader']) for e in events if e['type']=='bib_candidates_changed'
          and e.get('status')=='plausible' and e.get('leader') and e['track_id'] in spans
          and cycle[0]<=spans[e['track_id']][0]<cycle[1]}
    return {'attempt':name,'run_id':run,'cycle':{'start_s':cycle[0],'end_s':cycle[1],'period_s':period,
       'origin':'repeatable moving-scene anchor; not OBS file start','partial_head_excluded':True,
       'tail_s':frames[-1]['media_time']-cycle[1]},'scope':'one complete verified repeat cycle; 60 frozen human reference persons; not full video population',
       'identity_rule':{'minimum_iou_time_score':.5,'minimum_margin':.1,'time_window_s':.8},
       'quality':dict(summary),'known_after_crossing_s':distribution(delays),'technical':technical,
       'unjudged_whole_cycle_output_pairs':len(all_cycle_pairs),'integrity':integrity,'persons':mappings}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    args.out.mkdir(exist_ok=True)
    manifest=json.loads((FROZEN/'manifest.json').read_text())
    for name,digest in manifest['sha256'].items():
        if hashlib.sha256((FROZEN/name).read_bytes()).hexdigest()!=digest:raise ValueError('frozen ground truth changed')
    loop_path=args.out/'loop_verification.json'
    if loop_path.exists():
        loop=json.loads(loop_path.read_text())
        period=loop['period_s']
    else:
        verified={name:verify_period(name) for name in ATTEMPTS}
        period=statistics.median(v['period_s'] for v in verified.values())
        if abs(period-PERIOD)>.5:raise ValueError('period differs materially from alignment assumption')
        loop={'verified':True,'period_s':period,'per_attempt':verified,'reference_anchor':{'attempt':'A1_attempt02','media_time':115.153789},
              'uncertainty':'analysis-frame sampling and stream jitter; not official timing; phase residuals reported'}
        loop_path.write_text(json.dumps(loop,indent=2)+'\n')
    results=[]
    for name in ATTEMPTS:
        alignment=json.loads((ROOT/name/'reference_alignment.json').read_text())
        start=(115.153789+alignment['A1_attempt02']['delta_s'])%period
        if start<30:start+=period
        result=evaluate(name,(start,start+period),period)
        if result['cycle']['tail_s']<60:raise ValueError('insufficient late-result tail')
        (args.out/f'{name}.json').write_text(json.dumps(result,indent=2)+'\n')
        results.append(result)
        print(json.dumps({'attempt':name,'quality':result['quality'],'fps':result['technical']['analysis_fps_mean'],'cycle':result['cycle']}),flush=True)
    combined={'created_wall':time.time(),'ground_truth':str(FROZEN),'period_s':period,'runs':results,
              'limitations':['Only sampled reference persons judged; no complete person census',
              'No human first-readable-frame times or official crossing times',
              'No visible BIB in annotation views does not prove absence throughout the track',
              'Repeated v3 runs use the same people and are not independent samples',
              'Monitor changed after F_A1; F_B and F_A2 use same updated renderer']}
    (args.out/'results.json').write_text(json.dumps(combined,indent=2)+'\n')


if __name__=='__main__':main()
