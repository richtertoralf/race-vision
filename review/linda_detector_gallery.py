#!/usr/bin/env python3
"""Render review sheets from saved predictions, never generate reference labels."""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worklist',type=Path,required=True)
    parser.add_argument('--evaluation',type=Path,required=True)
    parser.add_argument('--images',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--mode',choices=('person','ocr'),required=True)
    args=parser.parse_args()
    if args.out.exists():parser.error('gallery must be new')
    args.out.mkdir(parents=True)
    work=json.loads(args.worklist.read_text())
    evaluation=json.loads(args.evaluation.read_text())
    names=['rtdetr_reference','runner_rgb','faraphel_nano']
    rows={n:{r['image_id']:r for r in evaluation['models'][n]['native_details']} for n in names}
    items=[r for r in work['images'] if r['mode']==args.mode]
    for start in range(0,len(items),4):
        sheet=Image.new('RGB',(1200,1040),'#222')
        draw=ImageDraw.Draw(sheet)
        for i,item in enumerate(items[start:start+4]):
            for j,name in enumerate(names):
                img=Image.open(args.images/item['file']).convert('RGB')
                d=ImageDraw.Draw(img)
                for b in item['bibs']:d.rectangle(b['box'],outline='lime',width=2)
                for b in item['non_bib_objects']:d.rectangle(b['box'],outline='orange',width=1)
                row=rows[name][item['image_id']]
                for p in row['predictions']:
                    d.rectangle(p['box'],outline='red',width=1)
                    d.text((p['box'][0],max(0,p['box'][1]-10)),f'{p["score"]:.2f}',fill='red')
                img.thumbnail((390,220))
                x,y=j*400,i*260
                sheet.paste(img,(x,y+35))
                draw.text((x+3,y+2),item['image_id']+' '+name,fill='white')
                draw.text((x+3,y+17),f'IoU50 {row["query_hits_iou50"]}/{row["query_targets"]}; {row["proposal_count"]} proposals',fill='white')
        file=f'{args.mode}-{start//4+1:02}.jpg'
        sheet.save(args.out/file,quality=92)
    (args.out/'index.json').write_text(json.dumps({f'{args.mode}-{k//4+1:02}.jpg':[r['image_id'] for r in items[k:k+4]] for k in range(0,len(items),4)},indent=2)+'\n')


if __name__=='__main__':main()
