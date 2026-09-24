#!/usr/bin/env python3
"""Secured moments + scheduler over a recorded run (docs/BIB_EVIDENCE.md).

    .venv/bin/python review/sched_run.py --name sched_inf --service 0
    .venv/bin/python review/sched_run.py --name sched_4x --service 0.485
    .venv/bin/python review/sched_run.py --name sched_1x --service 1.94

A discrete simulation with its own clock (live-edge media time): frames of
the recorded tracking arrive in media time; the capture policy secures base
and reserve moments; base moments become jobs at once; a single simulated
worker evaluates jobs with ``--service`` seconds each (0 = unlimited). The
extractor replays the stored docTR attempts of the dense experiment, so no
inference runs. Results go through attribution and aggregation in the order
they become known; a numeric reading pulls reserve moments of that track
within ``--window`` s into follow-up jobs; a plausible track cancels its
waiting jobs.

Writes review/e2e_runs/NAME/: jobs.jsonl (every job with its outcome and
times), telemetry.jsonl (once per media second), attempts.doctr.jsonl
(executed jobs, known_at = simulated completion), then the usual
events/bib_tracks via e2e_bib_run.step_attribute, and summary.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from argparse import Namespace
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(HERE))

from dense_study import SINGLE_READING, correctness, finishers  # noqa: E402
from e2e_bib_run import read_jsonl, step_attribute  # noqa: E402
from racevision.bib import BibConfig, crop_box  # noqa: E402
from racevision.bib_attribution import PersonBox, TorsoAttributor  # noqa: E402
from racevision.bib_evidence import BibQuery  # noqa: E402
from racevision.bib_track import PLAUSIBLE, Aggregation, NumberReading, number_of  # noqa: E402
from racevision.context import FrameContext  # noqa: E402
from racevision.moments import CapturePolicy, MomentStore, TrackMoment  # noqa: E402
from racevision.scene import Scene  # noqa: E402
from racevision.scheduler import Job, Scheduler  # noqa: E402
from replay_extractor import NotInReplay, ReplayExtractor  # noqa: E402

RUNS = HERE / "e2e_runs"
BASE = RUNS / "crosslauf_0931_v1"
DENSE = RUNS / "crosslauf_0931_dense"
DELAYS = (15.0, 60.0)


class Simulation:
    def __init__(self, args) -> None:
        config = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
        scene = Scene.load(REPO_ROOT / config["scene"])
        self.args = args
        self.policy = CapturePolicy(near_zone=next(z for z in scene.zones if z.name == "zielkanal"))
        self.store = MomentStore(reserve_per_track=args.reserve, retention=args.retention)
        self.scheduler = Scheduler(max_pending=args.max_pending, stale_after=args.stale_after)
        self.extractor = ReplayExtractor(DENSE / "attempts.doctr.jsonl")
        self.attributor = TorsoAttributor()
        self.aggregation = Aggregation(min_separation=args.min_separation)
        # Follow-up window per track: reserve moments secured until this media time become
        # follow-up jobs at once (causal counterpart of "the frames around a reading").
        self.follow_until: dict[int, float] = {}
        # What "plausible" cancels: all waiting work of the track, or only the extra follow-up work
        # (base planning continues and can still correct an early wrong leader).
        self.cancel_kinds = ("base", "follow_up") if args.cancel == "all" else ("follow_up",)
        self.readings: dict[int, list[NumberReading]] = defaultdict(list)
        self.asked: dict[int, list[tuple[float, bool]]] = defaultdict(list)
        self.plausible: set[int] = set()
        self.attempts_out: list[dict] = []
        self.not_in_replay = 0
        self.base_moments = self.reserve_moments = 0
        self.cfg = BibConfig()

    # -- capture -----------------------------------------------------------

    def capture(self, t: float, rows: list[dict]) -> None:
        persons = tuple((r["track_id"], tuple(r["bbox"])) for r in rows)
        for row in rows:
            purpose = self.policy.purpose(row["track_id"], t, tuple(row["bbox"]))
            if purpose is None:
                continue
            fc = row["frame_context"]
            box = crop_box(row["bbox"], fc["width"], fc["height"], self.cfg)
            if box is None:
                continue
            moment = TrackMoment(
                moment_id=f"{row['track_id']}@{t:.3f}", frame=FrameContext.from_dict(fc), track_id=row["track_id"],
                person_bbox=tuple(row["bbox"]), crop_bbox=tuple(box), persons=persons, captured_at=t,
                purpose=purpose, quality={"height_px": round(row["bbox"][3] - row["bbox"][1], 1)})
            if purpose == "base":
                self.base_moments += 1
                self.scheduler.submit(Job(moment, "base", created_at=t))
                if moment.track_id in self.plausible and "base" in self.cancel_kinds:
                    # Enough evidence already: the moment is secured, but its job is cancelled at once.
                    self.scheduler.cancel_track(moment.track_id, "plausible", self.cancel_kinds)
            else:
                self.reserve_moments += 1
                track = moment.track_id
                if track not in self.plausible and self.follow_until.get(track, -1.0) >= t:
                    self.scheduler.submit(Job(moment, "follow_up", created_at=t))
                else:
                    self.store.add(moment)

    # -- evaluation --------------------------------------------------------

    def evaluate(self, job: Job, finish: float) -> None:
        moment = job.moment
        x1, y1, x2, y2 = moment.crop_bbox
        query = BibQuery(moment.frame, moment.track_id, moment.person_bbox, moment.crop_bbox,
                         np.zeros((y2 - y1, x2 - x1, 3), np.uint8))   # replay ignores pixels
        try:
            attempt, = self.extractor.extract([query])
        except NotInReplay:
            self.not_in_replay += 1
            self.scheduler.skip(job, "not_in_replay")
            return
        attempt = replace(attempt, known_at=finish)
        self.scheduler.complete(job, finish, bool(attempt.evidence))
        self.attempts_out.append(attempt.to_dict())
        self.asked[moment.track_id].append((finish, bool(attempt.evidence)))
        persons = [PersonBox(t, box) for t, box in moment.persons]
        touched: dict[int, list[float]] = defaultdict(list)
        for assignment, evidence in zip(self.attributor.assign(attempt, persons), attempt.evidence):
            if assignment.track_id is None:
                continue
            for h in evidence.hypotheses:
                number = number_of(h.text)
                if number is None or h.score < self.aggregation.min_score:
                    continue
                self.readings[assignment.track_id].append(NumberReading(
                    assignment.track_id, number, h.score, moment.media_time, finish, moment.track_id,
                    assignment.evidence_index, assignment.reason, attempt.producer.name, evidence.region))
                touched[assignment.track_id].append(moment.media_time)
        for track_id, times in touched.items():
            if track_id in self.plausible:
                continue
            state = self.aggregation.state(track_id, self.readings[track_id], self.asked[track_id], finish)
            if state.status == PLAUSIBLE:
                self.plausible.add(track_id)
                self.scheduler.cancel_track(track_id, "plausible", self.cancel_kinds)
                continue
            for media_time in times:
                for m in self.store.take_around(track_id, media_time, self.args.window):
                    self.scheduler.submit(Job(m, "follow_up", created_at=finish))
                self.follow_until[track_id] = max(self.follow_until.get(track_id, -1.0), media_time + self.args.window)

    # -- clock -------------------------------------------------------------

    def run(self) -> dict:
        frames: dict[float, list[dict]] = defaultdict(list)
        for row in read_jsonl(BASE / "raw" / "observations.jsonl"):
            frames[row["frame_context"]["timestamp"]].append(row)
        times = sorted(frames)
        service = self.args.service
        free = times[0]
        inflight: tuple[Job, float] | None = None
        telemetry = []
        next_tick = int(times[0]) + 1

        def work_until(limit: float) -> None:
            nonlocal free, inflight
            while True:
                if inflight is not None:
                    job, finish = inflight
                    if finish > limit:
                        return
                    self.evaluate(job, finish)
                    free, inflight = finish, None
                if free > limit:
                    return
                job = self.scheduler.next(free)
                if job is None:
                    free = limit
                    return
                inflight = (job, free + service)

        for t in times:
            work_until(t)
            self.capture(t, frames[t])
            self.store.release_older_than(t)
            if service == 0:
                work_until(t)
            while t >= next_tick:
                snap = self.scheduler.snapshot(next_tick, DELAYS)
                snap.update(reserve_held=self.store.held, evicted=self.store.evicted, released=self.store.released,
                            base_moments=self.base_moments, reserve_moments=self.reserve_moments)
                telemetry.append(snap)
                next_tick += 1
        work_until(float("inf"))
        return {"telemetry": telemetry}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", required=True)
    parser.add_argument("--service", type=float, required=True, help="seconds per job; 0 = unlimited")
    parser.add_argument("--reserve", type=int, default=40)
    parser.add_argument("--retention", type=float, default=120.0)
    parser.add_argument("--max-pending", type=int, default=2000)
    parser.add_argument("--stale-after", type=float, default=300.0)
    parser.add_argument("--window", type=float, default=1.0)
    parser.add_argument("--min-separation", type=float, default=0.0)
    parser.add_argument("--cancel", choices=("all", "follow_up"), default="follow_up")
    args = parser.parse_args()

    out = RUNS / args.name
    out.mkdir(parents=True, exist_ok=True)
    if not (out / "raw").exists():
        (out / "raw").symlink_to(Path("..") / BASE.name / "raw")
    sim = Simulation(args)
    result = sim.run()
    config = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
    settings = {"service_s": args.service, "reserve_per_track": args.reserve, "retention_s": args.retention,
                "max_pending": args.max_pending, "stale_after_s": args.stale_after, "follow_up_window_s": args.window,
                "min_separation_s": args.min_separation, "cancel_on_plausible": args.cancel,
                "capture": sim.policy.settings(), "replay": str(DENSE / "attempts.doctr.jsonl")}
    (out / "config.json").write_text(json.dumps({**config, "scheduler": settings,
                                                 "aggregation": {"min_separation": args.min_separation}},
                                                indent=2) + "\n", encoding="utf-8")
    (out / "queries.json").write_text(json.dumps({"capture": sim.policy.settings(), "queries": []}) + "\n",
                                      encoding="utf-8")
    with (out / "attempts.doctr.jsonl").open("w", encoding="utf-8") as handle:
        for row in sim.attempts_out:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    with (out / "jobs.jsonl").open("w", encoding="utf-8") as handle:
        for job in sim.scheduler.finished:
            handle.write(json.dumps(job.to_dict()) + "\n")
    with (out / "telemetry.jsonl").open("w", encoding="utf-8") as handle:
        for row in result["telemetry"]:
            handle.write(json.dumps(row) + "\n")

    step_attribute(Namespace(name=args.name, extractor="doctr"))
    view = json.loads((out / "bib_tracks.doctr.json").read_text(encoding="utf-8"))
    fin = finishers(view)
    states = {t["track_id"]: {"status": t["status"], "leader": t["leader"]} for t in view["tracks"]}
    base_view = json.loads((BASE / "bib_tracks.doctr.json").read_text(encoding="utf-8"))
    base_plausible = {t["track_id"]: t["leader"] for t in base_view["tracks"]
                      if t["track_id"] in fin and t["status"] == "plausible"}
    checked = json.loads((DENSE / "checked_numbers.json").read_text(encoding="utf-8"))
    tele = result["telemetry"]
    jobs = sim.scheduler.finished
    summary = {
        "settings": settings,
        "moments": {"base": sim.base_moments, "reserve": sim.reserve_moments, "reserve_taken": sim.store.taken,
                    "reserve_evicted": sim.store.evicted, "reserve_released": sim.store.released},
        "jobs": {kind: {o: sum(1 for j in jobs if j.kind == kind and j.outcome == o)
                        for o in ("executed", "no_hit", "skipped", "cancelled", "dropped")}
                 for kind in ("base", "follow_up")},
        "skipped_reasons": {r: sum(1 for j in jobs if j.outcome == "skipped" and j.reason == r)
                            for r in sorted({j.reason for j in jobs if j.outcome == "skipped"})},
        "evaluations_near_finishers": None,
        "finisher_status": {s: sum(1 for t in fin if states[t]["status"] == s) for s in
                            ("plausible", "unresolved", "no_reading", "no_attempt")},
        "correctness": correctness(states, fin, base_plausible, checked),
        "single_reading_solved": sum(1 for t, n in SINGLE_READING.items()
                                     if states[t]["status"] == "plausible" and states[t]["leader"] == n),
        "telemetry": {
            "max_pending_base": max(r["pending"]["base"] for r in tele),
            "max_pending_follow_up": max(r["pending"]["follow_up"] for r in tele),
            "max_backlog_base_s": max((r["backlog_s"]["base"] or 0) for r in tele),
            **{f"seconds_margin_negative_D{int(d)}": sum(1 for r in tele if r["deadline_margin_s"][str(int(d))] < 0)
               for d in DELAYS},
            "seconds": len(tele)},
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "settings"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
