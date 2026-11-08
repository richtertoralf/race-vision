#!/usr/bin/env python3
"""Field test Mittweida 2026-11-07: read the secured run files and the logger
protocol, write derived metrics only into this directory. No inference, no
change to source data.

Usage (repository root):
    python3 review/feldtest_mittweida/20261107/analyze_runs.py \
        ~/race-vision-data/feldtest_mittweida/20261107

Definitions follow review/manual_linda_status/20261028/analyze_existing.py:
executed = outcome `executed` or `no_hit`; CPU/FPS only on telemetry rows with
an increasing analysis frame counter ("progress"); relevance per track from
capture.jsonl (ever `relevant`) and from the final state in tracks_final.jsonl.
"""
from __future__ import annotations

import hashlib
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parent
RUNS = ["20261107T142936-b6ce61", "c855fe15bd1845f08ceca239729d2509", "ba2ae306b1834eddbcd6276f2ca85390"]
RECORDING_PATTERN = re.compile(r"^(\d{4}-\d{2}-\d{2})_(\d{2})-(\d{2})-(\d{2})-(\d{6})\.mp4$")

provenance: list[dict] = []


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    raw = path.read_bytes()
    provenance.append({"path": str(path), "bytes": len(raw), "sha256": sha256(raw)})
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


def read_json(path: Path) -> dict:
    raw = path.read_bytes()
    provenance.append({"path": str(path), "bytes": len(raw), "sha256": sha256(raw)})
    return json.loads(raw)


def stat(values) -> dict | None:
    values = sorted(v for v in values if isinstance(v, (int, float)))
    if not values:
        return None
    return {"n": len(values), "mean": round(statistics.mean(values), 3), "median": round(statistics.median(values), 3),
            "p95": round(values[min(len(values) - 1, int(.95 * (len(values) - 1)))], 3),
            "min": round(values[0], 3), "max": round(values[-1], 3)}


def parse_utc(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def recordings_index(lines: list[str]) -> list[dict]:
    """Segment list from recordings.txt (ls -la --time-style=full-iso)."""
    items = []
    for line in lines:
        parts = line.split()
        if not parts:
            continue
        name = parts[-1]
        m = RECORDING_PATTERN.match(name)
        if not m:
            continue
        day, hh, mm, ss, us = m.groups()
        start = datetime.fromisoformat(f"{day}T{hh}:{mm}:{ss}.{us}+00:00")
        items.append({"file": name, "start_utc": iso(start), "_start": start, "bytes": int(parts[4])})
    items.sort(key=lambda r: r["_start"])
    return items


def locate(recordings: list[dict], wall: datetime) -> dict | None:
    chosen = None
    for r in recordings:
        if r["_start"] <= wall:
            chosen = r
        else:
            break
    if chosen is None:
        return None
    return {"file": chosen["file"], "offset_s": round((wall - chosen["_start"]).total_seconds(), 3)}


def numeric_relation(a: str, b: str) -> str:
    """Relation between two consecutive leader numbers of a timeline."""
    if a == b:
        return "same"
    if a.isdigit() and b.isdigit():
        if a.endswith(b) or b.endswith(a):
            return "suffix"          # type 318 -> 18 (partial number)
        if a.startswith(b) or b.startswith(a):
            return "prefix"          # type 32 -> 322 (completion / partial number)
        if len(a) == len(b) and sum(x != y for x, y in zip(a, b)) == 1:
            return "one_digit"       # type 109 -> 409 (one-digit correction)
    return "other"


def analyze_run(root: Path, rid: str, recordings: list[dict]) -> tuple[dict, list[dict], list[dict], list[dict]]:
    run = root / "runs" / rid
    meta = read_json(run / "run.json")
    events = read_jsonl(run / "events.jsonl")
    jobs = read_jsonl(run / "jobs.jsonl")
    attempts = read_jsonl(run / "attempts.jsonl")
    capture = read_jsonl(run / "capture.jsonl")
    tracks = read_jsonl(run / "tracks_final.jsonl")
    telemetry = read_jsonl(run / "telemetry.jsonl")

    started = parse_utc(meta["started_at"])
    run_started = next((e for e in events if e["type"] == "run_started"), None)
    run_ended = next((e for e in events if e["type"] == "run_ended"), None)
    media_start = min((e["media_time"] for e in events if e["type"] == "track_started"), default=None)
    media_end = run_ended["media_time"] if run_ended else None

    # media time -> wall clock: offset from telemetry rows with live_edge while connected
    offsets = []
    for row in telemetry:
        if row.get("live_edge") and row["source"].get("connected") and row["analysis"]["frames"] > 0:
            offsets.append(parse_utc(row["time"]).timestamp() - row["live_edge"])
    media_offset = statistics.median(offsets) if offsets else None

    def wall(media_time: float) -> datetime | None:
        if media_offset is None or media_time is None:
            return None
        return datetime.fromtimestamp(media_offset + media_time, timezone.utc)

    connected = [r for r in telemetry if r["source"].get("connected")]
    progress = [b for a, b in zip(telemetry, telemetry[1:]) if b["analysis"]["frames"] > a["analysis"]["frames"]]
    executed = [j for j in jobs if j["outcome"] in ("executed", "no_hit")]

    decisions = defaultdict(list)  # track -> relevance sequence
    capture_at = {}  # (media_time rounded to ms, track) -> relevance, as the job rows record media_time
    for row in capture:
        for tid, d in row["decisions"].items():
            decisions[int(tid)].append(d["relevance"])
            capture_at[(round(row["media_time"], 3), int(tid))] = d["relevance"]
    ever_relevant = {tid for tid, rel in decisions.items() if "relevant" in rel}

    readings = [e for e in events if e["type"] == "bib_reading"]
    plausible_events = [e for e in events if e["type"] == "bib_plausible"]
    resets = [e for e in events if e["type"] == "track_identity_reset"]

    def bib(t):
        return t.get("bib") or {}

    def relevance(t):
        return (t.get("capture") or {}).get("relevance") or "undocumented"

    plausible = [t for t in tracks if bib(t).get("status") == "plausible"]
    relevant_final = [t for t in tracks if relevance(t) == "relevant"]
    leaders = Counter(str(bib(t).get("leader")) for t in plausible)

    plausible_rows, cases, worklist = [], [], []
    for t in plausible:
        b = bib(t)
        first_plausible = next((x for x in t.get("bib_timeline", []) if x.get("status") == "plausible"), None)
        known = first_plausible["known_at"] if first_plausible else b.get("known_at")
        w = wall(known) if known is not None else None
        row = {"run_id": rid, "track_id": t["track_id"], "number": str(b.get("leader")),
               "digits": len(str(b.get("leader"))), "readings": b.get("readings"), "attempts": b.get("attempts"),
               "first_seen": t["first_seen"], "last_seen": t["last_seen"], "plausible_known_at": known,
               "seconds_first_seen_to_plausible": round(known - t["first_seen"], 3) if known is not None else None,
               "relevance_final": relevance(t), "ever_relevant": t["track_id"] in ever_relevant,
               "role": t.get("role"), "lifecycle": t.get("lifecycle"),
               "wall_utc": iso(w) if w else None, "recording": locate(recordings, w) if w else None}
        plausible_rows.append(row)
        # timeline: leader changes
        seq = [x for x in t.get("bib_timeline", []) if x.get("leader")]
        changes = []
        for a, c in zip(seq, seq[1:]):
            if a["leader"] != c["leader"]:
                changes.append({"from": a["leader"], "to": c["leader"], "relation": numeric_relation(str(a["leader"]), str(c["leader"])),
                                "known_at": c["known_at"], "status_after": c["status"]})
        partial_links = [(c["number"], c.get("partial_of")) for c in b.get("candidates", []) if c.get("partial_of")]
        if changes or partial_links:
            cases.append({"run_id": rid, "track_id": t["track_id"], "final": str(b.get("leader")), "changes": changes,
                          "candidates": [[c["number"], c["frames"], round(c["support"], 3), c.get("partial_of", [])] for c in b.get("candidates", [])],
                          "timeline": [[x["known_at"], x.get("leader"), x["status"]] for x in t.get("bib_timeline", [])]})

    # sighting worklist: all plausible tracks plus relevant tracks without a number (longest first)
    for row in plausible_rows:
        worklist.append({**{k: row[k] for k in ("run_id", "track_id", "number", "relevance_final", "wall_utc", "recording")},
                         "media_time": row["plausible_known_at"], "kind": "plausible"})
    missing = sorted((t for t in relevant_final if bib(t).get("status") != "plausible"),
                     key=lambda t: t["last_seen"] - t["first_seen"], reverse=True)
    for t in missing[:40]:
        mt = (t["first_seen"] + t["last_seen"]) / 2
        w = wall(mt)
        worklist.append({"run_id": rid, "track_id": t["track_id"], "number": None, "relevance_final": "relevant",
                         "wall_utc": iso(w) if w else None, "recording": locate(recordings, w) if w else None,
                         "media_time": round(mt, 3), "kind": "relevant_without_plausible",
                         "bib_status": bib(t).get("status", "no_attempt"), "span_s": round(t["last_seen"] - t["first_seen"], 3)})

    numbers_multi = {n: c for n, c in leaders.items() if c > 1}
    summary = {
        "metadata": {k: meta[k] for k in ("run_id", "source_id", "source_url", "started_at", "width", "height", "source_fps", "mode", "config_version", "connection_id")},
        "version": meta.get("version"), "extractor": meta.get("extractor"),
        "capture_regions": {"areas": len(meta["capture_regions"]["areas"]),
                            "direction": [bool(a.get("direction")) for a in meta["capture_regions"]["areas"]],
                            "angle_tolerance": [a.get("angle_tolerance") for a in meta["capture_regions"]["areas"]]},
        "time": {"started_utc": meta["started_at"], "ended_utc": run_ended["recorded_at"] if run_ended else None,
                 "end_reason": run_ended.get("reason") if run_ended else None,
                 "media_start": media_start, "media_end": media_end,
                 "media_duration_s": round(media_end - media_start, 3) if media_start is not None and media_end is not None else None,
                 "media_zero_utc": iso(datetime.fromtimestamp(media_offset, timezone.utc)) if media_offset else None,
                 "media_offset_spread_s": round(max(offsets) - min(offsets), 3) if offsets else None},
        "source": {"frames_received_max": max((r["source"]["frames_received"] for r in telemetry), default=0),
                   "frames_replaced_max": max((r["source"]["frames_replaced"] for r in telemetry), default=0),
                   "fps_received": stat([r["source"]["fps_received"] for r in progress]),
                   "connected_rows": len(connected), "rows_connected_without_frames": sum(1 for r in connected if r["source"]["fps_received"] == 0 and r["analysis"]["frames"] > 0)},
        "analysis": {"frames_max": max((r["analysis"]["frames"] for r in telemetry), default=0),
                     "progress_samples": len(progress),
                     "fps": stat([r["analysis"]["fps"] for r in progress]),
                     "lag_s": stat([r["analysis"]["lag_s"] for r in progress]),
                     "rate_skipped_max": max((r["analysis"].get("rate_skipped", 0) for r in telemetry), default=0)},
        "resources": {"host_cpu_percent": stat([r["resources"]["host"]["cpu_percent"] for r in progress]),
                      "process_cpu_percent": stat([r["resources"]["process"]["cpu_percent"] for r in progress]),
                      "host_memory_percent_max": max((r["resources"]["host"]["memory_percent"] for r in telemetry), default=None),
                      "process_rss_max_bytes": max((r["resources"]["process"]["memory_rss_bytes"] for r in telemetry), default=0)},
        "jobs": {"total": len(jobs), "executed": len(executed), "outcomes": dict(Counter(j["outcome"] for j in jobs)),
                 "kinds_executed": dict(Counter(j["kind"] for j in executed)),
                 "queue_wait_s": stat([j["started_at"] - j["created_at"] for j in executed]),
                 "service_s": stat([j.get("service_s") for j in executed]),
                 "finish_minus_frame_s": stat([j["processed_at"] - j["media_time"] for j in executed]),
                 "max_pending": max((sum(r["jobs"]["pending"].values()) for r in telemetry), default=0),
                 "executed_capture_states": dict(Counter(capture_at.get((round(j["media_time"], 3), j["track_id"]), "missing") for j in executed))},
        "attempts": {"total": len(attempts), "status": dict(Counter(a.get("status") for a in attempts)),
                     "with_evidence": sum(1 for a in attempts if a.get("evidence"))},
        "readings": {"events": len(readings), "distinct_numbers": len({r["number"] for r in readings}),
                     "score": stat([r["score"] for r in readings]),
                     "reasons": dict(Counter(r.get("reason") for r in readings))},
        "tracks": {"total": len(tracks), "lifecycle": dict(Counter(t.get("lifecycle") for t in tracks)),
                   "role": dict(Counter(t.get("role") for t in tracks)),
                   "relevance_final": dict(Counter(relevance(t) for t in tracks)),
                   "ever_relevant": len(ever_relevant),
                   "bib_status": dict(Counter(bib(t).get("status", "no_attempt") for t in tracks)),
                   "span_s": stat([t["last_seen"] - t["first_seen"] for t in tracks]),
                   "span_s_relevant": stat([t["last_seen"] - t["first_seen"] for t in relevant_final]),
                   "identity_resets": len(resets), "reset_reasons": dict(Counter(e.get("reason") for e in resets))},
        "plausible": {"tracks": len(plausible), "events": len(plausible_events), "distinct_numbers": len(leaders),
                      "by_relevance_final": dict(Counter(relevance(t) for t in plausible)),
                      "ever_relevant": sum(1 for t in plausible if t["track_id"] in ever_relevant),
                      "digits": dict(Counter(len(str(bib(t).get("leader"))) for t in plausible)),
                      "numbers_on_multiple_tracks": numbers_multi,
                      "seconds_first_seen_to_plausible": stat([r["seconds_first_seen_to_plausible"] for r in plausible_rows]),
                      "readings_per_plausible_track": stat([bib(t).get("readings") for t in plausible]),
                      "numbers": sorted(leaders)},
        "relevant_tracks": {"final_relevant": len(relevant_final),
                            "with_plausible": sum(1 for t in relevant_final if bib(t).get("status") == "plausible"),
                            "bib_status": dict(Counter(bib(t).get("status", "no_attempt") for t in relevant_final)),
                            "role": dict(Counter(t.get("role") for t in relevant_final))},
    }
    return summary, plausible_rows, cases, worklist


def logger_summary(root: Path) -> dict:
    rows = read_jsonl(root / "runs.jsonl")
    snapshots = sorted((root / "status").glob("*.json"))
    manifest = read_json(root / "MANIFEST.json")
    return {"manifest": manifest, "timeline": rows, "snapshots": len(snapshots),
            "first_snapshot": snapshots[0].name if snapshots else None, "last_snapshot": snapshots[-1].name if snapshots else None}


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    root = Path(sys.argv[1]).expanduser()
    recordings = recordings_index((root / "recordings.txt").read_text(encoding="utf-8").splitlines())
    provenance.append({"path": str(root / "recordings.txt"), "bytes": (root / "recordings.txt").stat().st_size,
                       "sha256": sha256((root / "recordings.txt").read_bytes())})
    day_segments = [r for r in recordings if r["file"].startswith("2026-11-07_")]
    metrics, plausible, cases, worklist = {}, [], [], []
    for rid in RUNS:
        s, p, c, w = analyze_run(root, rid, recordings)
        metrics[rid] = s
        plausible += p
        cases += c
        worklist += w
    result = {
        "generated_at": iso(datetime.now(timezone.utc)),
        "source_protocol_dir": str(root),
        "recordings_2026_11_07": {"segments": len(day_segments), "bytes": sum(r["bytes"] for r in day_segments),
                                  "first_start_utc": day_segments[0]["start_utc"] if day_segments else None,
                                  "last_start_utc": day_segments[-1]["start_utc"] if day_segments else None},
        "logger": logger_summary(root),
        "runs": metrics,
    }
    (OUT / "technical-metrics.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / "plausible-tracks.json").write_text(json.dumps(plausible, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / "bib-timeline-cases.json").write_text(json.dumps(cases, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / "sighting-worklist.json").write_text(json.dumps(worklist, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / "input-manifest.json").write_text(json.dumps(provenance, indent=1) + "\n", encoding="utf-8")
    for rid, s in metrics.items():
        print(rid, "frames", s["analysis"]["frames_max"], "fps", s["analysis"]["fps"] and s["analysis"]["fps"]["mean"],
              "tracks", s["tracks"]["total"], "relevant", s["relevant_tracks"]["final_relevant"], "plausible", s["plausible"]["tracks"],
              "relevant+plausible", s["relevant_tracks"]["with_plausible"], "resets", s["tracks"]["identity_resets"])
    print("cases", len(cases), "worklist", len(worklist))
    return 0


if __name__ == "__main__":
    sys.exit(main())
