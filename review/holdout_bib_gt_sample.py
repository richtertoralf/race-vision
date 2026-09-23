#!/usr/bin/env python3
"""Draw the holdout BIB ground-truth annotation set (holdout-v1-bibs).

    .venv/bin/python review/holdout_bib_gt_sample.py

Model independent by design: no localizer output is read, so the set is not
conditioned on feasibility_v1 and stays usable for comparing future models.
Population: every holdout_v1 track that has at least one frame passing the
unchanged M3 frame rule (strata reference / role_blocked / lifecycle_blocked)
or at least one 10-18 % frame under the same rule without size floor
(stratum small_only). Dev/test split by time-disjoint segment groups, fixed
in SPLIT_DEV below (docs/BIB_EVALUATION.md).

Per sampled track (seeded, one RNG per track):

* geometry strata: one random frame >= 18 % (layer A) and, if the track has
  one, one random 10-18 % frame (layer B), otherwise a second A frame at
  least MIN_GAP seconds away,
* small_only: two random 10-18 % frames at least MIN_GAP apart.

Writes review/annotation_sets/holdout_v1_bibs/worklist.json (schema requiring
box owner and target readability) and the unscaled M3-geometry crops under
crops/. Refuses to run if human annotations exist.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO_ROOT))

import holdout_review as hr  # noqa: E402
from holdout_review_sample import (  # noqa: E402
    code_state, load_observations, load_scene, rel, run_config, sha256, tool_versions, usable,
)
from temporal_bib_run import extract  # noqa: E402

SET_NAME = "holdout_v1_bibs"
LOW_BAND = (0.10, 0.18)
MIN_GAP = 0.5
# Time-disjoint segment groups used for development; every other segment is test.
SPLIT_DEV = {
    "erdmannsdorf": {"active2", "active3"},
    "rollski_oederan_kontrollpunkt": {"maenner_a", "maenner_b"},
}
TRACKS_PER_CELL = {
    "test": {"reference": 24, "role_blocked": 24, "lifecycle_blocked": 6, "small_only": 16},
    "dev": {"reference": 12, "role_blocked": 12, "lifecycle_blocked": 4, "small_only": 10},
}
DESCRIPTION = (
    "Jede sichtbare BIB einzeichnen (auch teilweise sichtbare, auch die anderer Personen). "
    "Je Box angeben: Zielperson (Person in der gestrichelten Box) oder andere Person; "
    "bei der Zielperson zusätzlich lesbar oder nicht lesbar. Keine BIB zu sehen: 'kein BIB sichtbar'. "
    "Umfasst die gestrichelte Box nicht im Wesentlichen eine Person: 'Personenbox fehlerhaft'."
)


def split_of(source: str, segment: str) -> str:
    return "dev" if segment in SPLIT_DEV.get(source, set()) else "test"


def layers(observations: list[dict], width: int, height: int, cfg) -> tuple[list[dict], list[dict]]:
    """Frames passing the M3 rule (A) and 10-18 % frames under the same rule (B)."""
    low_cfg = replace(cfg, min_height_ratio=LOW_BAND[0], min_height_px=0.0)
    layer_a, layer_b = [], []
    for obs in sorted(observations, key=lambda o: o["timestamp"]):
        ratio = (obs["bbox"][3] - obs["bbox"][1]) / height
        if usable(obs, width, height, cfg):
            layer_a.append(obs)
        elif ratio < LOW_BAND[1] and usable(obs, width, height, low_cfg):
            layer_b.append(obs)
    return layer_a, layer_b


def pick_frames(layer_a: list[dict], layer_b: list[dict], stratum: str, rng: random.Random) -> list[tuple[str, dict]]:
    """Two frames per track, chosen at random (never by model output)."""
    def far_from(pool: list[dict], chosen: dict) -> list[dict]:
        return [o for o in pool if abs(o["timestamp"] - chosen["timestamp"]) >= MIN_GAP]

    if stratum == "small_only":
        if not layer_b:
            return []
        first = rng.choice(layer_b)
        rest = far_from(layer_b, first)
        return [("B", first)] + ([("B", rng.choice(rest))] if rest else [])
    first = rng.choice(layer_a)
    if layer_b:
        return [("A", first), ("B", rng.choice(layer_b))]
    rest = far_from(layer_a, first)
    return [("A", first)] + ([("A", rng.choice(rest))] if rest else [])


def run(args: argparse.Namespace) -> int:
    out = Path(args.out)
    if (out / "ground_truth.json").exists():
        raise SystemExit(f"{out / 'ground_truth.json'} exists -- the sample is never redrawn after annotation.")
    if (out / "worklist.json").exists() and not args.force:
        raise SystemExit(f"{out / 'worklist.json'} exists (--force to replace, only before annotation).")
    run_dir = REPO_ROOT / args.run
    config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    population, scenes, provenance = build_population(run_dir, config)
    items, sample_sizes = sample(population, scenes, args.seed)
    return write_set(args, out, run_dir, population, scenes, provenance, items, sample_sizes,
                     SET_NAME, DESCRIPTION, TRACKS_PER_CELL, {"require_owner": True, "require_readability": True})


def build_population(run_dir: Path, config: dict) -> tuple[dict, dict, dict]:
    """Every track with an M3-rule frame (A) or only 10-18 % frames (B), keyed by source/split/stratum."""
    population: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    scenes: dict[str, tuple] = {}
    provenance = {"config.json": sha256(run_dir / "config.json")}
    for video in config["videos"]:
        for seg in video["segments"]:
            scene = f"holdout-{video['id']}-{seg['name']}"
            meta, tracks = load_scene(run_dir, scene)
            for name in (f"crops/{scene}/tracks.jsonl", f"raw/{scene}.jsonl"):
                provenance[name] = sha256(run_dir / name)
            observations = load_observations(run_dir / "raw" / f"{scene}.jsonl")
            cfg = run_config(meta)
            scenes[scene] = (meta, cfg)
            for track in sorted(tracks, key=lambda t: int(t["track_id"])):
                track_id = int(track["track_id"])
                layer_a, layer_b = layers(observations.get(track_id, []), meta["width"], meta["height"], cfg)
                if layer_a:
                    stratum = hr.assign_stratum(track, True)
                elif layer_b:
                    stratum = "small_only"
                else:
                    continue
                split = split_of(video["id"], seg["name"])
                population[(video["id"], split, stratum)].append({
                    "scene": scene, "source": video["id"], "segment": seg["name"], "split": split,
                    "stratum": stratum, "track_id": track_id, "layer_a": layer_a, "layer_b": layer_b,
                    "role": track.get("role"), "state": track.get("state"),
                })
    return population, scenes, provenance


def item_for(row: dict, layer: str, obs: dict, meta: dict) -> dict:
    x1, y1, x2, y2 = obs["bbox"]
    crop = f"track-{row['track_id']:04d}/t{obs['timestamp']:010.3f}.jpg"
    return {
        "scene": row["scene"], "crop": crop, "track_id": row["track_id"],
        "timestamp": round(obs["timestamp"], 3), "frame": None,
        "source": row["source"], "segment": row["segment"], "split": row["split"], "stratum": row["stratum"],
        "role": row["role"], "state": row["state"], "layer": layer,
        "bbox": [round(v, 1) for v in obs["bbox"]],
        "height_px": round(y2 - y1, 1), "height_ratio": round((y2 - y1) / meta["height"], 4),
        "detection_confidence": round(obs["confidence"], 4),
    }


def sample(population: dict, scenes: dict, seed: int, per_cell: dict = TRACKS_PER_CELL,
           exclude: set[tuple[str, int]] = frozenset()) -> tuple[list[dict], dict[str, int]]:
    """Simple random sample of tracks per cell, then two random frames per track."""
    items: list[dict] = []
    sample_sizes: dict[str, int] = {}
    for key in sorted(population):
        source, split, stratum = key
        rows = [r for r in population[key] if (r["scene"], r["track_id"]) not in exclude]
        n = min(per_cell.get(split, {}).get(stratum, 0), len(rows))
        chosen = sorted(random.Random(f"{seed}:{source}:{split}:{stratum}").sample(rows, n),
                        key=lambda r: (r["scene"], r["track_id"]))
        sample_sizes["/".join(key)] = n
        for row in chosen:
            rng = random.Random(f"{seed}:{row['scene']}:{row['track_id']}")
            meta, _ = scenes[row["scene"]]
            for layer, obs in pick_frames(row["layer_a"], row["layer_b"], stratum, rng):
                items.append({**item_for(row, layer, obs, meta), "_obs": obs})
    return items, sample_sizes


def write_set(args, out: Path, run_dir: Path, population: dict, scenes: dict, provenance: dict,
              items: list[dict], sample_sizes: dict, name: str, description: str, per_cell: dict,
              schema: dict, extra: dict | None = None) -> int:
    """Cut the crops, blind the order and write worklist.json of an annotation set."""
    wanted: dict[str, dict[float, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for entry in items:
        obs = entry.pop("_obs")
        wanted[entry["scene"]][obs["timestamp"]].append(
            {"bbox": obs["bbox"], "crop": f"{entry['scene']}/{entry['crop']}", "_item": entry})

    crops_dir = out / "crops"
    for scene, per_time in sorted(wanted.items()):
        meta, cfg = scenes[scene]
        written = extract(meta["video"], per_time, cfg, crops_dir)
        print(f"{scene}: {written} crops", file=sys.stderr, flush=True)
        for entries in per_time.values():
            for request in entries:
                item = request["_item"]
                if "crop_bbox" not in request:
                    continue
                cx1, cy1 = request["crop_bbox"][:2]
                x1, y1, x2, y2 = item["bbox"]
                item["crop_bbox"] = request["crop_bbox"]
                item["person_in_crop"] = [round(x1 - cx1, 1), round(y1 - cy1, 1),
                                          round(x2 - cx1, 1), round(y2 - cy1, 1)]
                item["crop_sha256"] = sha256(crops_dir / request["crop"])
    missing = [i for i in items if "crop_bbox" not in i]
    items = [i for i in items if "crop_bbox" in i]

    # Blind the order: sources, splits, strata and frames of one track are mixed.
    random.Random(f"{args.seed}:order").shuffle(items)
    for position, item in enumerate(items):
        item["order"] = position

    counts: dict[str, int] = defaultdict(int)
    for item in items:
        counts[f"{item['source']}/{item['split']}/{item['stratum']}/{item['layer']}"] += 1
    worklist = {
        "version": 2,
        "name": name,
        "description": description,
        "schema": schema,
        "image_root": rel(crops_dir),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "seed": args.seed,
        "run_dir": args.run,
        "run_provenance_sha256": provenance,
        "code": code_state(),
        "tools": tool_versions(),
        "split_dev_segments": {k: sorted(v) for k, v in SPLIT_DEV.items()},
        "tracks_per_cell": per_cell,
        "population_tracks": {"/".join(k): len(v) for k, v in sorted(population.items())},
        "sampled_tracks": sample_sizes,
        "image_counts": dict(sorted(counts.items())),
        "missing_crops": len(missing),
        **(extra or {}),
        "images": items,
    }
    (out / "worklist.json").write_text(json.dumps(worklist, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(items)} images, {sum(sample_sizes.values())} tracks, {len(missing)} missing", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", default="review/holdout_runs/holdout_v1")
    parser.add_argument("--out", default=str(HERE / "annotation_sets" / SET_NAME))
    parser.add_argument("--seed", type=int, default=20260924)
    parser.add_argument("--force", action="store_true")
    return parser


if __name__ == "__main__":
    raise SystemExit(run(build_parser().parse_args()))
