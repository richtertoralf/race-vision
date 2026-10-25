#!/usr/bin/env python3
"""Summarize fixed visual checkpoints without promoting them to track ground truth."""

from __future__ import annotations

import argparse
import csv
import json
import hashlib
from collections import Counter
from pathlib import Path


def load_rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def summarize(folder: Path) -> dict:
    replay = json.loads((folder / "summary.json").read_text())
    sets, rows_by_policy = {}, {}
    for name in replay["policies"]:
        rows = load_rows(folder / f"{name}-diagnostics.csv")
        rows_by_policy[name] = rows
        sets[name] = {
            "correct": {r["case_id"] for r in rows if r["sampled_number_plausible"] == "True"
                        and r["original_visual_verdict"] == "korrekt"},
            "false": {r["case_id"] for r in rows if r["sampled_number_plausible"] == "True"
                      and r["original_visual_verdict"] == "falsche_BIB_Meldung"}}
    baseline = sets["v3"]
    reference_counts = Counter(r["original_visual_verdict"] for r in rows_by_policy["v3"])
    def first_announcements(name):
        first = {}
        for row in load_rows(folder / f"{name}-declarations.csv"):
            first.setdefault((row["track_id"], row["leader"]), float(row["known_at"]))
        return first
    baseline_first = first_announcements("v3")
    results = {}
    for name, verdicts in sets.items():
        rows = rows_by_policy[name]
        comparisons = [] if name == "v3" else load_rows(folder / f"{name}-declaration-comparison.csv")
        delays = [float(r["delay_s"]) for r in comparisons if r["change"] == "retained"]
        first = first_announcements(name)
        correct_cases = []
        for row in rows_by_policy["v3"]:
            if row["case_id"] not in baseline["correct"]:
                continue
            key = (row["track_id"], row["sampled_ocr"])
            later = first.get(key)
            correct_cases.append({"case_id": row["case_id"], "track_id": int(row["track_id"]),
                "bib": row["sampled_ocr"], "baseline_first_known_at": baseline_first[key],
                "candidate_first_known_at": later,
                "delay_s": None if later is None else round(later - baseline_first[key], 6),
                "scope": "number output comparison; later frames not automatically visually verified"})
        results[name] = {
            "plausible_events": replay["policies"][name]["counts"]["replayed_plausible_events"],
            "fixed_correct": len(verdicts["correct"]), "fixed_false": len(verdicts["false"]),
            "lost_correct_case_ids": sorted(baseline["correct"] - verdicts["correct"]),
            "new_correct_case_ids": sorted(verdicts["correct"] - baseline["correct"]),
            "suppressed_false_at_checkpoint_case_ids": sorted(baseline["false"] - verdicts["false"]),
            "new_false_at_checkpoint_case_ids": sorted(verdicts["false"] - baseline["false"]),
            "other_plausible_leader_not_visually_classified": sum(
                r["status"] == "plausible" and r["sampled_number_plausible"] != "True" for r in rows),
            "all_unlabelled_track_bib_pairs": {
                "removed": sum(r["change"] == "removed" for r in comparisons),
                "added": sum(r["change"] == "added" for r in comparisons),
                "delayed": sum(d > 0 for d in delays),
                "earlier": sum(d < 0 for d in delays),
                "max_delay_s": max(delays, default=None)},
            "checkpoint_cpu_s": replay["policies"][name]["timing"]["checkpoint_cpu_s"]}
        results[name]["baseline_correct_case_first_announcements"] = correct_cases
    return {"schema": "racevision.linda_rule_comparison/1", "policies": results,
            "report_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "reference_cases": dict(reference_counts),
            "quality_metrics": None,
            "scope": "Preselected diagnostic individual readings. Fixed checkpoint counts only; later declarations and other leaders are not automatically visually verified. No independent passage or owner ground truth."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("output exists; choose a new result file")
    args.out.write_text(json.dumps(summarize(args.folder), ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
