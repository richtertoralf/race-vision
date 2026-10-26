#!/usr/bin/env python3
"""Evaluate frozen visible surfaces without equating crops with event accuracy."""

import argparse
import hashlib
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review.linda_detector_inputs import area, intersect


def iou(a,b):
    common = area(intersect(a,b))
    union = area(a)+area(b)-common
    return common/union if union else 0


def match(bibs, predictions, threshold):
    pairs = sorted([(iou(g['box'],p['box']),gi,pi) for gi,g in enumerate(bibs)
                    for pi,p in enumerate(predictions)], reverse=True)
    used_g, used_p = set(), set()
    for overlap,gi,pi in pairs:
        if overlap >= threshold and gi not in used_g and pi not in used_p:
            used_g.add(gi); used_p.add(pi)
    return used_g, used_p


def evaluate_image(item, predictions, threshold):
    pred = [p for p in predictions if p['score'] >= threshold]
    gt = item['bibs']
    # Tiny visible neighbour fragments are known BIBs, but not full localization targets.
    eligible = [g for g in gt if g['visible_fraction'] >= .5]
    query = [g for g in eligible if g['owner']=='query_person']
    hits50, _ = match(eligible,pred,.5)
    hits30, _ = match(eligible,pred,.3)
    q50 = sum(any(iou(g['box'],p['box'])>=.5 for p in pred) for g in query)
    q30 = sum(any(iou(g['box'],p['box'])>=.3 for p in pred) for g in query)
    classifications = []
    for p in pred:
        best = max((iou(g['box'],p['box']) for g in gt), default=0)
        if best >= .5:
            category='bib_iou50'
        elif any(area(intersect(g['box'],p['box']))/area(g['box']) >= .5 or
                 area(intersect(g['box'],p['box']))/area(p['box']) >= .3 for g in gt):
            category='bib_overlap_poor_localization'
        elif not item['complete_annotation']:
            category='unreviewed_positive_region'
        else:
            obj=max(item['non_bib_objects'],key=lambda o:iou(o['box'],p['box']), default=None)
            if obj and (iou(obj['box'],p['box'])>=.1 or
                        area(intersect(obj['box'],p['box']))/area(p['box'])>=.5):
                category='non_bib/'+obj['category']
            else:
                category='non_bib/unclassified_region'
        classifications.append({**p,'reference_relation':category,'best_bib_iou':best})
    return {'image_id':item['image_id'],'case_id':item['case_id'],'subset':item['subset'],
        'mode':item['mode'],'window_kind':item['window_kind'],'group_id':item['group_id'],
        'query_targets':len(query),'query_hits_iou50':q50,'query_hits_iou30':q30,
        'all_eligible_targets':len(eligible),'all_hits_iou50':len(hits50),'all_hits_iou30':len(hits30),
        'negative_only':item['complete_annotation'] and not gt,
        'proposal_count':len(pred),'reference_relations':dict(Counter(p['reference_relation'] for p in classifications)),
        'predictions':classifications,'target_visible_fraction':item['target_visible_fraction'],'tags':item['tags']}


def aggregate(details):
    sums = {k:sum(r[k] for r in details) for k in ('query_targets','query_hits_iou50','query_hits_iou30',
                'all_eligible_targets','all_hits_iou50','all_hits_iou30','proposal_count')}
    counts=Counter()
    for r in details:counts.update(r['reference_relations'])
    return {'images':len(details),**sums,'negative_images':sum(r['negative_only'] for r in details),
        'negative_images_with_proposal':sum(r['negative_only'] and bool(r['proposal_count']) for r in details),
        'negative_proposals':sum(r['proposal_count'] for r in details if r['negative_only']),
        'reference_relations':dict(counts)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worklist',type=Path,required=True)
    parser.add_argument('--results',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():parser.error('output must be new')
    raw=args.worklist.read_bytes();work=json.loads(raw)
    models={}
    for folder in sorted(args.results.iterdir()):
        if not folder.is_dir():continue
        manifest=json.loads((folder/'manifest.json').read_text())
        if manifest['worklist_sha256']!=hashlib.sha256(raw).hexdigest():raise ValueError('mixed inputs')
        predictions=json.loads((folder/'predictions.json').read_text())
        if [r['image_id'] for r in predictions]!=[r['image_id'] for r in work['images']]:raise ValueError('missing/reordered inputs')
        native=.1 if manifest['model']=='rtdetr_reference' else .25
        thresholds={}
        native_details=[]
        for score in (.01,.05,.1,.25,.5,.75,.9):
            details=[evaluate_image(item,row['predictions'],score) for item,row in zip(work['images'],predictions)]
            split={}
            for subset in ('old21','extension29','all'):
                for mode in ('person','ocr'):
                    selected=[r for r in details if r['mode']==mode and (subset=='all' or r['subset']==subset)]
                    split[subset+'/'+mode]=aggregate(selected)
            thresholds[str(score)]=split
            if score==native:native_details=details
        timing={}
        for mode in ('person','ocr','all'):
            timings=[t for item,row in zip(work['images'],predictions) if mode=='all' or item['mode']==mode for t in row['timings']]
            wall=[t['wall_s'] for t in timings];cpu=[t['cpu_s'] for t in timings]
            timing[mode]={'measured_calls':len(wall),'median_wall_s':statistics.median(wall),
                'p95_wall_s':sorted(wall)[int(.95*(len(wall)-1))],'median_cpu_s':statistics.median(cpu),
                'cpu_percent':100*sum(cpu)/sum(wall),'sequential_crops_per_s':len(wall)/sum(wall)}
        models[manifest['model']]={'native_score':native,'thresholds':thresholds,'native_details':native_details,
             'timing':timing,'memory_mb':manifest['memory_mb'],'manifest':manifest}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps({'worklist_sha256':hashlib.sha256(raw).hexdigest(),
        'code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'models':models,
        'limits':'Counts are conditional on frozen assistant annotations. Relation labels are geometry summaries requiring visual review; no representative event precision/recall. Scores not calibrated between models.'},indent=2)+'\n')


if __name__=='__main__':main()
