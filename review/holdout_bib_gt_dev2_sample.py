#!/usr/bin/env python3
"""Draw holdout-v1-bibs-dev2: more development material from the dev segments.

    .venv/bin/python review/holdout_bib_gt_dev2_sample.py

Same population, frame rule, crop geometry and model independence as
holdout-v1-bibs (review/holdout_bib_gt_sample.py), dev segments only, with the
start number added to the schema. Why and how much: docs/BIB_DATASET.md.

* new tracks: a simple random sample per cell, excluding every track already
  in holdout-v1-bibs (TRACKS_PER_CELL below),
* rollski reference is exhausted on dev (12 of 12 tracks sampled): two more
  random frames per sampled track, each at least MIN_GAP seconds away from
  every frame of that track already in holdout-v1-bibs.

Refuses to run if human annotations exist.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import holdout_bib_gt_sample as base  # noqa: E402

SET_NAME = "holdout_v1_bibs_dev2"
BASE_SET = HERE / "annotation_sets" / base.SET_NAME
TRACKS_PER_CELL = {"dev": {"reference": 40, "role_blocked": 45, "small_only": 20}}
EXTRA_FRAMES = {("rollski_oederan_kontrollpunkt", "reference"): 2}
DESCRIPTION = base.DESCRIPTION + " Bei lesbarer Ziel-BIB die Nummer eintragen."


def extra_frames(population: dict, scenes: dict, used: dict, seed: int) -> list[dict]:
    """More frames of already sampled tracks, away from the frames used before."""
    items = []
    for (source, stratum), count in sorted(EXTRA_FRAMES.items()):
        for row in sorted(population.get((source, "dev", stratum), []), key=lambda r: (r["scene"], r["track_id"])):
            taken = used.get((row["scene"], row["track_id"]))
            if taken is None:
                continue
            rng = random.Random(f"{seed}:extra:{row['scene']}:{row['track_id']}")
            meta, _ = scenes[row["scene"]]
            for layer, pool in (("A", row["layer_a"]), ("B", row["layer_b"])):
                pool = [o for o in pool if all(abs(o["timestamp"] - t) >= base.MIN_GAP for t in taken)]
                while pool and count > len([i for i in items if i["track_id"] == row["track_id"]
                                            and i["scene"] == row["scene"]]):
                    obs = rng.choice(pool)
                    items.append({**base.item_for(row, layer, obs, meta), "_obs": obs, "extra_frame": True})
                    taken = [*taken, obs["timestamp"]]
                    pool = [o for o in pool if abs(o["timestamp"] - obs["timestamp"]) >= base.MIN_GAP]
    return items


def run(args: argparse.Namespace) -> int:
    out = Path(args.out)
    if (out / "ground_truth.json").exists():
        raise SystemExit(f"{out / 'ground_truth.json'} exists -- the sample is never redrawn after annotation.")
    if (out / "worklist.json").exists() and not args.force:
        raise SystemExit(f"{out / 'worklist.json'} exists (--force to replace, only before annotation).")
    out.mkdir(parents=True, exist_ok=True)
    previous = json.loads((BASE_SET / "worklist.json").read_text(encoding="utf-8"))
    used: dict[tuple[str, int], list[float]] = {}
    for item in previous["images"]:
        used.setdefault((item["scene"], item["track_id"]), []).append(item["timestamp"])

    run_dir = base.REPO_ROOT / args.run
    config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    population, scenes, provenance = base.build_population(run_dir, config)
    dev_population = {k: v for k, v in population.items() if k[1] == "dev"}
    items, sample_sizes = base.sample(dev_population, scenes, args.seed, TRACKS_PER_CELL, exclude=set(used))
    items += extra_frames(dev_population, scenes, used, args.seed)
    schema = {"require_owner": True, "require_readability": True, "require_number": True}
    extra = {"extends": base.SET_NAME, "excluded_tracks": len(used), "extra_frames": {
        "/".join(k): v for k, v in EXTRA_FRAMES.items()}}
    return base.write_set(args, out, run_dir, dev_population, scenes, provenance, items, sample_sizes,
                          SET_NAME, DESCRIPTION, TRACKS_PER_CELL, schema, extra)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", default="review/holdout_runs/holdout_v1")
    parser.add_argument("--out", default=str(HERE / "annotation_sets" / SET_NAME))
    parser.add_argument("--seed", type=int, default=20260925)
    parser.add_argument("--force", action="store_true")
    return parser


if __name__ == "__main__":
    raise SystemExit(run(build_parser().parse_args()))
