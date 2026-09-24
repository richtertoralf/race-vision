"""docTR text spotting as a ``BibExtractor`` -- experiment only (docs/BIB_EVIDENCE.md).

Needs an environment with python-doctr (docs/OCR_PROBE_V1.md); docTR is not a
Race-Vision dependency. Returns every word docTR reads in the query region as
``BibEvidence`` claiming ``text`` with one hypothesis: docTR claims text, not a
start number. Filtering and attribution are later stages.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from racevision.bib_evidence import BibAttempt, BibEvidence, BibQuery, Producer, TextHypothesis, crop_to_frame  # noqa: E402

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
