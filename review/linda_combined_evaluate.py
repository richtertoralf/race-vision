#!/usr/bin/env python3
"""Compare individual plausible declarations against explicitly scoped visual labels."""

import argparse
import csv
import json
from pathlib import Path


def classify(event,reference):
    if reference is None:return 'unknown','unreviewed_track'
    if reference['state']=='paper_number_unknown' or event['media_time']<reference.get('valid_from_media_time',-1e20):
        return 'unknown','number_or_temporal_identity_unresolved'
    if reference['state']=='no_bib':return 'false','non_bib'
    expected=reference['observed_bib'];n=event['bib']
    if n==expected:return 'correct','visually_matching_number_at_reviewed_track_phase'
    if n in expected:return 'false','partial_reading'
    if expected in n:return 'false','extra_digit'
    return 'false','wrong_digits'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference',type=Path,required=True)
    parser.add_argument('--results',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():parser.error('output must be new')
    refs={(r['episode_id'],r['track_id']):r for r in json.loads(args.reference.read_text())['labels']}
    variants={};rows=[]
    for folder in sorted(args.results.iterdir()):
        if not (folder/'manifest.json').exists():continue
        m=json.loads((folder/'manifest.json').read_text());details=[]
        for ep in m['episodes']:
            data=json.loads((folder/(ep['episode_id']+'.json')).read_text())
            for e in data['declarations']:
                ref=refs.get((ep['episode_id'],e['track_id']));verdict,reason=classify(e,ref)
                d={'variant':m['variant'],'episode_id':ep['episode_id'],'track_id':e['track_id'],
                   'bib':e['bib'],'expected_bib':None if ref is None else ref['observed_bib'],
                   'media_time':e['media_time'],'known_at':e['known_at'],'track_first_seen':e['track_first_seen'],
                   'knowledge_after_source_s':e['known_at']-e['media_time'],
                   'verdict':verdict,'reason':reason}
                details.append(d);rows.append(d)
        counts={v:sum(r['verdict']==v for r in details) for v in ('correct','false','unknown')}
        variants[m['variant']]={'declarations':len(details),**counts,
            'correct_distinct_track_bib_pairs':len({(r['episode_id'],r['track_id'],r['bib']) for r in details if r['verdict']=='correct'}),
            'correct_distinct_bib_strings':len({r['bib'] for r in details if r['verdict']=='correct'}),
            'model_query_calls':len(m['calls']),'required_extractor_cpu_s':m['sum_required_extractor_cpu_s'],
            'actual_new_model_queries':m['actual_new_model_queries'],'cache_hits':m['cache_hits'],
            'quality_worker_peak_rss_mib':m['peak_process_rss_mib'],'details':details}
    base=variants['baseline_v3']
    def keys(v):return {(r['episode_id'],r['track_id'],r['bib']) for r in v['details'] if r['verdict']=='correct'}
    base_keys=keys(base)
    for v in variants.values():
        v['correct_pairs_gained_vs_baseline']=sorted(keys(v)-base_keys)
        v['correct_pairs_lost_vs_baseline']=sorted(base_keys-keys(v))
        times={}
        for r in v['details']:
            if r['verdict']=='correct':times.setdefault((r['episode_id'],r['track_id'],r['bib']),r['known_at'])
        base_times={}
        for r in base['details']:
            if r['verdict']=='correct':base_times.setdefault((r['episode_id'],r['track_id'],r['bib']),r['known_at'])
        v['first_correct_delays_vs_baseline']=[{'episode':k[0],'track_id':k[1],'bib':k[2],'delay_s':times[k]-base_times[k]} for k in sorted(times.keys()&base_times.keys())]
    args.out.mkdir(parents=True)
    (args.out/'summary.json').write_text(json.dumps({'variants':variants,'limits':'Conditional visual declaration review; not representative event accuracy, not independent double review. Mixed identity remains unknown. Track/bib pairs are not unique physical athletes.'},indent=2)+'\n')
    with (args.out/'declarations.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n");writer.writeheader();writer.writerows(rows)
    for name,v in variants.items():print(name,{k:v[k] for k in ['correct','false','unknown','required_extractor_cpu_s','correct_pairs_lost_vs_baseline']})


if __name__=='__main__':main()
