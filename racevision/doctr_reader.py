"""docTR text spotting as a ``BibExtractor`` -- the Field Baseline reader and its shared adapter.

docs/BIB_EVIDENCE.md, docs/LIVE.md. docTR is an optional dependency
(``requirements-ocr.txt``); it is imported only when this reader is built.
Returns every word docTR reads in the query region as ``BibEvidence``
claiming ``text`` with one hypothesis: docTR claims text, not a start number.
Filtering and attribution are later stages. Measured quality and cost:
docs/FIELD_BASELINE_0_1_3.md; historical probes in docs/OCR_PROBE_V1.md.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Sequence

from .bib_evidence import BibAttempt, BibEvidence, BibQuery, Producer, TextHypothesis, crop_to_frame

NAME = "doctr_spotter"
VERSION = "1"


class DoctrSpotter:
    def __init__(self, detector: str = "db_resnet50", recognizer: str = "parseq") -> None:
        import doctr
        from doctr.models import ocr_predictor

        self.model = ocr_predictor(det_arch=detector, reco_arch=recognizer, pretrained=True)
        self.producer = Producer(name=NAME, version=VERSION, model=f"doctr {doctr.__version__} {detector}+{recognizer}",
                                 settings={"detector": detector, "recognizer": recognizer})

    def extract(self, queries: Sequence[BibQuery]) -> list[BibAttempt]:
        attempts = []
        for query in queries:
            height, width = query.pixels.shape[:2]
            evidence = []
            for block in self.model([query.pixels]).pages[0].blocks:
                for line in block.lines:
                    for word in line.words:
                        (x1, y1), (x2, y2) = word.geometry
                        box = (x1 * width, y1 * height, x2 * width, y2 * height)
                        if box[2] <= box[0] or box[3] <= box[1]:
                            continue
                        evidence.append(BibEvidence(
                            region=crop_to_frame(box, query.crop_bbox), region_score=None, claim="text",
                            hypotheses=(TextHypothesis(word.value, float(word.confidence)),)))
            attempts.append(BibAttempt(query.frame, query.track_id, query.person_bbox, query.crop_bbox,
                                       self.producer, tuple(evidence)))
        return attempts


def torso_query(query: BibQuery) -> BibQuery:
    """The measured V7 torso crop, retaining full-frame coordinates."""
    x1, y1, x2, y2 = query.person_bbox
    cx, cy, _, _ = query.crop_bbox
    height, width = query.pixels.shape[:2]
    a = int(max(0, x1 + .05 * (x2 - x1) - cx))
    b = int(max(0, y1 + .15 * (y2 - y1) - cy))
    c = int(min(width, x1 + .95 * (x2 - x1) - cx))
    d = int(min(height, y1 + .85 * (y2 - y1) - cy))
    if c <= a or d <= b:
        raise ValueError("empty torso crop")
    return BibQuery(query.frame, query.track_id, query.person_bbox,
                    (cx + a, cy + b, cx + c, cy + d), query.pixels[b:d, a:c].copy())


class FastDoctrSpotter(DoctrSpotter):
    """V7 MobileNet@384 + PARSeq on the torso; no evidence filtering here."""

    def __init__(self) -> None:
        super().__init__(detector="db_mobilenet_v3_large", recognizer="parseq")
        self.model.det_predictor.pre_processor.resize.output_size = (384, 384)
        self.model.det_predictor.pre_processor.resize.size = (384, 384)
        self.producer = replace(self.producer, name="doctr_v7", version="field_v1",
                                settings={"detector": "db_mobilenet_v3_large", "size": 384,
                                          "recognizer": "parseq", "torso_x": [.05, .95],
                                          "torso_y": [.15, .85]})

    def extract(self, queries: Sequence[BibQuery]) -> list[BibAttempt]:
        return super().extract([torso_query(query) for query in queries])
