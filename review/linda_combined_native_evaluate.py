#!/usr/bin/env python3
"""Summarize recorded native-paced workloads and separately reviewed identity limits."""
import argparse
import json
from pathlib import Path


def quantile(values,p):
    if not values:return None
    values=sorted(values)
    return values[round((len(values)-1)*p)]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():parser.error('output must be new')
    variants={}
    for folder in sorted(args.results.iterdir()):
        m=json.loads((folder/'manifest.json').read_text());episodes=[];declarations=[]
        for ep in m['results']:
            run=folder/ep['episode_id']/'runs'/ep['run_id']
            def rows(name):return [json.loads(s) for s in (run/(name+'.jsonl')).read_text().splitlines()]
            jobs=rows('jobs');events=rows('events')
            # Job files append transitions: count final rows once per moment.
            jobs=list({r['moment_id']:r for r in jobs}.values())
            completed=[j for j in jobs if j['outcome'] in ('executed','no_hit')]
            service=[j['service_s'] for j in completed if j['service_s'] is not None]
            waits=[j['started_at']-j['created_at'] for j in completed if j['started_at'] is not None]
            declarations.extend({'episode_id':ep['episode_id'],**e} for e in events if e['type']=='bib_plausible')
            episodes.append({**ep,'jobs':len(jobs),'completed':len(completed),
                'run_ended':sum(j['reason']=='run_ended' for j in jobs),
                'completed_service_median_s':quantile(service,.5),'completed_service_p95_s':quantile(service,.95),
                'completed_wait_p95_s':quantile(waits,.95)})
        variants[folder.name]={k:m[k] for k in ('wall_s','process_cpu_s','child_cpu_s','peak_process_rss_mib','sampled_max_process_plus_children_rss_mib')}
        variants[folder.name].update({'analysed':sum(e['analysed'] for e in episodes),
            'received':sum(e['received'] for e in episodes),'episodes':episodes,'declarations':declarations,
            'visually_matching_source_numbers':len(declarations),
            'source_number_false':0,'unsafe_identity_changed_before_publication':1 if 'softgate' in folder.name else 0})
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps({'variants':variants,
        'reviewer':'assistant_visual_review',
        'visual_basis':'Source galleries and native-publication-phase.jpg reviewed; matching source numbers are not automatically safe person/track declarations.',
        'identity_findings':[
            'Softgate D02/T9: source328 on girl1396.762; track9 on cyan-jacket adult1397.679; plausible328 only published1399.787. Numeral matches source, association unsafe at publication.',
            'Baseline D02/T9 and T14 change person after their plausible328/300 declarations; initial source and latest observed phase before publication match, later track projection unsafe.',
            'Other eight declaration publication snapshots match source person or last-seen person; sparse sampled review does not establish continuous identity or event ground truth.'
        ],'limits':'Three12s clips per variant, one run each; no RTSP/API, reset contexts, finite EOF cancellation; no population precision/recall or steady-state guarantee.'},indent=2)+'\n')


if __name__=='__main__':main()
