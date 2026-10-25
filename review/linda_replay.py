#!/usr/bin/env python3
"""Replay frozen Linda number readings without inference or ground-truth claims."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import subprocess
import sys
import tarfile
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from racevision.bib_track import Aggregation, ExactAggregation, NumberReading, PLAUSIBLE
from review.linda_aggregation_rules import policies as comparison_policies


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_run(archive_path: Path, run_id: str) -> tuple[list[dict], dict[int, dict], dict]:
    """Read only named files; never extract archives onto the filesystem."""
    payloads = {}
    with tarfile.open(archive_path, "r:*") as archive:
        for name in ("events.jsonl", "tracks_final.jsonl"):
            member = archive.getmember(f"runs/{run_id}/{name}")
            if not member.isfile():
                raise ValueError(f"not a regular archive member: {member.name}")
            with archive.extractfile(member) as stream:
                payloads[name] = stream.read()
    events = [json.loads(line) for line in payloads["events.jsonl"].splitlines() if line.strip()]
    tracks = [json.loads(line) for line in payloads["tracks_final.jsonl"].splitlines() if line.strip()]
    sequences = [e["sequence"] for e in events]
    if not events or any(b <= a for a, b in zip(sequences, sequences[1:])):
        raise ValueError("event sequences must be nonempty and strictly increasing")
    if any(row.get("run_id") != run_id for row in events + tracks):
        raise ValueError("mixed or incorrect run identity")
    if len({t["track_id"] for t in tracks}) != len(tracks):
        raise ValueError("duplicate final track identity")
    track_ids = {t["track_id"] for t in tracks}
    if any(e["track_id"] not in track_ids
           for e in events if e["type"] == "bib_reading"):
        raise ValueError("reading without final track record")
    return events, {t["track_id"]: t for t in tracks}, {
        "run_id": run_id,
        "reading_producers": sorted({e["producer"] for e in events if e["type"] == "bib_reading"}),
        "model_weights_sha256": None,
        "model_provenance_limit": "Event readings identify the producer, not a verified weight file hash.",
        "members": {name: {"sha256": digest(raw), "bytes": len(raw)}
                    for name, raw in payloads.items()},
    }


def replay(events: list[dict], tracks: dict[int, dict], rule: Aggregation) -> dict:
    """Arrival order is authoritative; later readings cannot leak into old states.

    Attempt history has knowledge times but no event sequence. Its counts are
    filtered by as_of; final bib/leader/timeline are never inputs to a rule.
    """
    readings = defaultdict(list)
    checkpoints, declarations, historical_checks = [], [], []
    last_plausible = {}
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    for event in events:
        kind = event["type"]
        if kind not in ("bib_reading", "bib_candidates_changed", "bib_plausible"):
            continue
        track_id = event["track_id"]
        if kind == "bib_reading":
            values = {name: event.get(name) for name in NumberReading.__dataclass_fields__}
            readings[track_id].append(NumberReading(**values))
        as_of = event["known_at"] + 1e-5  # exported knowledge times are millisecond-rounded
        state = rule.state(track_id, readings[track_id], tracks[track_id]["attempt_history"], as_of)
        row = {"sequence": event["sequence"], "event_type": kind, "track_id": track_id, "known_at": event["known_at"],
               "media_time": event["media_time"], "leader": state.leader, "status": state.status,
               "candidates": [c.to_dict() for c in state.candidates]}
        checkpoints.append(row)
        # LiveState publishes after an entire applied OCR job, not after each
        # hypothesis; unresolved phases do not reset its last plausible leader.
        if kind == "bib_candidates_changed" and state.status == PLAUSIBLE and \
                state.leader != last_plausible.get(track_id):
            declarations.append(row)
            last_plausible[track_id] = state.leader
        if kind == "bib_plausible":
            historical_checks.append({**row, "recorded_bib": event["bib"],
                                      "matches": state.status == PLAUSIBLE and state.leader == event["bib"]})
    cpu, wall = time.process_time() - started_cpu, time.perf_counter() - started_wall
    final_states = [rule.state(tid, readings[tid], track["attempt_history"], float("inf"))
                    for tid, track in tracks.items()]
    return {"producer": rule.producer.to_dict(), "checkpoints": checkpoints,
            "historical_declarations": historical_checks, "replayed_declarations": declarations,
            "counts": {"replayed_plausible_events": len(declarations),
                       "distinct_plausible_strings": len({r["leader"] for r in declarations}),
                       "ever_plausible_tracks": len({r["track_id"] for r in declarations}),
                       "final_plausible_tracks": sum(s.status == PLAUSIBLE for s in final_states),
                       "confirmed_passages": None},
            "timing": {"checkpoint_cpu_s": cpu, "checkpoint_wall_s": wall,
                       "scope": "aggregation checkpoints only; excludes loading, OCR and final-state summaries"}}


def diagnostic_cases(result: dict, cases: list[dict], labels: list[dict]) -> list[dict]:
    """Compare a labelled individual reading, never label a whole track from it."""
    states = {row["sequence"]: row for row in result["checkpoints"]}
    by_case = {row["case_id"]: row for row in labels}
    out = []
    for case in cases:
        label = by_case.get(case["case_id"])
        if label is None:
            continue
        event = case["event"]
        if (label["track_id"], label["ocr_number"], label["media_time"]) != \
                (event["track_id"], event["number"], event["media_time"]):
            raise ValueError(f"label does not match frozen reading: {case['case_id']}")
        sequence = (case.get("plausible_declaration") or event)["sequence"]
        state = states[sequence]
        observed = label.get("observed_bib")
        # The label covers only event.number, not any other leader on the track.
        same = state["leader"] == event["number"]
        out.append({"case_id": case["case_id"], "track_id": event["track_id"],
                    "sequence": sequence, "stratum": label["stratum"],
                    "sampled_ocr": event["number"], "observed_bib": observed,
                    "original_visual_verdict": label["verdict"], "reviewer": label["reviewer"],
                    "review_scope": label["review_scope"], "error_category": label["category"],
                    "leader": state["leader"], "status": state["status"],
                    "sampled_number_plausible": same and state["status"] == PLAUSIBLE,
                    "leader_visual_evaluation": "sampled_reading_only" if same else "not_reviewed",
                    "physical_person_ownership_verified": False})
    return out


def plan_episodes(source_id: str, run_id: str, duration: float, width: float = 20.0,
                  stride: float = 240.0) -> list[dict]:
    """Systematic media-time sampling, independent of OCR outcomes or finish lists."""
    if not all(math.isfinite(x) and x > 0 for x in (duration, width, stride)) or width > stride:
        raise ValueError("episode duration/stride must be finite and positive, width <= stride")
    episodes = []
    start = stride / 2
    while start + width <= duration:
        episodes.append({"episode_id": f"I{len(episodes) + 1:03d}", "source_id": source_id,
                         "run_id": run_id, "start": start, "end": start + width,
                         "selection": "systematic_media_time_grid", "split": "unassigned",
                         "review_status": "pending", "reviewer": None,
                         "person_identity_complete": False, "physical_person_ids": [], "bibs": []})
        start += stride
    return episodes


def validate_splits(episodes: list[dict], guard_s: float = 30.0) -> list[str]:
    """Reject uncertain identities and person/BIB/time leakage across dev/test."""
    errors = []
    for episode in episodes:
        if episode.get("split") not in ("dev", "test", "unassigned"):
            errors.append(f"unknown split: {episode['episode_id']}")
        if not all(math.isfinite(episode[k]) for k in ("start", "end")) or episode["end"] <= episode["start"]:
            errors.append(f"invalid interval: {episode['episode_id']}")
        if episode["split"] == "test":
            if episode.get("review_status") != "verified" or not episode.get("reviewer"):
                errors.append(f"unverified test episode: {episode['episode_id']}")
            if not episode.get("person_identity_complete"):
                errors.append(f"unknown physical identity in test: {episode['episode_id']}")
            if episode.get("selection") != "systematic_media_time_grid":
                errors.append(f"non-independent test selection: {episode['episode_id']}")
    dev = [e for e in episodes if e["split"] == "dev"]
    test = [e for e in episodes if e["split"] == "test"]
    if dev and test and any(not e.get("person_identity_complete") for e in dev):
        errors.append("development identities incomplete; cannot certify person separation")
    for a in dev:
        for b in test:
            pair = f"{a['episode_id']}/{b['episode_id']}"
            if set(a.get("physical_person_ids", [])) & set(b.get("physical_person_ids", [])):
                errors.append(f"physical person leakage: {pair}")
            if set(a.get("bibs", [])) & set(b.get("bibs", [])):
                errors.append(f"BIB group leakage: {pair}")
            if (a["source_id"], a["run_id"]) == (b["source_id"], b["run_id"]) and \
                    a["start"] <= b["end"] + guard_s and b["start"] <= a["end"] + guard_s:
                errors.append(f"adjacent media windows: {pair}")
    return errors


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("")
        return
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v
                             for k, v in row.items()})


def compare_declarations(baseline: dict, candidate: dict) -> list[dict]:
    """Compare first emitted track/BIB pairs, without attaching visual truth."""
    def firsts(result):
        out = {}
        for row in result["replayed_declarations"]:
            out.setdefault((row["track_id"], row["leader"]), row)
        return out
    old, new = firsts(baseline), firsts(candidate)
    rows = []
    for track, bib in sorted(old.keys() | new.keys()):
        a, b = old.get((track, bib)), new.get((track, bib))
        rows.append({"track_id": track, "bib": bib,
                     "baseline_known_at": None if a is None else a["known_at"],
                     "candidate_known_at": None if b is None else b["known_at"],
                     "delay_s": None if a is None or b is None else round(b["known_at"] - a["known_at"], 6),
                     "change": "added" if a is None else "removed" if b is None else "retained",
                     "visual_truth": "not_inferred"})
    return rows


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--out", type=Path, required=True, help="New output directory; existing paths are refused")
    parser.add_argument("--cases", type=Path)
    parser.add_argument("--labels", type=Path)
    parser.add_argument("--episodes", type=Path, help="Optional reviewed split manifest")
    parser.add_argument("--compare-simple-rules", action="store_true", help="Include the predeclared offline evidence alternatives")
    args = parser.parse_args(argv)
    if bool(args.cases) != bool(args.labels):
        parser.error("--cases and --labels must be provided together")
    if args.out.exists():
        parser.error("output path already exists; choose a new experiment directory")
    events, tracks, manifest = load_run(args.archive, args.run_id)
    policies = comparison_policies() if args.compare_simple_rules else {
        "v3": Aggregation(), "exact_v4_experimental": ExactAggregation()}
    results = {name: replay(events, tracks, rule) for name, rule in policies.items()}
    baseline = results["v3"]
    mismatches = [r for r in baseline["historical_declarations"] if not r["matches"]]
    if mismatches:
        raise ValueError(f"v3 differs from {len(mismatches)} stored declarations; stop before comparing policies")
    recorded = [(e["track_id"], e["bib"], e["known_at"]) for e in events if e["type"] == "bib_plausible"]
    reproduced = [(r["track_id"], r["leader"], r["known_at"]) for r in baseline["replayed_declarations"]]
    if [(tid, bib) for tid, bib, _ in recorded] != [(tid, bib) for tid, bib, _ in reproduced]:
        raise ValueError("v3 emitted declaration order/count differs from archive")
    timing_differences = [{"track_id": a[0], "bib": a[1], "recorded_known_at": a[2],
                           "replayed_known_at": b[2], "difference_s": round(b[2] - a[2], 6)}
                          for a, b in zip(recorded, reproduced) if a[2] != b[2]]
    sources = {e["source_id"] for e in events}
    if len(sources) != 1:
        raise ValueError("one source per replay is required")
    source_id = next(iter(sources))
    duration = max(t["last_seen"] for t in tracks.values())
    episodes = json.loads(args.episodes.read_text()) if args.episodes else plan_episodes(source_id, args.run_id, duration)
    split_errors = validate_splits(episodes)
    diagnostics = {}
    input_hashes = {}
    for name in ("cases", "labels", "episodes"):
        path = getattr(args, name)
        if path:
            input_hashes[name] = digest(path.read_bytes())
    if args.cases:
        cases, labels = json.loads(args.cases.read_text()), json.loads(args.labels.read_text())
        for name, result in results.items():
            diagnostics[name] = diagnostic_cases(result, cases, labels)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parents[1], text=True).strip()
    repo = Path(__file__).resolve().parents[1]
    manifest.update({"schema": "racevision.linda_replay/1", "code_commit": commit,
                     "code_hashes": {name: digest((repo / name).read_bytes()) for name in
                                     ("review/linda_replay.py", "racevision/bib_track.py",
                                      "review/linda_aggregation_rules.py")},
                     "python": platform.python_version(), "platform": platform.platform(),
                     "input_hashes": input_hashes,
                     "policies": {k: v["producer"] for k, v in results.items()},
                     "time_basis": "run-local media seconds / known_at; no UTC inference"})
    summary = {"schema": "racevision.linda_replay/1", "counts": {
        "events": len(events), "number_reading_events": sum(e["type"] == "bib_reading" for e in events),
        "distinct_reading_strings": len({e["number"] for e in events if e["type"] == "bib_reading"}),
        "person_tracks": len(tracks), "stored_plausible_events": len(baseline["historical_declarations"]),
        "v3_historical_mismatches": len(mismatches),
        "v3_declaration_timing_differences": timing_differences},
        "policies": {name: {"counts": r["counts"], "timing": r["timing"]} for name, r in results.items()},
        "reference": {"diagnostic_cases": len(next(iter(diagnostics.values()), [])),
                      "independent_episodes_planned": len(episodes), "split_errors": split_errors,
                      "quality_metrics": None,
                      "reason": "Diagnostic labels cover selected individual readings. Independent visual passage/ownership reference is not established."}}
    args.out.mkdir(parents=True)
    write_json(args.out / "manifest.json", manifest)
    write_json(args.out / "summary.json", summary)
    write_json(args.out / "episodes.json", episodes)
    for name, result in results.items():
        write_csv(args.out / f"{name}-checkpoints.csv", result["checkpoints"])
        write_csv(args.out / f"{name}-declarations.csv", result["replayed_declarations"])
        write_csv(args.out / f"{name}-historical-checks.csv", result["historical_declarations"])
        if name in diagnostics:
            write_csv(args.out / f"{name}-diagnostics.csv", diagnostics[name])
        if name != "v3":
            write_csv(args.out / f"{name}-declaration-comparison.csv", compare_declarations(baseline, result))
            if name in diagnostics:
                old = {r["case_id"]: r for r in diagnostics["v3"]}
                write_csv(args.out / f"{name}-diagnostic-comparison.csv", [
                    {**row, "baseline_leader": old[row["case_id"]]["leader"],
                     "baseline_status": old[row["case_id"]]["status"],
                     "baseline_sampled_number_plausible": old[row["case_id"]]["sampled_number_plausible"]}
                    for row in diagnostics[name]])
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 2 if split_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
