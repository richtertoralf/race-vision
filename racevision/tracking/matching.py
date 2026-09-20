"""Zuordnung zwischen vorhergesagten Tracks und neuen Erkennungen."""

from __future__ import annotations

import numpy as np
from scipy.optimize import linear_sum_assignment


def ious(boxes_a: np.ndarray, boxes_b: np.ndarray) -> np.ndarray:
    """Paarweise Ueberlappung (IoU) zweier Mengen von Boxen (x1, y1, x2, y2)."""
    if len(boxes_a) == 0 or len(boxes_b) == 0:
        return np.zeros((len(boxes_a), len(boxes_b)), dtype=np.float32)

    a = np.asarray(boxes_a, dtype=np.float32)[:, None, :]
    b = np.asarray(boxes_b, dtype=np.float32)[None, :, :]

    inter_x1 = np.maximum(a[..., 0], b[..., 0])
    inter_y1 = np.maximum(a[..., 1], b[..., 1])
    inter_x2 = np.minimum(a[..., 2], b[..., 2])
    inter_y2 = np.minimum(a[..., 3], b[..., 3])

    inter = np.clip(inter_x2 - inter_x1, 0, None) * np.clip(inter_y2 - inter_y1, 0, None)
    area_a = np.clip(a[..., 2] - a[..., 0], 0, None) * np.clip(a[..., 3] - a[..., 1], 0, None)
    area_b = np.clip(b[..., 2] - b[..., 0], 0, None) * np.clip(b[..., 3] - b[..., 1], 0, None)

    union = area_a + area_b - inter
    with np.errstate(divide="ignore", invalid="ignore"):
        result = np.where(union > 0, inter / union, 0.0)
    return result.astype(np.float32)


def iou_distance(tracks, detections) -> np.ndarray:
    """Kostenmatrix ``1 - IoU`` zwischen Tracks und Erkennungen."""
    track_boxes = np.array([t.tlbr for t in tracks], dtype=np.float32).reshape(-1, 4)
    det_boxes = np.array([d.tlbr for d in detections], dtype=np.float32).reshape(-1, 4)
    return 1.0 - ious(track_boxes, det_boxes)


def linear_assignment(cost_matrix: np.ndarray, threshold: float):
    """Optimale Zuordnung, wobei zu teure Paare verworfen werden.

    Liefert ``(matches, unmatched_a, unmatched_b)``.
    """
    if cost_matrix.size == 0:
        return (
            np.empty((0, 2), dtype=int),
            tuple(range(cost_matrix.shape[0])),
            tuple(range(cost_matrix.shape[1])),
        )

    rows, cols = linear_sum_assignment(cost_matrix)
    matches = [
        (r, c) for r, c in zip(rows, cols) if cost_matrix[r, c] <= threshold
    ]
    matched_rows = {r for r, _ in matches}
    matched_cols = {c for _, c in matches}

    unmatched_a = tuple(i for i in range(cost_matrix.shape[0]) if i not in matched_rows)
    unmatched_b = tuple(j for j in range(cost_matrix.shape[1]) if j not in matched_cols)
    return np.asarray(matches, dtype=int).reshape(-1, 2), unmatched_a, unmatched_b
