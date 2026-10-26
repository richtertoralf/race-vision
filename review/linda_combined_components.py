"""Offline-only combinations; production readers, owners and v3 remain untouched."""

from dataclasses import replace
import math

from racevision.bib_attribution import AMBIGUOUS,TorsoAttributor
from racevision.bib_evidence import BibAttempt,BibQuery,Producer
from racevision.bib_track import Aggregation,PLAUSIBLE,UNRESOLVED,number_of
from racevision.doctr_reader import DoctrSpotter,FastDoctrSpotter
from review.linda_pr50_rules import Aggregation as SavedAggregation,ExactAggregation


class ExactScores(ExactAggregation):
    @property
    def producer(self):
        return Producer('track_evidence','combined-exact-scores-experimental',settings={
            'min_score':self.min_score,'min_frames':self.min_frames,'margin':self.margin,
            'support':'max_exact_score_per_media_frame','substring_frame_advantage':0})

    def _plausible(self,leader,full):
        return SavedAggregation._plausible(self,leader,full)


class AnchoredExact(ExactScores):
    @property
    def producer(self):
        return replace(super().producer,version='combined-anchored-exact-experimental',
            settings={**super().producer.settings,'required_object_anchors_per_number':1})

    def __init__(self,anchors):
        super().__init__()
        object.__setattr__(self,'anchors',anchors)

    def state(self,track_id,readings,attempts,as_of):
        state=super().state(track_id,readings,attempts,as_of)
        if state.status==PLAUSIBLE and not any(k<=as_of for k in self.anchors.get((track_id,state.leader),())):
            state=replace(state,status=UNRESOLVED)
        return state


class UniqueAttributor(TorsoAttributor):
    def __init__(self,anchors=None):
        super().__init__(history_s=120)
        self.anchors=anchors

    def assign(self,attempt,persons):
        assignments=super().assign(attempt,persons)
        output=[]
        for a,e in zip(assignments,attempt.evidence):
            if a.track_id is not None and len(a.candidates)!=1:
                a=replace(a,track_id=None,reason=AMBIGUOUS)
            if self.anchors is not None and a.track_id is not None and e.claim=='bib':
                known=attempt.known_at if attempt.known_at is not None else attempt.frame.timestamp
                for h in e.hypotheses:
                    n=number_of(h.text)
                    if n is not None and h.score>=.5:self.anchors.setdefault((a.track_id,n),[]).append(known)
            output.append(a)
        return output


def aggregation_and_owner(variant):
    anchors={}
    aggregation=AnchoredExact(anchors) if 'anchored' in variant else ExactScores() if 'exact' in variant else Aggregation()
    owner=UniqueAttributor(anchors if 'anchored' in variant else None) if 'unique' in variant else TorsoAttributor(history_s=120)
    return aggregation,owner


class CombinedExtractor:
    def __init__(self,variant,runner_weights=None):
        self.variant=variant
        self.reader=FastDoctrSpotter()
        self.runner=None
        if variant!='baseline_v3':
            import cv2
            cv2.setNumThreads(6)
            from review.linda_detector_compare import RunnerOnnx
            self.runner=RunnerOnnx(runner_weights)
        self.producer=Producer('offline_'+variant,'1',settings={'runner_score':.25,'runner_max_boxes':3,
            'bib_padding':.1,'same_ocr':'db_mobilenet_v3_large@384+parseq','fallback':'only when no proposed bib'})

    def extract(self,queries):
        output=[]
        for query in queries:
            if self.variant=='baseline_v3':
                output.extend(self.reader.extract([query]));continue
            predictions=[p for p in self.runner.predict(query.pixels) if p['score']>=.25][:3]
            if self.variant=='runner_gate_v3':
                from review.linda_surface_probe import coverage
                attempt,=self.reader.extract([query]);cx,cy=query.crop_bbox[:2]
                global_boxes=[[p['box'][0]+cx,p['box'][1]+cy,p['box'][2]+cx,p['box'][3]+cy] for p in predictions]
                evidence=tuple(e for e in attempt.evidence if e.region is not None and
                               any(coverage(e.region,b)>=.5 for b in global_boxes))
                output.append(replace(attempt,producer=self.producer,evidence=evidence));continue
            evidence=[]
            for p in predictions:
                b=p['box'];px=max(2,.1*(b[2]-b[0]));py=max(2,.1*(b[3]-b[1]))
                h,w=query.pixels.shape[:2]
                x1,y1=max(0,math.floor(b[0]-px)),max(0,math.floor(b[1]-py))
                x2,y2=min(w,math.ceil(b[2]+px)),min(h,math.ceil(b[3]+py))
                if x2<=x1 or y2<=y1:continue
                cx,cy=query.crop_bbox[:2]
                cut=BibQuery(query.frame,query.track_id,query.person_bbox,(cx+x1,cy+y1,cx+x2,cy+y2),query.pixels[y1:y2,x1:x2].copy())
                attempt,=DoctrSpotter.extract(self.reader,[cut])
                evidence.extend(replace(e,claim='bib',region_score=p['score']) for e in attempt.evidence)
            if not predictions and 'fallback' in self.variant:
                attempt,=self.reader.extract([query]);evidence.extend(attempt.evidence)
            output.append(BibAttempt(query.frame,query.track_id,query.person_bbox,query.crop_bbox,
                self.producer,tuple(evidence)))
        return output
