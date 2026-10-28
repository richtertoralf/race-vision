"""Opt-in component smoke check using existing cached models and synthetic pixels.

This is not a field-video comparison or a recognition-quality benchmark.
"""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from racevision.context import FrameContext, SourceContext
from racevision.bib_evidence import BibQuery
from racevision.live import build_extractor, default_tracking, version_info


def main():
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    image=Image.new('RGB',(320,240),'white')
    font_path='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    font=ImageFont.truetype(font_path,60)
    ImageDraw.Draw(image).text((70,80),'507',font=font,fill='black')
    image.save(args.output/'synthetic.png');pixels=np.asarray(image)
    t=time.monotonic();detector,_=default_tracking('cpu',6);extractor=build_extractor('doctr')
    load_s=time.monotonic()-t;t=time.monotonic();detections=detector.detect_batch([pixels]);detection_s=time.monotonic()-t
    context=FrameContext(SourceContext('synthetic','component-smoke'),0,0,0,320,240,'source_pts')
    query=BibQuery(context,1,(0,0,320,240),(0,0,320,240),pixels)
    t=time.monotonic();attempt,=extractor.extract([query]);ocr_s=time.monotonic()-t
    result={'scope':'synthetic component smoke only; no field accuracy or end-to-end person correctness',
            'version':version_info(),'python':platform.python_version(),'threads':6,
            'detector_model':detector.model_id,'detector_revision':detector.revision,
            'font_sha256':hashlib.sha256(Path(font_path).read_bytes()).hexdigest(),
            'synthetic_sha256':hashlib.sha256((args.output/'synthetic.png').read_bytes()).hexdigest(),
            'load_s':load_s,'detection_s':detection_s,'ocr_s':ocr_s,
            'detected_people':len(detections[0]),'attempt':attempt.to_dict()}
    (args.output/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'detections':len(detections[0]),'ocr_evidence':len(attempt.evidence),'detection_s':detection_s,'ocr_s':ocr_s}))


if __name__=='__main__':main()
