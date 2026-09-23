"""RT-DETRv2 BIB localizer (e.g. feasibility_v1) as a ``BibExtractor``.

Finds start number regions and returns them as ``BibEvidence`` claiming
``bib`` without readings. Training lives in review/bib_train.py, evaluation in
review/holdout_bib_eval.py; both treat this module as the runtime path.
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from .bib_evidence import BibAttempt, BibEvidence, BibQuery, Producer, crop_to_frame, file_sha256

NAME = "rtdetr_bib_localizer"
# Bump when the adapter's behaviour changes (pre-/post-processing, box handling).
VERSION = "1"


class RtDetrBibLocalizer:
    """One image at a time, the checkpoint's own processor, boxes above ``min_score``."""

    def __init__(self, checkpoint: str | Path, min_score: float = 0.10, device: str = "cpu") -> None:
        import torch
        from transformers import RTDetrImageProcessor, RTDetrV2ForObjectDetection

        self._torch = torch
        checkpoint = Path(checkpoint)
        self.processor = RTDetrImageProcessor.from_pretrained(checkpoint)
        self.model = RTDetrV2ForObjectDetection.from_pretrained(checkpoint).to(device).eval()
        self.device = torch.device(device)
        self.min_score = float(min_score)
        self.producer = Producer(
            name=NAME, version=VERSION, model=str(checkpoint),
            weights_sha256=file_sha256(checkpoint / "model.safetensors"),
            settings={"min_score": self.min_score, "input_size": dict(self.processor.size)},
        )

    def extract(self, queries: Sequence[BibQuery]) -> list[BibAttempt]:
        torch = self._torch
        attempts = []
        with torch.no_grad():
            for query in queries:
                height, width = query.pixels.shape[:2]
                inputs = self.processor(images=[query.pixels], return_tensors="pt").to(self.device)
                result = self.processor.post_process_object_detection(
                    self.model(**inputs), threshold=self.min_score, target_sizes=torch.tensor([[height, width]]),
                )[0]
                found = sorted(zip(result["scores"].tolist(), result["boxes"].tolist()), key=lambda p: -p[0])
                attempts.append(BibAttempt(
                    frame=query.frame, track_id=query.track_id, person_bbox=query.person_bbox,
                    crop_bbox=query.crop_bbox, producer=self.producer,
                    evidence=tuple(BibEvidence(region=crop_to_frame(box, query.crop_bbox), region_score=score)
                                   for score, box in found if box[2] > box[0] and box[3] > box[1]),
                ))
        return attempts
