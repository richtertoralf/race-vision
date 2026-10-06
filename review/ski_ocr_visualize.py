"""Render saved OCR boxes for inspection without changing recognition or labels."""
import argparse,json,re
from pathlib import Path
from PIL import Image,ImageDraw


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--served',type=Path,required=True)
    args=parser.parse_args();source=args.root/'raw_ocr_review/ski_raw_20261006_01/served_data'
    items={x['id']:x for x in json.loads((source/'data.json').read_text())['items']}
    regions=json.loads((args.root/'offline_ocr_region_selection_01/results.json').read_text());chosen={(x['size'],x['id']):x for x in regions['results']}
    raw=[json.loads(l) for l in (args.root/'offline_ocr_384_640_01/raw.jsonl').read_text().splitlines()]
    dest=args.served/'regions';dest.mkdir(exist_ok=False);cases={}
    for row in raw:
        item=items[row['id']];selected=chosen[row['size'],row['id']];im=Image.open(source/item['crop_image']).convert('RGB');w,h=im.size
        # Display magnification only; saved coordinates refer to the native crop.
        scale=3;im=im.resize((w*scale,h*scale));draw=ImageDraw.Draw(im)
        target=selected['chosen_region']
        for word in row['retained_words']:
            (a,b),(c,d)=word['geometry'];box=(a*w*scale,b*h*scale,c*w*scale,d*h*scale)
            picked=target is not None and word['geometry']==target['geometry'] and word['text']==target['text']
            color='#ffb000' if picked else '#00cfff' if re.fullmatch(r'\d{1,5}',word['text'].strip()) else '#a0a0a0'
            draw.rectangle(box,outline=color,width=3)
        filename=f"{row['id']}_{row['size']}.png";im.save(dest/filename)
        entry=cases.setdefault(row['id'],{'id':row['id'],'media_time':item['media_time'],'person_image':item['person_image']})
        entry[str(row['size'])]={'image':'regions/'+filename,'selected_number':selected['after_number'],'words':row['retained_words']}
    (dest/'comparison.json').write_text(json.dumps({'schema':1,'scope':'Offline replay on reconstructed same-frame JPEG; colors do not indicate correctness','cases':list(cases.values())},ensure_ascii=False,indent=2)+'\n')
    print(f'Rendered {len(raw)} overlays')


if __name__=='__main__':main()
