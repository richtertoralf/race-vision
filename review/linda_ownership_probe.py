#!/usr/bin/env python3
"""Offline ownership reconstruction with existing detections and saved object evidence."""

import argparse
import hashlib
import json
import resource
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import numpy as np
from PIL import Image,ImageDraw

from racevision.bib_attribution import PersonBox,TorsoAttributor
from racevision.bib_evidence import BibAttempt,BibEvidence,Producer
from racevision.context import FrameContext
from review.linda_detector_evaluate import iou
from review.linda_surface_probe import coverage


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def decide(attempt, persons, proposals):
    baseline,=TorsoAttributor().assign(attempt,persons)
    support=max((coverage(attempt.evidence[0].region,p) for p in proposals),default=0)
    owner=baseline.track_id
    unique=owner if len(baseline.candidates)==1 else None
    return {'baseline':owner,'unique_holder':unique,
        'object_support':owner if support>=.5 else None,
        'object_and_unique':unique if support>=.5 else None},baseline,support


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference',type=Path,required=True)
    parser.add_argument('--worklist',type=Path,required=True)
    parser.add_argument('--runner-results',type=Path,required=True)
    parser.add_argument('--frame-root',type=Path,help='Restored frames named by SHA-256 plus original suffix')
    parser.add_argument('--saved-person-frames',type=Path,help='Replay preserved detections without neural inference')
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():parser.error('output must be new')
    args.out.mkdir(parents=True)
    ref=json.loads(args.reference.read_text())
    work=json.loads(args.worklist.read_text())
    worker=json.loads((args.runner_results/'manifest.json').read_text())
    if worker['worklist_sha256']!=sha(args.worklist) or worker['model']!='runner_rgb':
        raise ValueError('incompatible saved object evidence')
    items={r['case_id']:r for r in work['images'] if r['mode']=='person'}
    saved={r['image_id']:r for r in json.loads((args.runner_results/'predictions.json').read_text())}
    if args.saved_person_frames:
        replay=json.loads(args.saved_person_frames.read_text())
        detector=None;load_s=0
        DEFAULT_MODEL='PekingU/rtdetr_v2_r18vd'
        DEFAULT_REVISION='5650961749fa93567c0d46fc7f43ea4f9e914107'
    else:
        replay=None
        from racevision.detection import PersonDetector,DEFAULT_MODEL,DEFAULT_REVISION
        import torch
        torch.set_num_threads(2)
        started=time.perf_counter();detector=PersonDetector(threads=2)
        load_s=time.perf_counter()-started
    frames={};details=[];calls=[]
    for row in ref['probes']:
        path=Path(row['frame_file'])
        if args.frame_root:path=args.frame_root/(row['frame_sha256']+path.suffix)
        if sha(path)!=row['frame_sha256']:raise ValueError('frame bytes differ')
        if row['frame_sha256'] not in frames:
            if replay is not None:
                frames[row['frame_sha256']]=replay[row['frame_sha256']]
            else:
                pixels=np.asarray(Image.open(path).convert('RGB'))
                wall,cpu=time.perf_counter(),time.process_time()
                detected=detector.detect(pixels)
                elapsed={'wall_s':time.perf_counter()-wall,'cpu_s':time.process_time()-cpu}
                frames[row['frame_sha256']]={'path':str(path),'detections':[
                    {'id':n,'box':d.bbox.tolist(),'confidence':d.confidence} for n,d in enumerate(detected)],
                    'timing':elapsed}
        frame=frames[row['frame_sha256']]
        persons=[PersonBox(d['id'],tuple(d['box'])) for d in frame['detections']]
        closest=max(persons,key=lambda p:iou(p.bbox,row['person_bbox']),default=None)
        overlap=iou(closest.bbox,row['person_bbox']) if closest else 0
        query_id=closest.track_id if overlap>=.5 else -1
        # A manually located region is not an actual detector's bib claim.
        evidence=BibEvidence(tuple(row['region']),None,claim='text')
        context=FrameContext(None,row['media_time'],0,None,1280,720)
        attempt=BibAttempt(context,query_id,tuple(row['person_bbox']),(0,0,1280,720),Producer('offline_probe','1'),(evidence,))
        item=items[row['model_case_id']];ox,oy=item['crop_bbox'][:2]
        proposals=[[p['box'][0]+ox,p['box'][1]+oy,p['box'][2]+ox,p['box'][3]+oy]
            for p in saved[item['image_id']]['predictions'] if p['score']>=.25]
        decisions,baseline,support=decide(attempt,persons,proposals)
        expected=query_id if row['physical_owner']=='query_person' and query_id>=0 else None
        adjudicable=row['physical_owner']!='unreviewed' and not (row['physical_owner']=='query_person' and query_id<0)
        result={'probe_id':row['probe_id'],'cohort':row['cohort'],'media_time':row['media_time'],
            'source_frame_sha256':row['frame_sha256'],'historical_track_id':row['track_id'],
            'query_detection_id':query_id if query_id>=0 else None,'query_match_iou':overlap,
            'person_count':len(persons),'baseline_reason':baseline.reason,'torso_candidates':list(baseline.candidates),
            'object_support_fraction':support,'object_is_bib_reference':row['object_is_bib'],
            'physical_owner_reference':row['physical_owner'],'expected_detection_id':expected,
            'ownership_adjudicable':adjudicable,'decisions':decisions}
        details.append(result)
        # Rules only, excluding all neural inference and image I/O.
        wall,cpu=time.perf_counter(),time.process_time()
        for _ in range(200):decide(attempt,persons,proposals)
        calls.append({'wall_s_per_combined_call':(time.perf_counter()-wall)/200,
                      'cpu_s_per_combined_call':(time.process_time()-cpu)/200})
        image=Image.open(path).convert('RGB');draw=ImageDraw.Draw(image)
        for person in persons:
            draw.rectangle(person.bbox,outline='cyan',width=1)
            draw.text(person.bbox[:2],str(person.track_id),fill='cyan')
        draw.rectangle(row['person_bbox'],outline='yellow',width=2)
        draw.rectangle(row['region'],outline='red',width=2)
        draw.text((10,10),f'{row["probe_id"]} query={query_id} baseline={decisions["baseline"]} unique={decisions["unique_holder"]} object={support:.2f}',fill='red')
        image.save(args.out/(row['probe_id']+'.jpg'),quality=92)
    summary={}
    for name in ('baseline','unique_holder','object_support','object_and_unique'):
        cohorts={}
        for cohort in ('historical_ocr_regions','manual_surface_region_no_ocr','all'):
            rows=[r for r in details if cohort=='all' or r['cohort']==cohort]
            cohorts[cohort]={'probes':len(rows),'paper_regions':sum(r['object_is_bib_reference'] for r in rows),
                'accepted_paper_regions':sum(r['object_is_bib_reference'] and r['decisions'][name] is not None for r in rows),
                'accepted_paper_correct_owner':sum(r['object_is_bib_reference'] and r['ownership_adjudicable'] and r['decisions'][name] is not None and r['decisions'][name]==r['expected_detection_id'] for r in rows),
                'accepted_non_bib_regions':sum(not r['object_is_bib_reference'] and r['decisions'][name] is not None for r in rows),
                'adjudicable_ownership':sum(r['ownership_adjudicable'] for r in rows),
                'wrong_physical_owner':sum(r['ownership_adjudicable'] and r['decisions'][name] is not None and r['decisions'][name]!=r['expected_detection_id'] for r in rows),
                'unassigned_or_suspended':sum(r['decisions'][name] is None for r in rows)}
        summary[name]=cohorts
    manifest={'reference_sha256':sha(args.reference),'worklist_sha256':sha(args.worklist),
        'runner_manifest_sha256':sha(args.runner_results/'manifest.json'),'code_sha256':sha(Path(__file__)),
        'person_model':DEFAULT_MODEL,'revision':DEFAULT_REVISION,'person_threshold':.25,'input_size':640,
        'threads':2,'person_model_load_wall_s':load_s,'frames':len(frames),
        'replayed_person_detections':replay is not None,
        'person_inference_median_wall_s':statistics.median(f['timing']['wall_s'] for f in frames.values()),
        'rule_median_wall_s':statistics.median(c['wall_s_per_combined_call'] for c in calls),
        'rule_median_cpu_s':statistics.median(c['cpu_s_per_combined_call'] for c in calls),
        'peak_process_rss_mib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
        'limits':'Fresh per-frame detections, no historical tracker/static-text reconstruction. Synthetic frame IDs are not Race-Vision tracks. New manually located evidence is not OCR. Existing person weights/cache used offline only.'}
    for name,value in [('manifest.json',manifest),('frames.json',frames),('details.json',details),('summary.json',summary)]:
        (args.out/name).write_text(json.dumps(value,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
