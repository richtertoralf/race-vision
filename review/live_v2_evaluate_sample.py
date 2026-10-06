"""Evaluate a frozen human sample; link persons by time/geometry before reading labels."""
import argparse
import json
import statistics
import time
from pathlib import Path

from live_v2_align import PERIOD, ROOT, rows


def iou(a,b):
    width=max(0,min(a[2],b[2])-max(a[0],b[0]))
    height=max(0,min(a[3],b[3])-max(a[1],b[1]))
    intersection=width*height
    union=(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-intersection
    return intersection/union if union>0 else 0


def timing(outputs, number, track_end):
    """Use first knowledge time; a later correction does not erase a wrong output."""
    known=outputs.get(number)
    return {'known_at':known,'in_view':known is not None and known<=track_end,
            'by_15s':known is not None and known<=track_end+15,
            'by_60s':known is not None and known<=track_end+60,
            'had_wrong_output':any(candidate!=number for candidate in outputs)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--current',required=True)
    parser.add_argument('--frozen',type=Path,required=True)
    args=parser.parse_args()
    index=json.loads((args.frozen/'annotation_index.json').read_text())['images']
    alignment=json.loads((ROOT/args.current/'reference_alignment.json').read_text())
    current=rows(ROOT/args.current/'storage/analysis_frames.jsonl')
    edge=current[-1]['media_time']
    old={name:rows(ROOT/name/'storage/analysis_frames.jsonl') for name in alignment}
    spans={}
    for row in current:
        for obs in row['observations']:
            span=spans.setdefault(obs['track_id'],[row['media_time'],row['media_time']])
            span[1]=row['media_time']
    mappings=[]
    used=set()
    for person in index:
        reference=person['attempt'];cross=person['reference_crossing']
        expected=(cross+alignment[reference]['delta_s'])%PERIOD
        # Technical partial snapshot: allow only occurrences with a >=65 s tail.
        if expected+65>edge:
            mappings.append({'key':person['key'],'state':'not_yet_observed','expected_crossing':expected})
            continue
        observations=[(abs(row['media_time']-cross),obs['bbox']) for row in old[reference]
            if abs(row['media_time']-cross)<1 for obs in row['observations']
            if obs['track_id']==person['reference_track']]
        if not observations:raise ValueError('reference track geometry absent')
        reference_box=min(observations,key=lambda x:x[0])[1]
        scores={}
        for row in current:
            dt=abs(row['media_time']-expected)
            if dt>.8:continue
            for obs in row['observations']:
                score=iou(reference_box,obs['bbox'])-.05*dt
                scores[obs['track_id']]=max(scores.get(obs['track_id'],0),score)
        ranked=sorted(scores.items(),key=lambda item:-item[1])
        row={'key':person['key'],'expected_crossing':expected,'state':'unmatched'}
        if ranked and ranked[0][1]>=.5 and (len(ranked)==1 or ranked[0][1]-ranked[1][1]>=.1):
            track=ranked[0][0]
            if track not in used:
                used.add(track);row.update(state='matched',track_id=track,iou_time_score=ranked[0][1])
        mappings.append(row)
    # Only now access human numbers: labels cannot influence identity matching.
    human={p['key']:p for p in json.loads((args.frozen/'classification.json').read_text())['persons']}
    events=[e for p in (ROOT/args.current/'storage/runs').glob('*/events.jsonl') for e in rows(p)]
    plausible={}
    for e in events:
        if e['type']=='bib_candidates_changed' and e.get('status')=='plausible' and e.get('leader'):
            key=(e['track_id'],e['leader'])
            plausible[key]=min(plausible.get(key,float('inf')),e['known_at'])
    summary={'reference_persons':60,'observed_with_tail':sum(m['state']!='not_yet_observed' for m in mappings),
        'geometry_matched':sum(m['state']=='matched' for m in mappings),
        'unique_readable_observed':0,'unique_readable_matched':0,'correct_in_view':0,
        'correct_by_15s_after_end':0,'correct_by_60s_after_end':0,
        'wrong_number_persons_in_matched_unique_truth':0,'matched_no_visible_bib':0,
        'outputs_on_no_visible_bib':0,'unmatched_observed':sum(m['state']=='unmatched' for m in mappings)}
    delays=[]
    for mapping in mappings:
        truth=human[mapping['key']];mapping['truth_class']=truth['classification']
        if mapping['state']=='not_yet_observed':continue
        if truth['classification']=='unique_full_number':summary['unique_readable_observed']+=1
        if mapping['state']!='matched':continue
        track=mapping['track_id'];end=spans[track][1]
        outputs={n:k for (i,n),k in plausible.items() if i==track}
        mapping.update(track_end=end,plausible_outputs=outputs)
        if truth['classification']=='unique_full_number':
            summary['unique_readable_matched']+=1
            result=timing(outputs,truth['number'],end)
            known=result['known_at'];mapping['correct_known_at']=known
            if known is not None:
                summary['correct_in_view']+=result['in_view']
                summary['correct_by_15s_after_end']+=result['by_15s']
                summary['correct_by_60s_after_end']+=result['by_60s']
                delays.append(known-mapping['expected_crossing'])
            summary['wrong_number_persons_in_matched_unique_truth']+=result['had_wrong_output']
        if truth['classification']=='no_bib_visible':
            summary['matched_no_visible_bib']+=1
            summary['outputs_on_no_visible_bib']+=bool(outputs)
    summary['median_known_after_crossing_s']=statistics.median(delays) if delays else None
    result={'created_wall':time.time(),'run':args.current,'live_edge_snapshot':edge,
        'scope':'PROVISIONAL partial cycle; matched human sample only; not the full output population',
        'identity_rule':{'minimum_iou_time_score':.5,'minimum_margin':.1,'time_window_s':.8},
        'ground_truth_directory':str(args.frozen),'summary':summary,'persons':mappings}
    destination=ROOT/args.current/f'sample_preliminary_{int(time.time())}.json'
    destination.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'path':str(destination),'summary':summary},indent=2))


if __name__=='__main__':main()
