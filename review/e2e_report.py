#!/usr/bin/env python3
"""Evaluation of an end-to-end BIB run (design in docs/E2E_CROSSLAUF_V1.md).

    .venv/bin/python review/e2e_report.py --name crosslauf_0931_v1

Reads bib_tracks.<extractor>.json and the raw tracking output; writes
report.<extractor>.json with descriptive statistics, fragment candidates,
duplicate numbers, time-machine examples and the seeded manual-control sample.
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
sys.path.insert(0, str(REPO_ROOT))

from racevision.bib_track import Aggregation, NumberReading, Presence, lookup  # noqa: E402

RUNS = HERE / "e2e_runs"
RUNNER_MIN_HEIGHT = 180.0
RUNNER_GROWTH = 2.0
FRAGMENT_GAP = 1.5
SAMPLE_SEED = 20260924
SAMPLE_SIZES = {"plausible": 15, "unresolved": 10, "no_reading": 15}


def quantiles(values: list[float]) -> dict | None:
    if not values:
        return None
    values = sorted(values)
    pick = lambda q: values[min(len(values) - 1, int(q * len(values)))]
    return {"n": len(values), "median": round(statistics.median(values), 2), "p10": round(pick(0.1), 2),
            "p90": round(pick(0.9), 2), "max": round(values[-1], 2)}


def is_runner(summary: dict) -> bool:
    """Approaching person: large at the end and at least twice as tall as at the start."""
    start_h = summary["bbox_start"][3] - summary["bbox_start"][1]
    max_h = summary["max_bbox_size"][1]
    return max_h >= RUNNER_MIN_HEIGHT and max_h >= RUNNER_GROWTH * max(start_h, 1.0)


def fragments(summaries: list[dict]) -> list[dict]:
    """A track starting shortly after another ended, near its end box and of similar size."""
    out = []
    for late in summaries:
        lx1, ly1, lx2, ly2 = late["bbox_start"]
        for early in summaries:
            if early is late or not 0 <= late["first_seen"] - early["last_seen"] <= FRAGMENT_GAP:
                continue
            ex1, ey1, ex2, ey2 = early["bbox_end"]
            small, large = sorted((ey2 - ey1, ly2 - ly1))
            dist = (((lx1 + lx2) - (ex1 + ex2)) ** 2 + ((ly1 + ly2) - (ey1 + ey2)) ** 2) ** 0.5 / 2
            if large <= 2 * small and dist <= small:
                out.append({"early": early["track_id"], "late": late["track_id"],
                            "gap": round(late["first_seen"] - early["last_seen"], 2), "distance_px": round(dist, 1)})
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", required=True)
    parser.add_argument("--extractor", default="doctr")
    args = parser.parse_args()
    out = RUNS / args.name
    result = json.loads((out / f"bib_tracks.{args.extractor}.json").read_text(encoding="utf-8"))
    summaries = {json.loads(l)["track_id"]: json.loads(l) for l in (out / "raw" / "tracks.jsonl").open(encoding="utf-8")}
    tracks = {t["track_id"]: t for t in result["tracks"]}
    runners = {tid for tid, s in summaries.items() if is_runner(s)}

    def describe(ids: set[int]) -> dict:
        rows = [tracks[i] for i in ids]
        lag_first = [t["first_reading"]["media_time"] - t["presence"]["first_seen"] for t in rows if t["first_reading"]]
        plausible = [t for t in rows if t["first_plausible"]]
        lag_plausible = [t["first_plausible"]["known_at"] - t["presence"]["first_seen"] for t in plausible]
        rel_first = [(t["first_reading"]["media_time"] - t["presence"]["first_seen"]) / t["presence"]["duration"]
                     for t in rows if t["first_reading"] and t["presence"]["duration"] > 0]
        return {
            "tracks": len(rows),
            "duration_s": quantiles([t["presence"]["duration"] for t in rows]),
            "status": dict(Counter(t["status"] for t in rows)),
            "with_attempts": sum(t["attempts"]["count"] > 0 for t in rows),
            "with_evidence": sum(t["attempts"]["with_evidence"] > 0 for t in rows),
            "with_number_reading": sum(bool(t["first_reading"]) for t in rows),
            "ever_plausible": len(plausible),
            "first_seen_to_first_reading_s": quantiles(lag_first),
            "first_seen_to_first_plausible_known_s": quantiles(lag_plausible),
            "first_reading_relative_position": quantiles(rel_first),
            "first_reading_in_last_third": sum(r >= 2 / 3 for r in rel_first),
            "competing_full_numbers": sum(len(t["conflicts"]) > 0 for t in rows if t["leader"]),
        }

    leaders = defaultdict(list)
    for t in tracks.values():
        if t["leader"]:
            leaders[t["leader"]].append(t["track_id"])
    report = {
        "run": args.name, "extractor": args.extractor, "as_of": result["as_of"],
        "runner_definition": f"max person height >= {RUNNER_MIN_HEIGHT} px and >= {RUNNER_GROWTH}x start height",
        "all_tracks": describe(set(tracks)),
        "runner_tracks": describe(runners & set(tracks)),
        "numeric_evidence_by_reason": result["numeric_evidence_by_reason"],
        "fragment_candidates": fragments(list(summaries.values())),
        "duplicate_leaders": {n: ids for n, ids in sorted(leaders.items()) if len(ids) > 1},
    }
    report["fragment_candidates_among_runners"] = sum(
        1 for f in report["fragment_candidates"] if f["early"] in runners or f["late"] in runners)

    # Time machine: early media time of plausible runner tracks, before and after the number was known.
    aggregation = Aggregation(**{k: v for k, v in result["producers"]["aggregation"]["settings"].items()})
    readings = {t["track_id"]: [NumberReading(**{**r, "region": tuple(r["region"]) if r["region"] else None})
                                for r in t["readings"]] for t in tracks.values()}
    attempts = defaultdict(list)
    for line in (out / f"events.{args.extractor}.jsonl").open(encoding="utf-8"):
        attempt = json.loads(line)["attempt"]
        attempts[attempt["track_id"]].append((attempt["known_at"], bool(attempt["evidence"])))
    presences = [Presence(t["track_id"], t["presence"]["first_seen"], t["presence"]["last_seen"]) for t in tracks.values()]
    examples = []
    for t in sorted((t for t in tracks.values() if t["first_plausible"] and t["track_id"] in runners),
                    key=lambda t: -(t["first_plausible"]["known_at"] - t["presence"]["first_seen"]))[:3]:
        early = round(t["presence"]["first_seen"] + 1.0, 3)
        before = round(t["first_plausible"]["known_at"] - 0.5, 3)
        after = round(t["first_plausible"]["known_at"], 3)
        examples.append({"track_id": t["track_id"], "media_time": early,
                         "known_before": {"known_at": before, "answer": [a for a in lookup(early, before, presences, aggregation, readings, attempts) if a["track_id"] == t["track_id"]]},
                         "known_after": {"known_at": after, "answer": [a for a in lookup(early, after, presences, aggregation, readings, attempts) if a["track_id"] == t["track_id"]]}})
    report["time_machine_examples"] = examples

    rng = random.Random(SAMPLE_SEED)
    sample = {}
    for status, size in SAMPLE_SIZES.items():
        pool = sorted(t["track_id"] for t in tracks.values() if t["track_id"] in runners and t["status"] == status)
        sample[status] = sorted(rng.sample(pool, min(size, len(pool))))
    report["manual_sample"] = sample
    (out / f"report.{args.extractor}.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n",
                                                       encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("fragment_candidates",)}, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
