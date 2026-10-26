"""Second-round combination: preserve raw OCR, attach number-specific object support."""

from dataclasses import replace
from racevision.bib_evidence import Producer
from review.linda_combined_components import CombinedExtractor
from review.linda_surface_probe import coverage


class SoftGateExtractor(CombinedExtractor):
    def __init__(self,weights):
        super().__init__('runner_gate_v3',weights)
        self.producer=Producer('offline_runner_softgate','1',settings={
            'runner_score':.25,'text_coverage':.5,'raw_unmatched':'retained as provisional text',
            'same_ocr':'db_mobilenet_v3_large@384+parseq'})

    def extract(self,queries):
        output=[]
        for query in queries:
            proposals=[p for p in self.runner.predict(query.pixels) if p['score']>=.25][:3]
            x,y=query.crop_bbox[:2]
            boxes=[[b['box'][0]+x,b['box'][1]+y,b['box'][2]+x,b['box'][3]+y] for b in proposals]
            attempt,=self.reader.extract([query])
            evidence=tuple(replace(e,claim='bib') if e.region is not None and
                any(coverage(e.region,b)>=.5 for b in boxes) else e for e in attempt.evidence)
            output.append(replace(attempt,evidence=evidence,producer=self.producer))
        return output
