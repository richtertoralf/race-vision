"""Offline comparison on operator-reviewed, reconstructed same-frame crops."""
import argparse,json,re,time,statistics,hashlib
from pathlib import Path
import numpy as np
from PIL import Image
import torch
from doctr.models import ocr_predictor


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset',type=Path,required=True)
    parser.add_argument('--reviews',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=False)
    data=json.loads((args.dataset/'data.json').read_text());reviews={r['id']:r for r in json.loads(args.reviews.read_text())['reviews']}
    torch.set_num_threads(2)
    model=ocr_predictor(det_arch='db_mobilenet_v3_large',reco_arch='parseq',pretrained=True)
    images={x['id']:np.asarray(Image.open(args.dataset/x['crop_image']).convert('RGB')) for x in data['items']}
    raw=[];metrics={}
    for size in (384,640):
        pre=model.det_predictor.pre_processor;pre.resize.output_size=(size,size);pre.resize.size=(size,size)
        model([images[data['items'][0]['id']]])
        for item in data['items']:
            start=time.monotonic();page=model([images[item['id']]]).pages[0];elapsed=time.monotonic()-start
            words=[{'text':w.value,'score':float(w.confidence),'geometry':w.geometry} for b in page.blocks for l in b.lines for w in l.words]
            # Apply the same broadcast-overlap rejection as the live test adapter.
            x0,y0,_,_=item['attempt']['crop_bbox'];h,w=images[item['id']].shape[:2];fw=item['attempt']['frame']['width'];fh=item['attempt']['frame']['height']
            def allowed(word):
                (a,b),(c,d)=word['geometry'];a,c=a*w+x0,c*w+x0;b,d=b*h+y0,d*h+y0
                return min(c,.81*fw)<=max(a,.20*fw) or min(d,.94*fh)<=max(b,.79*fh)
            retained=[v for v in words if allowed(v)]
            row={'id':item['id'],'size':size,'service_s':elapsed,'words':words,'retained_words':retained};raw.append(row)
            with (args.out/'raw.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')
        selected=[r for r in raw if r['size']==size];counts={'readable':0,'exact_present':0,'digits_without_exact':0,'no_usable_digits':0,'exact_with_extra_digits':0,'non_athlete_with_digits':0}
        for row in selected:
            truth=reviews[row['id']];nums=[v['text'].strip() for v in row['retained_words'] if re.fullmatch(r'\d{1,5}',v['text'].strip()) and v['score']>=.5]
            if truth['note']=='kein Sportler':counts['non_athlete_with_digits']+=bool(nums)
            elif truth['visibility']=='readable':
                counts['readable']+=1;exact=truth['visible_bib'] in nums;counts['exact_present']+=exact;counts['digits_without_exact']+=bool(nums) and not exact;counts['no_usable_digits']+=not nums;counts['exact_with_extra_digits']+=exact and any(n!=truth['visible_bib'] for n in nums)
        metrics[str(size)]={**counts,'median_service_s':statistics.median(r['service_s'] for r in selected)}
    report={'scope':'Targeted offline same-image comparison; reconstructed JPEG crops, not original live input; 2 threads while live test continues, timings not standalone live-capacity evidence','variants':metrics,'sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [args.dataset/'data.json',args.reviews,Path(__file__)]}}
    (args.out/'metrics.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
