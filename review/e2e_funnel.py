#!/usr/bin/env python3
"""Finish funnel of an end-to-end run (docs/E2E_CROSSLAUF_V1.md, "Zieleinläufe").

    .venv/bin/python review/e2e_funnel.py --name crosslauf_0931_v1 --line ziellinie

Population: tracks whose foot point crosses the scene's finish line in running
direction (scene event ``cross`` with direction +1). Measured stages come from
bib_tracks.<extractor>.json; the causes for finishers without a plausible
number come from the manual sighting file (sighting_finishers.json), which is
Claude's sighting, not human ground truth. Writes funnel.<extractor>.json.
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = HERE / "e2e_runs"
NOT_USABLE = ("bib_not_visible", "bib_side_small", "shirt_print", "fragment", "partial_over_time")


def quantiles(values):
    if not values:
        return None
    values = sorted(values)
    pick = lambda q: values[min(len(values) - 1, int(q * len(values)))]
    return {"n": len(values), "median": round(statistics.median(values), 2), "p10": round(pick(0.1), 2),
            "p90": round(pick(0.9), 2), "min": round(values[0], 2), "max": round(values[-1], 2)}


def finish_time(track: dict, line: str) -> float | None:
    times = [e["media_time"] for e in track["scene_events"]
             if e["kind"] == "cross" and e["name"] == line and e["direction"] == 1]
    return min(times) if times else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", required=True)
    parser.add_argument("--extractor", default="doctr")
    parser.add_argument("--line", default="ziellinie")
    parser.add_argument("--zone", default="zielkanal")
    args = parser.parse_args()
    out = RUNS / args.name
    tracks = json.loads((out / f"bib_tracks.{args.extractor}.json").read_text(encoding="utf-8"))["tracks"]
    sighting = json.loads((out / "sighting_finishers.json").read_text(encoding="utf-8"))
    cause = {t: c for c, block in sighting["classes"].items() for t in block["tracks"]}

    in_zone = [t for t in tracks if any(e["kind"] == "enter" and e["name"] == args.zone for e in t["scene_events"])]
    finishers = [t for t in tracks if finish_time(t, args.line) is not None]
    plausible = [t for t in finishers if t["status"] == "plausible"]
    missing = [t for t in finishers if t["status"] != "plausible"]
    unsighted = [t["track_id"] for t in missing if t["track_id"] not in cause]
    participants = [t for t in finishers if cause.get(t["track_id"]) != "not_participant"]
    usable = [t for t in participants if cause.get(t["track_id"]) not in NOT_USABLE]
    with_reading = [t for t in usable if t["first_reading"]]
    # "correct full number read at least once": plausible (sampled correct) plus sighted classes where the
    # right number is among the candidates
    right_read = [t for t in usable if t["status"] == "plausible"
                  or cause.get(t["track_id"]) in ("single_full_reading", "partial_plus_full")
                  or (cause.get(t["track_id"]) == "ocr_misread" and t["track_id"] == 22)]   # 219 read once among misreads
    funnel = [
        ("Person-Tracks", len(tracks)),
        (f"im Zielkanal ({args.zone})", len(in_zone)),
        (f"Ziellinie in Laufrichtung gequert ({args.line})", len(finishers)),
        ("davon Teilnehmer (ohne gesichtete Nicht-Teilnehmer)", len(participants)),
        ("BIB in mindestens einem Bild vollständig lesbar sichtbar (Sichtung)", len(usable)),
        ("mit Zahlenlesung", len(with_reading)),
        ("richtige vollständige Nummer mindestens einmal gelesen", len(right_read)),
        ("plausible Track-Nummer", len([t for t in usable if t["status"] == "plausible"])),
    ]

    lag_first = [t["first_reading"]["known_at"] - finish_time(t, args.line) for t in plausible]
    lag_plausible = [t["first_plausible"]["known_at"] - finish_time(t, args.line) for t in plausible]
    delays = {}
    for delay in (0, 5, 10, 20, 30, 60):
        delays[delay] = sum(1 for lag in lag_plausible if lag <= delay)
    report = {
        "run": args.name, "extractor": args.extractor, "sighting": sighting["description"],
        "funnel": [{"stage": s, "tracks": n} for s, n in funnel],
        "causes_without_plausible_number": dict(Counter(cause.get(t["track_id"], "unsighted") for t in missing)),
        "unsighted_finishers_without_plausible": unsighted,
        "finish_to_first_reading_known_s": quantiles(lag_first),
        "finish_to_plausible_known_s": quantiles(lag_plausible),
        "plausible_known_within_delay_after_finish": {f"{d}s": n for d, n in delays.items()},
        "plausible_finishers": len(plausible),
    }
    (out / f"funnel.{args.extractor}.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n",
                                                       encoding="utf-8")
    for stage, n in funnel:
        print(f"{n:5d}  {stage}")
    print(json.dumps({k: v for k, v in report.items() if k not in ("funnel", "sighting")}, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
