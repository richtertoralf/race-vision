#!/usr/bin/env python3
"""Erster Machbarkeitstrainingsweg fuer BIB-Localization mit PekingU/rtdetr_v2_r18vd.

    python3 review/bib_train.py --sanity
    python3 review/bib_train.py --run-name feasibility_v1

Liest ausschliesslich ``review/bib_coco/{train,val}.json`` (und die Crop-Bilder
unter ``--image-root``). ``test.json`` wird hier nicht angefasst -- das ist
Sache von ``review/bib_eval.py``.

Konservativer erster Versuch (siehe Sitzungsvorgabe):

* vortrainiertes RT-DETRv2-R18 (``PekingU/rtdetr_v2_r18vd``)
* Backbone eingefroren (``requires_grad=False``); die ResNet-BatchNorms sind
  in dieser Modellimplementierung ohnehin strukturell als
  ``RTDetrV2FrozenBatchNorm2d`` fixiert, unabhaengig vom Trainingsmodus
* kleine/moderate Augmentierung: horizontales Flip + leichter Farb-Jitter;
  keine Crop-/Rotationsaugmentierung
* feste Seeds (Python, NumPy nicht verwendet, Torch)
* Modellauswahl anhand des Validation-Loss (guenstig zu berechnen, da ohnehin
  pro Epoche mitgeschrieben; zusaetzlich wird Val-Recall@IoU0.5 nur zur
  Beobachtung mitgeloggt, geht aber nicht in die Auswahl ein)
* volle Trainingskonfiguration wird nach ``<output>/config.json`` geschrieben
"""

from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path

import torch
from PIL import Image, ImageEnhance
from transformers import RTDetrImageProcessor, RTDetrV2ForObjectDetection

HERE = Path(__file__).resolve().parent
DEFAULT_COCO_DIR = HERE / "bib_coco"
DEFAULT_IMAGE_ROOT = Path(os.environ.get("RACE_VISION_DATA", Path.home() / "race-vision-data")) / "bib-dataset-v1"
DEFAULT_MODEL = "PekingU/rtdetr_v2_r18vd"
DEFAULT_RUNS_DIR = HERE / "bib_runs"

# COCO-Datensatz nutzt category_id=1 fuer "bib" (siehe bib_dataset.py). Das
# Modell wird mit num_labels=1 geladen, HF-intern also Label 0 fuer "bib".
COCO_CATEGORY_ID = 1
HF_LABEL = 0


def set_seed(seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)


def git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=HERE, text=True
        ).strip()
    except Exception:
        return "unknown"


class BibDetectionDataset(torch.utils.data.Dataset):
    """Liest ein COCO-Split-File und liefert (PIL-Bild, COCO-Annotation-Dict).

    Die eigentliche Modell-Preprocessing (Resize, Normalisierung,
    Box-Format-Konvertierung) passiert im ``collate_fn`` ueber den
    ``RTDetrImageProcessor`` -- Standardmuster fuer die HF-Detection-Modelle,
    weil der Processor Batches gemeinsam verarbeiten will.
    """

    def __init__(self, coco_path: Path, image_root: Path, augment: bool, seed: int):
        data = json.loads(coco_path.read_text(encoding="utf-8"))
        self.image_root = image_root
        self.images = data["images"]
        self.augment = augment
        self.rng = random.Random(seed)
        anns_by_img: dict[int, list[dict]] = {}
        for a in data["annotations"]:
            anns_by_img.setdefault(a["image_id"], []).append(a)
        self.anns_by_img = anns_by_img

    def __len__(self) -> int:
        return len(self.images)

    def __getitem__(self, idx: int):
        meta = self.images[idx]
        path = self.image_root / meta["file_name"]
        pil = Image.open(path).convert("RGB")
        anns = self.anns_by_img.get(meta["id"], [])
        boxes = [list(a["bbox"]) for a in anns]  # [x, y, w, h], absolute px

        if self.augment:
            pil, boxes = self._augment(pil, boxes)

        coco_anns = [
            {"bbox": b, "category_id": HF_LABEL, "area": b[2] * b[3], "iscrowd": 0}
            for b in boxes
        ]
        target = {"image_id": meta["id"], "annotations": coco_anns}
        return pil, target

    def _augment(self, pil: Image.Image, boxes: list[list[float]]):
        w, h = pil.size
        if self.rng.random() < 0.5:
            pil = pil.transpose(Image.FLIP_LEFT_RIGHT)
            boxes = [[w - (b[0] + b[2]), b[1], b[2], b[3]] for b in boxes]
        if self.rng.random() < 0.5:
            pil = ImageEnhance.Brightness(pil).enhance(self.rng.uniform(0.85, 1.15))
        if self.rng.random() < 0.5:
            pil = ImageEnhance.Contrast(pil).enhance(self.rng.uniform(0.85, 1.15))
        return pil, boxes


def make_collate_fn(processor: RTDetrImageProcessor):
    def collate_fn(batch):
        images = [b[0] for b in batch]
        targets = [b[1] for b in batch]
        enc = processor(images=images, annotations=targets, return_tensors="pt")
        return enc["pixel_values"], enc["labels"]

    return collate_fn


def iou_xyxy(a: list[float], b: list[float]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


@torch.no_grad()
def val_recall_at_iou(model, processor, dataset: BibDetectionDataset, device, score_threshold: float = 0.5) -> float:
    """Grobe Recall@IoU0.5-Beobachtung auf dem Val-Split, nur zum Mitloggen."""
    model.eval()
    total_gt = 0
    total_tp = 0
    for meta, anns in zip(dataset.images, [dataset.anns_by_img.get(m["id"], []) for m in dataset.images]):
        if not anns:
            continue
        pil = Image.open(dataset.image_root / meta["file_name"]).convert("RGB")
        enc = processor(images=[pil], return_tensors="pt").to(device)
        out = model(**enc)
        target_sizes = torch.tensor([pil.size[::-1]])
        results = processor.post_process_object_detection(
            out, threshold=score_threshold, target_sizes=target_sizes
        )[0]
        gt_boxes = [[a["bbox"][0], a["bbox"][1], a["bbox"][0] + a["bbox"][2], a["bbox"][1] + a["bbox"][3]] for a in anns]
        pred_boxes = results["boxes"].tolist()
        matched = set()
        tp = 0
        for gt in gt_boxes:
            best_iou, best_j = 0.0, -1
            for j, pb in enumerate(pred_boxes):
                if j in matched:
                    continue
                i = iou_xyxy(gt, pb)
                if i > best_iou:
                    best_iou, best_j = i, j
            if best_iou >= 0.5:
                matched.add(best_j)
                tp += 1
        total_gt += len(gt_boxes)
        total_tp += tp
    model.train()
    model.model.backbone.eval()
    return total_tp / total_gt if total_gt else 0.0


def run(args: argparse.Namespace) -> int:
    set_seed(args.seed)
    device = torch.device("cpu")

    run_dir = DEFAULT_RUNS_DIR / args.run_name
    run_dir.mkdir(parents=True, exist_ok=True)

    processor = RTDetrImageProcessor.from_pretrained(args.model_name)
    model = RTDetrV2ForObjectDetection.from_pretrained(
        args.model_name, num_labels=1, ignore_mismatched_sizes=True
    ).to(device)

    if args.freeze_backbone:
        for p in model.model.backbone.parameters():
            p.requires_grad = False

    train_ds = BibDetectionDataset(
        DEFAULT_COCO_DIR / "train.json", args.image_root, augment=True, seed=args.seed
    )
    val_ds = BibDetectionDataset(
        DEFAULT_COCO_DIR / "val.json", args.image_root, augment=False, seed=args.seed
    )

    if args.sanity:
        train_ds.images = train_ds.images[: args.sanity_n]
        val_ds.images = val_ds.images[: max(2, args.sanity_n // 2)]

    collate_fn = make_collate_fn(processor)
    train_loader = torch.utils.data.DataLoader(
        train_ds, batch_size=args.batch_size, shuffle=True, collate_fn=collate_fn,
        generator=torch.Generator().manual_seed(args.seed),
    )
    val_loader = torch.utils.data.DataLoader(
        val_ds, batch_size=args.batch_size, shuffle=False, collate_fn=collate_fn
    )

    trainable_params = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(trainable_params, lr=args.lr, weight_decay=args.weight_decay)

    config = {
        "model_name": args.model_name,
        "seed": args.seed,
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "lr": args.lr,
        "weight_decay": args.weight_decay,
        "freeze_backbone": args.freeze_backbone,
        "patience": args.patience,
        "sanity": args.sanity,
        "sanity_n": args.sanity_n if args.sanity else None,
        "augmentation": "horizontal_flip(p=0.5) + brightness_jitter(0.85-1.15,p=0.5) + contrast_jitter(0.85-1.15,p=0.5)",
        "image_size": dict(processor.size),
        "num_train_images": len(train_ds),
        "num_val_images": len(val_ds),
        "trainable_param_count": sum(p.numel() for p in trainable_params),
        "total_param_count": sum(p.numel() for p in model.parameters()),
        "git_commit": git_commit(),
        "coco_category_id": COCO_CATEGORY_ID,
        "hf_label": HF_LABEL,
        "device": "cpu",
        "torch_version": torch.__version__,
    }
    (run_dir / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(f"Konfiguration geschrieben: {run_dir / 'config.json'}", file=sys.stderr)
    print(json.dumps(config, indent=2), file=sys.stderr)

    model.train()
    model.model.backbone.eval()

    best_val_loss = float("inf")
    best_epoch = -1
    epochs_since_improve = 0
    history = []

    for epoch in range(args.epochs):
        t0 = time.time()
        train_losses = []
        for pixel_values, labels in train_loader:
            pixel_values = pixel_values.to(device)
            labels = [{k: v.to(device) for k, v in t.items()} for t in labels]
            optimizer.zero_grad()
            out = model(pixel_values=pixel_values, labels=labels)
            out.loss.backward()
            optimizer.step()
            train_losses.append(out.loss.item())

        model.eval()
        val_losses = []
        with torch.no_grad():
            for pixel_values, labels in val_loader:
                pixel_values = pixel_values.to(device)
                labels = [{k: v.to(device) for k, v in t.items()} for t in labels]
                out = model(pixel_values=pixel_values, labels=labels)
                val_losses.append(out.loss.item())
        model.train()
        model.model.backbone.eval()

        train_loss = sum(train_losses) / len(train_losses)
        val_loss = sum(val_losses) / len(val_losses)
        recall = val_recall_at_iou(model, processor, val_ds, device) if not args.skip_val_recall else None
        dt = time.time() - t0

        row = {
            "epoch": epoch,
            "train_loss": train_loss,
            "val_loss": val_loss,
            "val_recall_at_iou0.5": recall,
            "seconds": dt,
        }
        history.append(row)
        print(
            f"epoch {epoch:3d}  train_loss={train_loss:.3f}  val_loss={val_loss:.3f}  "
            f"val_recall@0.5={recall}  ({dt:.1f}s)",
            file=sys.stderr,
        )
        (run_dir / "history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")

        if val_loss < best_val_loss:
            best_val_loss = val_loss
            best_epoch = epoch
            epochs_since_improve = 0
            best_dir = run_dir / "best"
            model.save_pretrained(best_dir)
            processor.save_pretrained(best_dir)
            (run_dir / "best_epoch.json").write_text(
                json.dumps({"epoch": epoch, "val_loss": val_loss, "val_recall_at_iou0.5": recall}, indent=2),
                encoding="utf-8",
            )
            print(f"  -> neues bestes Modell gespeichert ({best_dir})", file=sys.stderr)
        else:
            epochs_since_improve += 1
            if epochs_since_improve >= args.patience:
                print(f"Kein Fortschritt seit {args.patience} Epochen, breche ab (best epoch {best_epoch}).", file=sys.stderr)
                break

    print(f"Fertig. Bestes Modell: Epoche {best_epoch}, val_loss={best_val_loss:.3f}", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--image-root", type=Path, default=DEFAULT_IMAGE_ROOT)
    p.add_argument("--model-name", default=DEFAULT_MODEL)
    p.add_argument("--run-name", default="feasibility_v1")
    p.add_argument("--epochs", type=int, default=40)
    p.add_argument("--batch-size", type=int, default=4)
    p.add_argument("--lr", type=float, default=1e-4)
    p.add_argument("--weight-decay", type=float, default=1e-4)
    p.add_argument("--patience", type=int, default=8)
    p.add_argument("--seed", type=int, default=20260921)
    p.add_argument("--freeze-backbone", dest="freeze_backbone", action="store_true", default=True)
    p.add_argument("--no-freeze-backbone", dest="freeze_backbone", action="store_false")
    p.add_argument("--skip-val-recall", action="store_true", help="ueberspringt die (langsamere) Val-Recall-Beobachtung pro Epoche")
    p.add_argument("--sanity", action="store_true", help="sehr kurzer technischer Lauf auf einer Mini-Teilmenge")
    p.add_argument("--sanity-n", type=int, default=6)
    return p


if __name__ == "__main__":
    raise SystemExit(run(build_parser().parse_args()))
