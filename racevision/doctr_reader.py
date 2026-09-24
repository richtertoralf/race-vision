"""docTR text spotting as a ``BibExtractor`` -- the experimental reader of Live Pipeline v1.

docs/BIB_EVIDENCE.md, docs/LIVE.md. docTR is an optional dependency
(``requirements-ocr.txt``); it is imported only when this reader is built.
Returns every word docTR reads in the query region as ``BibEvidence``
claiming ``text`` with one hypothesis: docTR claims text, not a start number.
Filtering and attribution are later stages. Measured quality and cost:
docs/OCR_PROBE_V1.md, docs/E2E_CROSSLAUF_V1.md.
"""

from __future__ import annotations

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
