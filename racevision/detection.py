"""Personenerkennung mit RT-DETRv2.

Verwendet wird die Implementierung aus ``transformers`` (Apache-2.0) mit den
vom Original-Autorenteam veroeffentlichten Gewichten (ebenfalls Apache-2.0).
Einzelheiten und Quellen stehen in ``THIRD_PARTY.md``.

Ausgewertet wird ausschliesslich die COCO-Klasse ``person``. race-vision
behauptet damit nicht, dass eine erkannte Person ein Sportler ist -- es ist
eine Person im Bild, mehr nicht.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np
import torch

# Klassenname wie im Modell. Bewusst nicht 'athlete' oder 'sportler': in dieser
# Entwicklungsstufe wird nur eine Person erkannt, keine Rolle zugewiesen.
PERSON_CLASS = "person"

DEFAULT_MODEL = "PekingU/rtdetr_v2_r18vd"
# The Hugging Face revision all measurements and tests used (THIRD_PARTY.md). Pinned so that a
# new installation loads the same weights instead of whatever "main" points to at install time.
DEFAULT_REVISION = "5650961749fa93567c0d46fc7f43ea4f9e914107"


@dataclass(frozen=True)
class Detection:
    """Eine einzelne Erkennung in einem Bild."""

    bbox: np.ndarray  # (4,) float32: x1, y1, x2, y2 in Pixeln
    confidence: float
    cls: str = PERSON_CLASS

    @property
    def area(self) -> float:
        x1, y1, x2, y2 = self.bbox
        return float(max(0.0, x2 - x1) * max(0.0, y2 - y1))


class PersonDetector:
    """RT-DETRv2 als reiner Personendetektor.

    Die Vorverarbeitung ist bewusst ausgeschrieben statt ueber den
    ImageProcessor gefuehrt: RT-DETR skaliert lediglich auf eine feste
    Kantenlaenge und teilt durch 255. Das laesst sich fuer einen ganzen Stapel
    Bilder in einem Rutsch auf dem Tensor erledigen.
    """

    def __init__(
        self,
        model_id: str = DEFAULT_MODEL,
        confidence: float = 0.25,
        device: str = "cpu",
        input_size: int = 640,
        threads: int | None = None,
    ) -> None:
        from transformers import RTDetrV2ForObjectDetection

        if threads:
            torch.set_num_threads(int(threads))

        self.model_id = model_id
        self.confidence = float(confidence)
        self.device = torch.device(device)
        self.input_size = int(input_size)

        # Only the default model has a known, tested revision; another model id loads its "main".
        revision = DEFAULT_REVISION if model_id == DEFAULT_MODEL else None
        self.model = RTDetrV2ForObjectDetection.from_pretrained(model_id, revision=revision)
        self.revision = revision
        self.model.eval()
        self.model.to(self.device)

        id2label = self.model.config.id2label
        person_ids = [int(i) for i, name in id2label.items() if str(name).lower() == PERSON_CLASS]
        if not person_ids:
            raise ValueError(f"Modell '{model_id}' kennt keine Klasse '{PERSON_CLASS}'.")
        self.person_label = person_ids[0]

    # -- Vor- und Nachverarbeitung -------------------------------------------

    def _preprocess(self, images: Sequence[np.ndarray]) -> torch.Tensor:
        batch = np.stack(images)  # (B, H, W, 3) uint8
        tensor = torch.from_numpy(batch).to(self.device)
        tensor = tensor.permute(0, 3, 1, 2).float().div_(255.0)
        tensor = torch.nn.functional.interpolate(
            tensor,
            size=(self.input_size, self.input_size),
            mode="bilinear",
            align_corners=False,
        )
        return tensor

    def _postprocess(
        self, logits: torch.Tensor, boxes: torch.Tensor, width: int, height: int
    ) -> list[list[Detection]]:
        # RT-DETR wird mit Sigmoid-Focal-Loss trainiert: die Klassen sind
        # unabhaengig, nicht ueber ein Softmax gekoppelt.
        scores = logits.sigmoid()[..., self.person_label]  # (B, Q)
        keep = scores >= self.confidence

        # Boxen kommen als (cx, cy, w, h), normiert auf [0, 1].
        cx, cy, bw, bh = boxes.unbind(-1)
        x1 = (cx - bw / 2) * width
        y1 = (cy - bh / 2) * height
        x2 = (cx + bw / 2) * width
        y2 = (cy + bh / 2) * height
        corners = torch.stack((x1, y1, x2, y2), dim=-1)
        corners[..., 0::2].clamp_(0, width)
        corners[..., 1::2].clamp_(0, height)

        results: list[list[Detection]] = []
        for i in range(scores.shape[0]):
            sel = keep[i]
            frame_boxes = corners[i][sel].cpu().numpy().astype(np.float32)
            frame_scores = scores[i][sel].cpu().numpy()
            results.append(
                [
                    Detection(bbox=box, confidence=float(score))
                    for box, score in zip(frame_boxes, frame_scores)
                ]
            )
        return results

    # -- Oeffentliche Schnittstelle -------------------------------------------

    @torch.inference_mode()
    def detect_batch(self, images: Sequence[np.ndarray]) -> list[list[Detection]]:
        """Erkennt Personen in mehreren Bildern gleicher Groesse."""
        if not images:
            return []
        height, width = images[0].shape[:2]
        pixel_values = self._preprocess(images)
        outputs = self.model(pixel_values=pixel_values)
        return self._postprocess(outputs.logits, outputs.pred_boxes, width, height)

    def detect(self, image: np.ndarray) -> list[Detection]:
        """Erkennt Personen in einem einzelnen Bild."""
        return self.detect_batch([image])[0]


def batched(items: Iterable, size: int):
    """Gruppiert einen Iterator in Listen fester Laenge."""
    chunk: list = []
    for item in items:
        chunk.append(item)
        if len(chunk) >= size:
            yield chunk
            chunk = []
    if chunk:
        yield chunk
