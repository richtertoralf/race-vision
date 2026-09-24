#!/usr/bin/env python3
"""End-to-end offline BIB run over a real scene (docs/E2E_CROSSLAUF_V1.md).

Steps, each re-runnable from the files of the previous one:

    .venv/bin/python review/e2e_bib_run.py track     --name NAME --video V --start S --duration D
    .venv/bin/python review/e2e_bib_run.py plan      --name NAME
    <doctr-venv>/bin/python review/e2e_bib_run.py extract --name NAME --extractor doctr
    .venv/bin/python review/e2e_bib_run.py attribute --name NAME

track     person detection and tracking with the unchanged pipeline CLI
plan      which frames of which tracks are asked (this run's planning policy)
extract   one BibExtractor over all queries -> attempts.jsonl (append-only, resumable)
attribute attribution + track evidence -> events.jsonl and bib_tracks.json

Output lives in review/e2e_runs/NAME/. The extractor is chosen by name; the
later steps only read BibAttempt records and do not know which one ran.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(HERE))

from racevision.bib import BibConfig, crop_box  # noqa: E402
from racevision.bib_attribution import PersonBox, TorsoAttributor  # noqa: E402
from racevision.bib_evidence import BibAttempt, BibQuery  # noqa: E402
from racevision.bib_track import Aggregation, NumberReading, Presence, number_of  # noqa: E402
from racevision.context import FrameContext  # noqa: E402
from racevision.scene import Scene, zone_events  # noqa: E402

RUNS = HERE / "e2e_runs"
SCHEMA = "racevision.bib_tracks/1"
# Planning policy of this run: every track, at most every PLAN_INTERVAL seconds, as long as the
# person is at least PLAN_MIN_HEIGHT px tall -- but a person whose box has not changed by
# PLAN_CHANGE (centre shift or height, relative to box height) is asked again only after
# PLAN_KEEPALIVE seconds: the same view rarely adds evidence. No role or lifecycle gate:
# a relevant but unconfirmed or non-"athlete" track must not lose its evidence.
PLAN_INTERVAL = 0.5
PLAN_MIN_HEIGHT = 90.0
PLAN_CHANGE = 0.10
PLAN_KEEPALIVE = 10.0
# Knowledge clock of an offline replay: live-edge media time = frame media time + a modelled
# processing latency. Live, the real delay replaces the model.
LATENCY_MODEL = 2.0


def run_dir(name: str) -> Path:
    return RUNS / name


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


# ---------------------------------------------------------------- track


def step_track(args) -> int:
    out = run_dir(args.name)
    (out / "raw").mkdir(parents=True, exist_ok=True)
    config = {"video": args.video, "start": args.start, "duration": args.duration,
              "command": "python -m racevision (defaults)"}
    (out / "config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    started = time.time()
    subprocess.run([sys.executable, "-m", "racevision", "--input", args.video, "--start", str(args.start),
                    "--duration", str(args.duration), "--observations", str(out / "raw" / "observations.jsonl"),
                    "--summaries", str(out / "raw" / "tracks.jsonl"), "--source-id", args.video,
                    "--run-id", args.name, "--quiet"], check=True, cwd=REPO_ROOT)
    config["tracking_seconds"] = round(time.time() - started, 1)
    (out / "config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    return 0


# ---------------------------------------------------------------- plan


def step_plan(args) -> int:
    out = run_dir(args.name)
    observations = read_jsonl(out / "raw" / "observations.jsonl")
    by_track: dict[int, list[dict]] = defaultdict(list)
    for row in observations:
        by_track[row["track_id"]].append(row)
    cfg = BibConfig()
    queries = []
    for track_id, rows in sorted(by_track.items()):
        last, last_box = None, None
        for row in sorted(rows, key=lambda r: r["frame_context"]["timestamp"]):
            x1, y1, x2, y2 = row["bbox"]
            t = row["frame_context"]["timestamp"]
            if y2 - y1 < PLAN_MIN_HEIGHT or (last is not None and t - last < PLAN_INTERVAL - 1e-6):
                continue
            if last_box is not None and t - last < PLAN_KEEPALIVE:
                lx1, ly1, lx2, ly2 = last_box
                height = ly2 - ly1
                shift = max(abs((x1 + x2) - (lx1 + lx2)) / 2, abs((y1 + y2) - (ly1 + ly2)) / 2)
                if shift < PLAN_CHANGE * height and abs((y2 - y1) - height) < PLAN_CHANGE * height:
                    continue
            fc = row["frame_context"]
            box = crop_box(row["bbox"], fc["width"], fc["height"], cfg)
            if box is None:
                continue
            queries.append({"track_id": track_id, "bbox": row["bbox"], "crop_bbox": list(box), "frame_context": fc})
            last, last_box = t, row["bbox"]
    plan = {"interval": PLAN_INTERVAL, "min_person_height_px": PLAN_MIN_HEIGHT, "change": PLAN_CHANGE,
            "keepalive": PLAN_KEEPALIVE, "crop_margin": cfg.margin,
            "tracks_asked": len({q["track_id"] for q in queries}), "queries": queries}
    (out / "queries.json").write_text(json.dumps(plan) + "\n", encoding="utf-8")
    print(f"{len(queries)} queries for {plan['tracks_asked']} of {len(by_track)} tracks", file=sys.stderr)
    return 0


# ---------------------------------------------------------------- extract


def make_extractor(name: str):
    """The only place that knows concrete extractors."""
    if name == "doctr":
        from doctr_extractor import DoctrSpotter
        return DoctrSpotter()
    if name == "rtdetr":
        from racevision.bib_localizer import RtDetrBibLocalizer
        return RtDetrBibLocalizer(REPO_ROOT / "review" / "bib_runs" / "feasibility_v1" / "best", min_score=0.10)
    raise SystemExit(f"unknown extractor {name}")


def step_extract(args) -> int:
    from racevision.bib_pixels import TIME_TOLERANCE
    from racevision.video import FrameReader, probe_video

    out = run_dir(args.name)
    config = json.loads((out / "config.json").read_text(encoding="utf-8"))
    queries = json.loads((out / "queries.json").read_text(encoding="utf-8"))["queries"]
    target = out / f"attempts.{args.extractor}.jsonl"
    done = {(r["track_id"], r["frame"]["timestamp"]) for r in read_jsonl(target)} if target.exists() else set()
    todo: dict[float, list[dict]] = defaultdict(list)
    for query in queries:
        if (query["track_id"], query["frame_context"]["timestamp"]) not in done:
            todo[query["frame_context"]["timestamp"]].append(query)
    print(f"{sum(map(len, todo.values()))} queries to extract, {len(done)} done", file=sys.stderr, flush=True)
    if not todo:
        return 0
    extractor = make_extractor(args.extractor)
    times = sorted(todo)
    start = max(0.0, times[0] - 1.0)
    reader = FrameReader(probe_video(config["video"]), start=start, duration=times[-1] - start + 1.0, cadence=0.0)
    pending, count, started = list(times), 0, time.time()
    with target.open("a", encoding="utf-8") as handle:
        for frame in reader:
            while pending and pending[0] < frame.timestamp - TIME_TOLERANCE:
                print(f"frame {pending.pop(0)} not decoded", file=sys.stderr)
            if not pending or abs(pending[0] - frame.timestamp) > TIME_TOLERANCE:
                continue
            batch = []
            for query in todo[pending.pop(0)]:
                x1, y1, x2, y2 = query["crop_bbox"]
                batch.append(BibQuery(FrameContext.from_dict(query["frame_context"]), query["track_id"],
                                      tuple(query["bbox"]), tuple(query["crop_bbox"]), frame.image[y1:y2, x1:x2].copy()))
            for attempt in extractor.extract(batch):
                attempt = replace(attempt, known_at=attempt.frame.timestamp + LATENCY_MODEL)
                handle.write(json.dumps(attempt.to_dict(), ensure_ascii=False) + "\n")
                count += 1
            handle.flush()
            if count and count % 200 < len(batch):
                print(f"  {count} attempts ({time.time() - started:.0f} s)", file=sys.stderr, flush=True)
            if not pending:
                break
    print(f"{count} attempts in {time.time() - started:.0f} s", file=sys.stderr)
    return 0


# ---------------------------------------------------------------- attribute + track evidence


def step_attribute(args) -> int:
    out = run_dir(args.name)
    config = json.loads((out / "config.json").read_text(encoding="utf-8"))
    attempts = sorted((BibAttempt.from_dict(r) for r in read_jsonl(out / f"attempts.{args.extractor}.jsonl")),
                      key=lambda a: (a.known_at, a.frame.timestamp, a.track_id))
    persons: dict[float, list[PersonBox]] = defaultdict(list)
    for row in read_jsonl(out / "raw" / "observations.jsonl"):
        persons[round(row["frame_context"]["timestamp"], 4)].append(PersonBox(row["track_id"], tuple(row["bbox"])))
    summaries = {row["track_id"]: row for row in read_jsonl(out / "raw" / "tracks.jsonl")}
    scene = Scene.load(REPO_ROOT / config["scene"]) if config.get("scene") else None
    paths: dict[int, list] = defaultdict(list)
    for row in read_jsonl(out / "raw" / "observations.jsonl"):
        paths[row["track_id"]].append((row["frame_context"]["timestamp"], row["bbox"]))

    attributor, aggregation = TorsoAttributor(), Aggregation(**config.get("aggregation", {}))
    readings: dict[int, list[NumberReading]] = defaultdict(list)
    asked: dict[int, list[tuple[float, bool]]] = defaultdict(list)
    history: dict[int, list[list]] = defaultdict(list)
    given_away: dict[int, int] = defaultdict(int)
    reasons: dict[str, int] = defaultdict(int)
    with (out / f"events.{args.extractor}.jsonl").open("w", encoding="utf-8") as events:
        for attempt in attempts:
            assignments = attributor.assign(attempt, persons.get(round(attempt.frame.timestamp, 4), []))
            asked[attempt.track_id].append((attempt.known_at, bool(attempt.evidence)))
            history[attempt.track_id].append([round(attempt.frame.timestamp, 3), round(attempt.known_at, 3),
                                              len(attempt.evidence)])
            for assignment, evidence in zip(assignments, attempt.evidence):
                numbers = [(number_of(h.text), h.score) for h in evidence.hypotheses]
                numbers = [(n, s) for n, s in numbers if n is not None]
                if numbers:
                    reasons[assignment.reason] += 1
                if assignment.track_id is None:
                    continue
                if assignment.track_id != attempt.track_id and numbers:
                    given_away[attempt.track_id] += 1
                for number, score in numbers:
                    readings[assignment.track_id].append(NumberReading(
                        track_id=assignment.track_id, number=number, score=score, media_time=attempt.frame.timestamp,
                        known_at=attempt.known_at, query_track_id=attempt.track_id,
                        evidence_index=assignment.evidence_index, reason=assignment.reason,
                        producer=attempt.producer.name, region=evidence.region))
            events.write(json.dumps({"attempt": attempt.to_dict(),
                                     "assignments": [a.to_dict() for a in assignments]}, ensure_ascii=False) + "\n")

    end_of_run = max((a.known_at for a in attempts), default=0.0)
    tracks = []
    for track_id, summary in sorted(summaries.items()):
        state = aggregation.state(track_id, readings[track_id], asked[track_id], end_of_run)
        timeline = aggregation.timeline(track_id, readings[track_id], asked[track_id])
        plausible = next((c for c in timeline if c["status"] == "plausible"), None)
        leader = next((c for c in state.candidates if c.number == state.leader), None)
        tracks.append({
            "track_id": track_id,
            "presence": {"first_seen": summary["first_seen"], "last_seen": summary["last_seen"],
                         "duration": summary["duration"], "tracking_first_seen": summary.get("tracking_first_seen"),
                         "lifecycle": summary["state"], "role": summary.get("role")},
            "attempts": {"count": state.attempts, "with_evidence": state.attempts_with_evidence,
                         "first_media_time": min((a[0] - LATENCY_MODEL for a in asked[track_id]), default=None),
                         "last_media_time": max((a[0] - LATENCY_MODEL for a in asked[track_id]), default=None),
                         "evidence_given_to_other_tracks": given_away[track_id],
                         # [media_time, known_at, evidence count] of every attempt: enough to rebuild
                         # the state at any knowledge time from this file alone.
                         "history": sorted(history[track_id])},
            "status": state.status,
            "leader": state.leader,
            "leader_evidence_span": None if leader is None else [leader.first_media_time, leader.last_media_time],
            "first_reading": state.first_reading,
            "first_plausible": plausible,
            "candidates": [c.to_dict() for c in state.candidates],
            "conflicts": [c.number for c in state.candidates if c.number != state.leader and not c.partial_of],
            # Scene events (zones entered/left, lines crossed) from the person track; known when
            # tracking saw the frame, so known_at equals media_time.
            "scene_events": [] if scene is None else [{**e, "known_at": e["media_time"]}
                                                      for e in zone_events(scene, paths[track_id])],
            "timeline": timeline,
            "readings": [r.to_dict() for r in sorted(readings[track_id], key=lambda r: r.media_time)],
        })
    producer = attempts[0].producer.to_dict() if attempts else None
    result = {
        "schema": SCHEMA,
        "source": {"video": config["video"], "segment": [config["start"], config["start"] + config["duration"]],
                   "run_id": args.name},
        "clocks": {"media_time": "seconds of source media time (frame PTS) of what was seen",
                   "known_at": f"live-edge media time when the result was available; offline replay: "
                               f"media_time + {LATENCY_MODEL} s modelled latency"},
        "producers": {"extractor": producer, "attribution": attributor.producer.to_dict(),
                      "aggregation": aggregation.producer.to_dict()},
        "planning": {k: v for k, v in json.loads((out / "queries.json").read_text(encoding="utf-8")).items()
                     if k != "queries"},
        "scene": None if scene is None else json.loads((REPO_ROOT / config["scene"]).read_text(encoding="utf-8")),
        "as_of": round(end_of_run, 3),
        "numeric_evidence_by_reason": dict(sorted(reasons.items())),
        "tracks": tracks,
    }
    (out / f"bib_tracks.{args.extractor}.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n",
                                                           encoding="utf-8")
    statuses = defaultdict(int)
    for track in tracks:
        statuses[track["status"]] += 1
    print(f"{len(tracks)} tracks, {len(attempts)} attempts, statuses {dict(statuses)}, reasons {dict(reasons)}",
          file=sys.stderr)
    return 0


def step_sheet(args) -> int:
    """Contact sheet for manual control: every attempt of the given tracks, with evidence drawn."""
    from PIL import Image, ImageDraw

    from racevision.bib_pixels import TIME_TOLERANCE
    from racevision.video import FrameReader, probe_video

    out = run_dir(args.name)
    config = json.loads((out / "config.json").read_text(encoding="utf-8"))
    wanted = {int(t) for t in args.tracks.split(",")}
    events = [e for e in read_jsonl(out / f"events.{args.extractor}.jsonl") if e["attempt"]["track_id"] in wanted]
    if args.last:
        per_track: dict[int, list[dict]] = defaultdict(list)
        for event in events:
            per_track[event["attempt"]["track_id"]].append(event)
        events = [e for rows in per_track.values()
                  for e in sorted(rows, key=lambda e: e["attempt"]["frame"]["timestamp"])[-args.last:]]
    by_time: dict[float, list[dict]] = defaultdict(list)
    for event in events:
        by_time[event["attempt"]["frame"]["timestamp"]].append(event)
    times = sorted(by_time)
    tiles: dict[int, list] = defaultdict(list)
    start = max(0.0, times[0] - 1.0)
    for frame in FrameReader(probe_video(config["video"]), start=start, duration=times[-1] - start + 1.0, cadence=0.0):
        match = next((t for t in times if abs(t - frame.timestamp) <= TIME_TOLERANCE), None)
        if match is None:
            continue
        for event in by_time[match]:
            attempt = event["attempt"]
            x1, y1, x2, y2 = attempt["crop_bbox"]
            tile = Image.fromarray(frame.image[y1:y2, x1:x2]).convert("RGB")
            scale = 240 / tile.height
            tile = tile.resize((max(1, int(tile.width * scale)), 240))
            draw = ImageDraw.Draw(tile)
            for evidence, assignment in zip(attempt["evidence"], event["assignments"]):
                if evidence["region"] is None:
                    continue
                ex1, ey1, ex2, ey2 = [(v - o) * scale for v, o in zip(evidence["region"], (x1, y1, x1, y1))]
                colour = {"query_person": (0, 255, 0), "other_person": (0, 128, 255)}.get(assignment["reason"], (255, 0, 0))
                draw.rectangle([ex1, ey1, ex2, ey2], outline=colour)
                text = evidence["hypotheses"][0]["text"] if evidence["hypotheses"] else "?"
                draw.text((ex1, max(0, ey1 - 10)), text, fill=colour)
            draw.text((2, 2), f"T{attempt['track_id']} {match:.1f}", fill=(255, 255, 0))
            tiles[attempt["track_id"]].append(tile)
    rows = [tiles[t] for t in sorted(tiles)]
    width = max(sum(t.width + 2 for t in row) for row in rows)
    sheet = Image.new("RGB", (width, 242 * len(rows)), (30, 30, 30))
    for index, row in enumerate(rows):
        x = 0
        for tile in row:
            sheet.paste(tile, (x, index * 242))
            x += tile.width + 2
    sheet.save(args.out)
    print(args.out, sheet.size, file=sys.stderr)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("track", "plan", "extract", "attribute", "sheet"))
    parser.add_argument("--tracks", help="sheet: comma-separated track ids")
    parser.add_argument("--out", help="sheet: output image")
    parser.add_argument("--last", type=int, default=0, help="sheet: only the last N attempts per track")
    parser.add_argument("--name", required=True)
    parser.add_argument("--video")
    parser.add_argument("--start", type=float, default=0.0)
    parser.add_argument("--duration", type=float)
    parser.add_argument("--extractor", default="doctr")
    args = parser.parse_args()
    return {"track": step_track, "plan": step_plan, "extract": step_extract, "attribute": step_attribute,
            "sheet": step_sheet}[args.step](args)


if __name__ == "__main__":
    raise SystemExit(main())
