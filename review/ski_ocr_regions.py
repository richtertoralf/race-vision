"""Evaluate a preregistered geometric selector on saved OCR text regions only."""
import json,re,sys
from pathlib import Path


def main():
    root=Path(sys.argv[1]);out=root/'offline_ocr_region_selection_01';out.mkdir(exist_ok=False)
    dataset=json.loads((root/'raw_ocr_review/ski_raw_20261006_01/served_data/data.json').read_text());items={x['id']:x for x in dataset['items']}
    reviews={x['id']:x for x in json.loads((root/'raw_ocr_review/ski_raw_20261006_01/operator_reviews.json').read_text())['reviews']}
    rows=[json.loads(l) for l in (root/'offline_ocr_384_640_01/raw.jsonl').read_text().splitlines()];results=[];summary={}
    for row in rows:
        item=items[row['id']];truth=reviews[row['id']];box=item['attempt']['person_bbox'];x,y,_,_=item['attempt']['crop_bbox'];w,h=box[2]-box[0],box[3]-box[1];cw,ch=image_size(item,root)
        eligible=[]
        for word in row['retained_words']:
            if not re.fullmatch(r'\d{1,5}',word['text'].strip()) or word['score']<.5:continue
            (a,b),(c,d)=word['geometry'];a,c=x+a*cw,x+c*cw;b,d=y+b*ch,y+d*ch
            rw,rh=(c-a)/w,(d-b)/h;cx,cy=((a+c)/2-box[0])/w,((b+d)/2-box[1])/h
            if .2<=rw<=.95 and .025<=rh<=.25 and .05<=cx<=.95 and .15<=cy<=.65:eligible.append({**word,'relative_height':rh,'relative_width':rw,'full_frame_region':[a,b,c,d]})
        chosen=max(eligible,key=lambda e:(e['relative_height'],e['score']),default=None)
        before=[q['text'].strip() for q in row['retained_words'] if re.fullmatch(r'\d{1,5}',q['text'].strip()) and q['score']>=.5];after=chosen['text'].strip() if chosen else None
        results.append({'id':row['id'],'size':row['size'],'chosen_region':chosen,'before_numbers':before,'after_number':after,'readable':truth['visibility']=='readable','non_athlete':truth['note']=='kein Sportler','exact_before':truth['visibility']=='readable' and truth['visible_bib'] in before,'exact_after':truth['visibility']=='readable' and truth['visible_bib']==after})
    for size in (384,640):
        r=[x for x in results if x['size']==size];summary[str(size)]={'correct_before':sum(x['exact_before'] for x in r),'correct_after':sum(x['exact_after'] for x in r),'correct_lost':sum(x['exact_before'] and not x['exact_after'] for x in r),'non_athlete_digits_before':sum(x['non_athlete'] and bool(x['before_numbers']) for x in r),'non_athlete_digits_after':sum(x['non_athlete'] and x['after_number'] is not None for x in r),'readable_wrong_selected':sum(x['readable'] and x['after_number'] is not None and not x['exact_after'] for x in r)}
    (out/'results.json').write_text(json.dumps({'scope':'Text-region geometry only; not BIB detection, not live and not track evaluation','summary':summary,'results':results},indent=2)+'\n');print(json.dumps(summary))


def image_size(item,root):
    from PIL import Image
    with Image.open(root/'raw_ocr_review/ski_raw_20261006_01/served_data'/item['crop_image']) as image:return image.size


if __name__=='__main__':main()
