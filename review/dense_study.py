#!/usr/bin/env python3
"""Dense near-range query experiment (docs/DENSE_QUERIES_V1.md).

    .venv/bin/python review/dense_study.py prepare     # new run dir with the near-range pool
    <doctr-venv>/bin/python review/e2e_bib_run.py extract --name crosslauf_0931_dense --extractor doctr
    .venv/bin/python review/dense_study.py simulate    # all planning strategies from one extraction

prepare reuses tracking and the base attempts of crosslauf_0931_v1 and adds
every analysis frame in the near range of each finisher as a query; the
extract step then only runs the missing ones. simulate selects, per
strategy, a subset of attempts and recomputes attribution and aggregation on
exactly that subset.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(HERE))

from e2e_bib_run import LATENCY_MODEL, PLAN_CHANGE, PLAN_INTERVAL, PLAN_KEEPALIVE, read_jsonl  # noqa: E402
from racevision.bib import BibConfig, crop_box  # noqa: E402
from racevision.bib_attribution import PersonBox, TorsoAttributor  # noqa: E402
from racevision.bib_evidence import BibAttempt  # noqa: E402
from racevision.bib_track import Aggregation, NumberReading, number_of  # noqa: E402
from racevision.scene import Scene, foot_point  # noqa: E402

BASE = HERE / "e2e_runs" / "crosslauf_0931_v1"
DENSE = HERE / "e2e_runs" / "crosslauf_0931_dense"
NEAR_MIN_HEIGHT = 150.0
NEAR_ZONE = "zielkanal"
FINISH_LINE = "ziellinie"
SINGLE_READING = {48: "227", 135: "229", 167: "203", 190: "223", 684: "344", 753: "526", 828: "560"}


def finishers(view: dict) -> set[int]:
    return {t["track_id"] for t in view["tracks"]
            if any(e["kind"] == "cross" and e["name"] == FINISH_LINE and e["direction"] == 1 for e in t["scene_events"])}


def near(row: dict, zone) -> bool:
    x1, y1, x2, y2 = row["bbox"]
    return y2 - y1 >= NEAR_MIN_HEIGHT and zone.contains(foot_point(row["bbox"]))


def prepare(_) -> int:
    if DENSE.exists():
        raise SystemExit(f"{DENSE} exists")
    config = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
    view = json.loads((BASE / "bib_tracks.doctr.json").read_text(encoding="utf-8"))
    zone = next(z for z in Scene.load(REPO_ROOT / config["scene"]).zones if z.name == NEAR_ZONE)
    fin = finishers(view)
    base_plan = json.loads((BASE / "queries.json").read_text(encoding="utf-8"))
    known = {(q["track_id"], q["frame_context"]["timestamp"]) for q in base_plan["queries"]}
    cfg = BibConfig()
    pool = []
    for row in read_jsonl(BASE / "raw" / "observations.jsonl"):
        key = (row["track_id"], row["frame_context"]["timestamp"])
        if row["track_id"] in fin and near(row, zone) and key not in known:
            fc = row["frame_context"]
            box = crop_box(row["bbox"], fc["width"], fc["height"], cfg)
            if box is not None:
                pool.append({"track_id": row["track_id"], "bbox": row["bbox"], "crop_bbox": list(box),
                             "frame_context": fc, "pool": True})
    DENSE.mkdir(parents=True)
    (DENSE / "raw").symlink_to(Path("..") / BASE.name / "raw")
    (DENSE / "config.json").write_text(json.dumps({**config, "derived_from": BASE.name,
                                                   "note": "dense near-range pool, docs/DENSE_QUERIES_V1.md"},
                                                  indent=2) + "\n", encoding="utf-8")
    plan = {**{k: v for k, v in base_plan.items() if k != "queries"},
            "near_pool": {"min_person_height_px": NEAR_MIN_HEIGHT, "zone": NEAR_ZONE, "tracks": "finishers",
                          "queries": len(pool)},
            "queries": base_plan["queries"] + pool}
    (DENSE / "queries.json").write_text(json.dumps(plan) + "\n", encoding="utf-8")
    shutil.copy(BASE / "attempts.doctr.jsonl", DENSE / "attempts.doctr.jsonl")
    print(f"{len(pool)} pool queries for {len(fin)} finishers", file=sys.stderr)
    return 0


# ---------------------------------------------------------------- simulation


class Runner:
    """Attribution and aggregation over any subset of the stored attempts."""

    def __init__(self) -> None:
        self.attempts = sorted((BibAttempt.from_dict(r) for r in read_jsonl(DENSE / "attempts.doctr.jsonl")),
                               key=lambda a: (a.known_at, a.frame.timestamp, a.track_id))
        self.persons: dict[float, list[PersonBox]] = defaultdict(list)
        self.observations: dict[tuple[int, float], dict] = {}
        for row in read_jsonl(DENSE / "raw" / "observations.jsonl"):
            t = round(row["frame_context"]["timestamp"], 4)
            self.persons[t].append(PersonBox(row["track_id"], tuple(row["bbox"])))
            self.observations[(row["track_id"], t)] = row
        config = json.loads((DENSE / "config.json").read_text(encoding="utf-8"))
        self.zone = next(z for z in Scene.load(REPO_ROOT / config["scene"]).zones if z.name == NEAR_ZONE)
        view = json.loads((BASE / "bib_tracks.doctr.json").read_text(encoding="utf-8"))
        self.base_view = {t["track_id"]: t for t in view["tracks"]}
        self.finish_time = {t["track_id"]: min(e["media_time"] for e in t["scene_events"]
                                               if e["kind"] == "cross" and e["name"] == FINISH_LINE and e["direction"] == 1)
                            for t in view["tracks"] if t["track_id"] in finishers(view)}
        plan = json.loads((BASE / "queries.json").read_text(encoding="utf-8"))
        self.base_keys = {(q["track_id"], round(q["frame_context"]["timestamp"], 4)) for q in plan["queries"]}
        self.aggregation = Aggregation()

    def key(self, attempt: BibAttempt) -> tuple[int, float]:
        return attempt.track_id, round(attempt.frame.timestamp, 4)

    def is_near(self, attempt: BibAttempt) -> bool:
        return near(self.observations[self.key(attempt)], self.zone)

    def evaluate(self, selected: list[BibAttempt]) -> dict:
        attributor = TorsoAttributor()
        readings: dict[int, list[NumberReading]] = defaultdict(list)
        asked: dict[int, list[tuple[float, bool]]] = defaultdict(list)
        for attempt in selected:     # already in knowledge-time order
            assignments = attributor.assign(attempt, self.persons.get(round(attempt.frame.timestamp, 4), []))
            asked[attempt.track_id].append((attempt.known_at, bool(attempt.evidence)))
            for assignment, evidence in zip(assignments, attempt.evidence):
                if assignment.track_id is None:
                    continue
                for h in evidence.hypotheses:
                    number = number_of(h.text)
                    if number is not None:
                        readings[assignment.track_id].append(NumberReading(
                            assignment.track_id, number, h.score, attempt.frame.timestamp, attempt.known_at,
                            attempt.track_id, assignment.evidence_index, assignment.reason, attempt.producer.name,
                            evidence.region))
        end = max(a.known_at for a in selected)
        states = {}
        for track_id in self.base_view:
            state = self.aggregation.state(track_id, readings[track_id], asked[track_id], end)
            timeline = self.aggregation.timeline(track_id, readings[track_id], asked[track_id])
            plausible_at = next((c["known_at"] for c in timeline if c["status"] == "plausible"), None)
            states[track_id] = {"status": state.status, "leader": state.leader, "plausible_at": plausible_at,
                                "conflicts": [c.number for c in state.candidates
                                              if c.number != state.leader and not c.partial_of]}
        return {"states": states, "readings": readings}


def strategies(runner: Runner, reference: dict) -> dict[str, list[BibAttempt]]:
    """Subsets of attempts per strategy; reference = F10 evaluation for the stop/follow-up rules."""
    by_track: dict[int, list[BibAttempt]] = defaultdict(list)
    for attempt in runner.attempts:
        by_track[attempt.track_id].append(attempt)
    heights = {k: row["bbox"][3] - row["bbox"][1] for k, row in runner.observations.items()}

    def plausible_known(track_id: int, t: float) -> bool:
        at = reference["states"][track_id]["plausible_at"]
        return at is not None and at <= t

    def first_reading_known(track_id: int) -> float | None:
        rows = reference["readings"].get(track_id, [])
        return min((r.known_at for r in rows), default=None)

    def pick(near_rule, stop=False, follow_up=False) -> list[BibAttempt]:
        chosen = []
        for track_id, rows in by_track.items():
            last_near = None
            first_known = first_reading_known(track_id) if follow_up else None
            for attempt in sorted(rows, key=lambda a: a.frame.timestamp):
                k = runner.key(attempt)
                t = attempt.frame.timestamp
                if track_id not in runner.finish_time or not runner.is_near(attempt):
                    if k in runner.base_keys:
                        chosen.append(attempt)
                    continue
                if stop and plausible_known(track_id, t):
                    continue
                if follow_up:
                    take = k in runner.base_keys or (first_known is not None and first_known <= t
                                                     and not plausible_known(track_id, t))
                else:
                    take = near_rule(k, t, heights[k], last_near)
                if take:
                    chosen.append(attempt)
                    last_near = t
        return sorted(chosen, key=lambda a: (a.known_at, a.frame.timestamp, a.track_id))

    every = lambda k, t, h, last: True
    fixed = lambda step: (lambda k, t, h, last: last is None or t - last >= step - 1e-6)
    size = lambda k, t, h, last: last is None or t - last >= (0.1 if h >= 300 else 0.3) - 1e-6
    base = lambda k, t, h, last: k in runner.base_keys
    return {
        "B": pick(base), "F5": pick(fixed(0.2)), "F10": pick(every), "G": pick(size),
        "F5-S": pick(fixed(0.2), stop=True), "F10-S": pick(every, stop=True), "G-S": pick(size, stop=True),
        "N": pick(None, follow_up=True),
    }


def non_finisher_near_calls(runner: Runner) -> dict[str, int]:
    """Cost only: near-range analysis frames of non-finishers under fixed rates (no extraction there)."""
    rows = defaultdict(list)
    for (track_id, t), row in runner.observations.items():
        if track_id not in runner.finish_time and near(row, runner.zone):
            rows[track_id].append(t)
    out = {"F10": sum(len(v) for v in rows.values())}
    for name, step in (("F5", 0.2),):
        count = 0
        for times in rows.values():
            last = None
            for t in sorted(times):
                if last is None or t - last >= step - 1e-6:
                    count += 1
                    last = t
        out[name] = count
    return out


def simulate(_) -> int:
    runner = Runner()
    reference = runner.evaluate([a for a in runner.attempts])          # everything = F10 without stop
    sets = strategies(runner, reference)
    base_states = runner.evaluate(sets["B"])["states"]
    fin = set(runner.finish_time)
    report = {"non_finisher_near_calls_if_fixed": non_finisher_near_calls(runner), "strategies": {}}
    for name, selected in sets.items():
        result = runner.evaluate(selected)
        states = result["states"]
        near_calls = sum(1 for a in selected if a.track_id in fin and runner.is_near(a))
        status = Counter(states[t]["status"] for t in fin)
        single = {t: states[t]["status"] == "plausible" and states[t]["leader"] == n for t, n in SINGLE_READING.items()}
        changed = {t: (base_states[t]["status"], base_states[t]["leader"], states[t]["status"], states[t]["leader"])
                   for t in fin if (base_states[t]["status"], base_states[t]["leader"]) != (states[t]["status"], states[t]["leader"])}
        lags = sorted(states[t]["plausible_at"] - runner.finish_time[t] for t in fin if states[t]["plausible_at"] is not None)
        report["strategies"][name] = {
            "calls_total": len(selected), "calls_near_finishers": near_calls,
            "finisher_status": dict(status), "plausible": status.get("plausible", 0),
            "single_reading_solved": sum(single.values()), "single_reading": single,
            "tracks_with_conflicts": sum(1 for t in fin if states[t]["conflicts"]),
            "conflict_numbers": sum(len(states[t]["conflicts"]) for t in fin),
            "median_plausible_after_finish_s": round(lags[len(lags) // 2], 2) if lags else None,
            "changed_vs_base": {str(t): v for t, v in sorted(changed.items())},
        }
    # evidence saturation under F10: near-range attempts until plausible known
    saturation = []
    for t in fin:
        at = reference["states"][t]["plausible_at"]
        if at is None:
            continue
        near_attempts = [a for a in sets["F10"] if a.track_id == t and runner.is_near(a)]
        saturation.append(sum(1 for a in near_attempts if a.frame.timestamp + LATENCY_MODEL <= at))
    saturation.sort()
    report["f10_near_attempts_until_plausible"] = {
        "n": len(saturation), "median": saturation[len(saturation) // 2] if saturation else None,
        "p90": saturation[int(0.9 * len(saturation))] if saturation else None}
    (DENSE / "study.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for name, block in report["strategies"].items():
        print(f"{name:6s} near calls {block['calls_near_finishers']:5d}  plausible {block['plausible']:3d}  "
              f"single solved {block['single_reading_solved']}/7  conflicts {block['tracks_with_conflicts']:3d} "
              f"({block['conflict_numbers']})  lag {block['median_plausible_after_finish_s']}  changed {len(block['changed_vs_base'])}")
    print(json.dumps({k: v for k, v in report.items() if k != "strategies"}))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("prepare", "simulate"))
    args = parser.parse_args()
    return prepare(args) if args.step == "prepare" else simulate(args)


if __name__ == "__main__":
    raise SystemExit(main())
