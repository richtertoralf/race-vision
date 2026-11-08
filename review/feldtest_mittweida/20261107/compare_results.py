#!/usr/bin/env python3
"""Compare Race Vision output with the official raceresult list.

Usage (repository root):
    python3 review/feldtest_mittweida/20261107/compare_results.py \
        ~/race-vision-data/feldtest_mittweida/20261107 [camera_offset_s]

Inputs: <protocol>/raceresult-selectorResult12.json (local copy of the public
API answer, contains names and therefore stays local) and the run files under
<protocol>/runs/<run_id>/. Output: results-comparison.json next to this script,
with bib numbers, contests and times only, no names.

Matching rule: a plausible (or read) number matches when the same bib exists in
the result list and its official finish time lies within the acceptance window
after the reading's wall time. The camera stood about camera_offset_s before
the finish line (operator statement, default 30 s); the window is
[offset - 45 s, offset + 90 s], wide enough for walkers and sprinters.
"""
from __future__ import annotations

import json
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = ["20261107T142936-b6ce61", "c855fe15bd1845f08ceca239729d2509", "ba2ae306b1834eddbcd6276f2ca85390"]
LOCAL = timezone(timedelta(hours=1))  # CET on 2026-11-07
DAY = "2026-11-07"


def local_time(text: str) -> datetime | None:
    if not text:
        return None
    hh, mm, rest = text.split(":")
    ss = float(rest.replace(",", "."))
    base = datetime.fromisoformat(f"{DAY}T{int(hh):02d}:{int(mm):02d}:00").replace(tzinfo=LOCAL)
    return base + timedelta(seconds=ss)


def parse_utc(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    root = Path(sys.argv[1]).expanduser()
    offset = float(sys.argv[2]) if len(sys.argv) > 2 else 30.0
    lo, hi = offset - 45.0, offset + 90.0
    results = json.loads((root / "raceresult-selectorResult12.json").read_text(encoding="utf-8"))
    finishers = {}
    contests = defaultdict(list)
    for r in results:
        bib = str(r["Bib"])
        finish = local_time(r.get("DayTimeFinish", ""))
        row = {"bib": bib, "contest": r["Contest"], "start": r.get("DayTimeStart"), "finish_local": r.get("DayTimeFinish"),
               "finish": finish, "time_s": float(r["Time.Decimal"].replace(",", ".")) if r.get("Time.Decimal") else None}
        finishers[bib] = row
        contests[r["Contest"]].append(row)

    plausible = json.loads((HERE / "plausible-tracks.json").read_text(encoding="utf-8"))

    def classify(number: str, wall: datetime | None):
        row = finishers.get(number)
        if row is None:
            return "bib_not_in_list", None
        if row["finish"] is None:
            return "bib_without_finish", None
        if wall is None:
            return "no_time", None
        delta = (row["finish"] - wall).total_seconds()
        return ("match" if lo <= delta <= hi else "bib_exists_time_mismatch"), round(delta, 1)

    plausible_rows = []
    for p in plausible:
        wall = parse_utc(p["wall_utc"]) if p["wall_utc"] else None
        verdict, delta = classify(p["number"], wall)
        row = {"run_id": p["run_id"][:8], "track_id": p["track_id"], "number": p["number"], "wall_utc": p["wall_utc"],
               "verdict": verdict, "finish_minus_reading_s": delta,
               "contest": finishers.get(p["number"], {}).get("contest")}
        plausible_rows.append(row)

    # readings of any kind (bib_reading events), per run, with media->wall offset from plausible rows of the run
    reading_rows = []
    for rid in RUNS:
        run = root / "runs" / rid
        events = load_jsonl(run / "events.jsonl")
        meta = json.loads((run / "run.json").read_text(encoding="utf-8"))
        # wall = recorded_at is the service clock when the reading was known; use it directly
        for e in events:
            if e["type"] != "bib_reading":
                continue
            wall = parse_utc(e["recorded_at"])
            verdict, delta = classify(str(e["number"]), wall)
            reading_rows.append({"run_id": rid[:8], "track_id": e["track_id"], "number": str(e["number"]), "score": e.get("score"),
                                 "wall_utc": e["recorded_at"], "verdict": verdict, "finish_minus_reading_s": delta})

    def summarize(rows, key="verdict"):
        return dict(Counter(r[key] for r in rows))

    # coverage per contest: finishers whose finish lies in the camera-on-chute period
    main_rows = [r for r in plausible_rows if r["run_id"] == "ba2ae306"]
    matched_bibs = {r["number"] for r in main_rows if r["verdict"] == "match"}
    read_bibs = {r["number"] for r in reading_rows if r["verdict"] == "match"}
    per_contest = {}
    for contest, rows in contests.items():
        fin = [r for r in rows if r["finish"] is not None]
        per_contest[contest] = {
            "entries": len(rows), "finishers": len(fin),
            "bibs": f"{min(int(r['bib']) for r in rows)}-{max(int(r['bib']) for r in rows)}",
            "finish_first_local": min(r["finish_local"] for r in fin) if fin else None,
            "finish_last_local": max(r["finish_local"] for r in fin) if fin else None,
            "plausible_matched": sum(1 for r in fin if r["bib"] in matched_bibs),
            "read_at_least_once_matched": sum(1 for r in fin if r["bib"] in read_bibs),
            "plausible_rate": round(sum(1 for r in fin if r["bib"] in matched_bibs) / len(fin), 3) if fin else None,
            "read_rate": round(sum(1 for r in fin if r["bib"] in read_bibs) / len(fin), 3) if fin else None,
            "missed_bibs_plausible": sorted((r["bib"] for r in fin if r["bib"] not in matched_bibs), key=int),
        }

    deltas = [r["finish_minus_reading_s"] for r in main_rows if r["verdict"] == "match"]
    mismatch_deltas = [r["finish_minus_reading_s"] for r in plausible_rows if r["verdict"] == "bib_exists_time_mismatch"]
    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": {"api": "https://api.raceresult.com/376529/…?selectorResult=12 (public result list, local copy without publication)",
                   "rows": len(results), "finishers_with_time": sum(1 for r in finishers.values() if r["finish"] is not None),
                   "camera_offset_s": offset, "accept_window_s": [lo, hi]},
        "contests": per_contest,
        "plausible": {"total": len(plausible_rows), "by_verdict": summarize(plausible_rows),
                      "main_run_by_verdict": summarize(main_rows),
                      "finish_minus_reading_s_matched": {"n": len(deltas), "median": statistics.median(deltas) if deltas else None,
                                                         "min": min(deltas) if deltas else None, "max": max(deltas) if deltas else None},
                      "rows": plausible_rows},
        "readings": {"total": len(reading_rows), "by_verdict": summarize(reading_rows),
                     "distinct_numbers": len({r["number"] for r in reading_rows}),
                     "distinct_matched_bibs": len(read_bibs)},
        "time_mismatch_deltas_s": sorted(d for d in mismatch_deltas if d is not None),
    }
    (HERE / "results-comparison.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("plausible by verdict:", out["plausible"]["by_verdict"])
    print("main run:", out["plausible"]["main_run_by_verdict"], "delta matched:", out["plausible"]["finish_minus_reading_s_matched"])
    print("readings:", out["readings"]["by_verdict"], "distinct matched bibs", len(read_bibs))
    for c, s in per_contest.items():
        print(f"{c}: finishers {s['finishers']} plausible {s['plausible_matched']} ({s['plausible_rate']}) read {s['read_at_least_once_matched']} ({s['read_rate']}) finish {s['finish_first_local']}..{s['finish_last_local']}")
    print("non-match rows:")
    for r in plausible_rows:
        if r["verdict"] != "match":
            print("  ", r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
