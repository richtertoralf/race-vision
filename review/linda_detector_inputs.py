#!/usr/bin/env python3
"""Freeze identical lossless crops and visual references before detector inference."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def intersect(a, b):
    return [max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]


def area(b):
    return max(0, b[2]-b[0]) * max(0, b[3]-b[1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--old-reference', type=Path, required=True)
    parser.add_argument('--cases', type=Path, required=True)
    parser.add_argument('--old-images', type=Path, required=True)
    parser.add_argument('--additional-reference', type=Path, required=True)
    parser.add_argument('--additional-root', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error('output must be new')
    old = json.loads(args.old_reference.read_text())
    if digest(args.cases) != old['source_cases_sha256']:
        raise ValueError('original case manifest differs')
    cases = {r['case_id']: r for r in json.loads(args.cases.read_text())}
    new = json.loads(args.additional_reference.read_text())
    args.out.mkdir(parents=True)
    images = args.out/'images'
    images.mkdir()
    records = []

    def save(row, frame, crop, mode, bibs, objects, complete, source, subset):
        if any(int(v) != v for v in crop) or area(crop) <= 0:
            raise ValueError('invalid crop')
        pixels = np.asarray(frame.crop(crop).convert('RGB'))
        cid = row['case_id']
        path = images/f'{cid}-{mode}.png'
        Image.fromarray(pixels).save(path)
        targets = []
        for b in bibs:
            cut = intersect(b['box'], crop)
            if not area(cut):
                continue
            targets.append({**b, 'box': [cut[0]-crop[0], cut[1]-crop[1], cut[2]-crop[0], cut[3]-crop[1]],
                'full_frame_box': b['box'], 'visible_fraction': area(cut)/area(b['box'])})
        negative = []
        for b in objects:
            cut = intersect(b['box'], crop)
            if area(cut):
                negative.append({**b, 'box': [cut[0]-crop[0], cut[1]-crop[1], cut[2]-crop[0], cut[3]-crop[1]]})
        records.append({'image_id': f'{cid}/{mode}', 'case_id': cid, 'file': path.name,
            'file_sha256': digest(path), 'pixel_sha256': hashlib.sha256(pixels.tobytes()).hexdigest(),
            'width': pixels.shape[1], 'height': pixels.shape[0], 'crop_bbox': crop,
            'mode': mode, 'subset': subset, 'group_id': row.get('group_id', f'old-track-{row["track_id"]}' if 'track_id' in row else cid),
            'window_kind': row.get('window_kind', 'person'), 'tags': row.get('tags', []),
            'media_time': row['media_time'], 'source': source, 'bibs': targets,
            'non_bib_objects': negative, 'complete_annotation': complete,
            'target_visible_fraction': max((b['visible_fraction'] for b in targets if b['owner']=='query_person'), default=0)})

    for row in old['cases']:
        for key, sha in [('image','image_sha256'), ('frame_image','frame_sha256')]:
            if digest(args.old_images/row[key]) != row[sha]:
                raise ValueError('old image hash differs')
        frame = Image.open(args.old_images/row['frame_image']).convert('RGB')
        x, y = row['crop_origin']
        boxes = [{'box':[b[0]+x,b[1]+y,b[2]+x,b[3]+y], 'owner':'query_person',
                  'bib':None, 'readability':'historical_reference'} for b in row['boxes']]
        objects = []
        if not boxes:
            objects = [{'box': cases[row['case_id']]['event']['region'],
                'category':'plate' if row['case_id'] in ('V041','V049') else 'clothing_or_body',
                'note':'historical visually reviewed non-bib OCR source'}]
        # Preserve decoded old JPEG crop pixels exactly, not a re-encoded frame crop.
        person = Image.open(args.old_images/row['image']).convert('RGB')
        canvas = Image.new('RGB', frame.size)
        canvas.paste(person, (x,y))
        save(row, canvas, [x,y,x+person.width,y+person.height], 'person', boxes, objects,
             not boxes, {'file':row['image'],'sha256':row['image_sha256']}, 'old21')
        save(row, frame, cases[row['case_id']]['attempt']['crop_bbox'], 'ocr', boxes, objects,
             not boxes, {'file':row['frame_image'],'sha256':row['frame_sha256']}, 'old21')
    for row in new['cases']:
        path = args.additional_root/row['source_file']
        if digest(path) != row['source_sha256'] or row['status'] != 'reviewed_before_new_detector_inference':
            raise ValueError('additional visual reference not frozen')
        frame = Image.open(path).convert('RGB')
        x1,y1,x2,y2 = row['person_bbox']
        crops = {'person':[max(0,x1-25), max(0,y1-25), min(frame.width,x2+25), min(frame.height,y2+25)],
                 'ocr':[int(x1+.05*(x2-x1)),int(y1+.15*(y2-y1)),int(x1+.95*(x2-x1)),int(y1+.85*(y2-y1))]}
        for mode,crop in crops.items():
            save(row, frame, crop, mode, row['bibs'], row['non_bib_objects'], True,
                 {k:row[k] for k in ('source_file','source_sha256','source_video','source_video_pts_s')}, 'extension29')
    worklist = {'schema':'racevision.linda_frozen_detector_inputs/1',
        'source_hashes': {str(p):digest(p) for p in (args.old_reference,args.cases,args.additional_reference)},
        'input_builder_sha256':digest(Path(__file__)), 'images':records,
        'limits':'Visual assistant annotations, not independent ground truth. Old positive regions incomplete. New context-object windows are diagnostic, not person detections. No training or threshold fitting.'}
    (args.out/'worklist.json').write_text(json.dumps(worklist,indent=2)+'\n')
    print(len(records),'lossless crops frozen')


if __name__ == '__main__':
    main()
