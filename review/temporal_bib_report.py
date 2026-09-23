#!/usr/bin/env python3
"""Evaluate the temporal BIB study v1 with the metrics fixed in docs/TEMPORAL_BIB_V1.md.

    python3 review/temporal_bib_report.py

Reads frames.jsonl of the run, the committed holdout review judgements (track
truth) and, for the ``m3_actual`` strategy, the M3 crops and predictions of
holdout_v1. Writes report.json, report.md and check.html (best hit per track
for a manual plausibility check) next to the run. Standard library only.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent

SCORE_THRESHOLD = 0.10
TORSO_X = (0.20, 0.80)
TORSO_Y = (0.15, 0.70)
CONSECUTIVE_GAP = 0.15  # seconds; neighbouring 10 Hz observations
USABLE_BIB = ("readable", "visible")
PX_BINS = ((0, 100, "<100 px"), (100, 130, "100-130 px"), (130, 160, "130-160 px"),
           (160, 200, "160-200 px"), (200, math.inf, ">=200 px"))


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    if n <= 0:
        return None
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def share(k: int, n: int) -> dict:
    return {"k": k, "n": n, "p": k / n if n else None, "ci95": wilson(k, n)}


def torso_hits(preds: list[dict], width: float, height: float) -> list[dict]:
    """Boxes above the threshold whose centre lies in the torso zone of the crop."""
    hits = []
    for pred in preds:
        if pred["score"] < SCORE_THRESHOLD:
            continue
        x1, y1, x2, y2 = pred["box"]
        cx, cy = (x1 + x2) / 2 / width, (y1 + y2) / 2 / height
        if TORSO_X[0] <= cx <= TORSO_X[1] and TORSO_Y[0] <= cy <= TORSO_Y[1]:
            hits.append(pred)
    return hits


def crop_size(record: dict) -> tuple[float, float]:
    x1, y1, x2, y2 = record["crop_bbox"]
    return x2 - x1, y2 - y1


def spread(items: list, count: int) -> list:
    if len(items) <= count:
        return list(items)
    if count == 1:
        return [items[0]]
    return [items[round(i * (len(items) - 1) / (count - 1))] for i in range(count)]


def min_spacing(items: list[dict], spacing: float) -> list[dict]:
    chosen: list[dict] = []
    for item in items:
        if not chosen or item["timestamp"] - chosen[-1]["timestamp"] >= spacing - 1e-6:
            chosen.append(item)
    return chosen


def quality(items: list[dict], count: int) -> list[dict]:
    ranked = sorted(items, key=lambda r: (-(r["sharpness"] * r["height_px"]), r["timestamp"]))
    return sorted(ranked[:count], key=lambda r: r["timestamp"])


STRATEGIES = {
    "spread4": lambda frames: spread(frames, 4),
    "rate_1hz": lambda frames: min_spacing(frames, 1.0),
    "rate_2hz": lambda frames: min_spacing(frames, 0.5),
    "rate_5hz": lambda frames: min_spacing(frames, 0.2),
    "all_10hz": lambda frames: list(frames),
    "quality4": lambda frames: quality(frames, 4),
    "quality8": lambda frames: quality(frames, 8),
}


def m3_actual(run_dir: Path) -> dict[str, list[dict]]:
    """Actual M3 crops of holdout_v1 with their stored predictions, per item id."""
    predictions = {p["crop"]: p["preds"] for p in
                   json.loads((run_dir / "predictions.json").read_text(encoding="utf-8"))}
    out: dict[str, list[dict]] = {}
    for tracks_file in sorted((run_dir / "crops").glob("*/tracks.jsonl")):
        scene = tracks_file.parent.name
        for line in tracks_file.read_text(encoding="utf-8").splitlines()[1:]:
            track = json.loads(line)
            frames = []
            for cand in track.get("candidates", []):
                key = f"{scene}/{cand['crop']}"
                if key in predictions and cand.get("crop_size"):
                    width, height = cand["crop_size"]
                    frames.append({"timestamp": cand["timestamp"],
                                   "hit": bool(torso_hits(predictions[key], width, height))})
            if frames:
                out[f"{scene}/track-{int(track['track_id']):04d}"] = sorted(frames, key=lambda f: f["timestamp"])
    return out


def run_lengths(frames: list[dict]) -> list[int]:
    """Lengths of consecutive hit runs along the 10 Hz observation sequence.

    Two hits belong to one run only if their observations are neighbours in
    time (gap <= CONSECUTIVE_GAP); a gap in the track ends the run.
    """
    runs: list[int] = []
    current = 0
    previous = None
    for frame in frames:
        adjacent = previous is not None and frame["timestamp"] - previous <= CONSECUTIVE_GAP
        if frame["hit"]:
            if current and adjacent:
                current += 1
            else:
                if current:
                    runs.append(current)
                current = 1
        elif current:
            runs.append(current)
            current = 0
        previous = frame["timestamp"]
    if current:
        runs.append(current)
    return runs


def px_bin(px: float) -> str:
    for low, high, name in PX_BINS:
        if low <= px < high:
            return name
    return PX_BINS[-1][2]


def build(run_dir: Path, holdout_run: Path, judgements: dict) -> tuple[dict, list[dict]]:
    by_item: dict[str, list[dict]] = defaultdict(list)
    for line in (run_dir / "frames.jsonl").read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        width, height = crop_size(record)
        record["hits"] = torso_hits(record["preds"], width, height)
        record["hit"] = bool(record["hits"])
        by_item[record["item_id"]].append(record)

    items = []
    for item_id, records in sorted(by_item.items()):
        answers = judgements.get(item_id, {}).get("answers", {})
        records.sort(key=lambda r: r["timestamp"])
        items.append({
            "item_id": item_id, "source": records[0]["source"], "stratum": records[0]["stratum"],
            "relevant": answers.get("person") == "athlete" and answers.get("bib") in USABLE_BIB,
            "athlete": answers.get("person") == "athlete",
            "layer_a": [r for r in records if r["layer"] == "A"],
            "layer_b": [r for r in records if r["layer"] == "B"],
        })
    actual = m3_actual(holdout_run)

    report: dict = {"strategies": [], "gate": [], "visibility": [], "size": [], "definitions": {
        "hit": f"box score >= {SCORE_THRESHOLD} with centre in torso zone x{TORSO_X} y{TORSO_Y} of the crop",
        "unit": "tracks of the holdout_v1_review sample; relevant = athlete with at least visible BIB",
    }}
    sources = sorted({i["source"] for i in items})

    # 1. Strategies on layer A, per source and truth group.
    for source in sources:
        for relevant in (True, False):
            group = [i for i in items if i["source"] == source and i["relevant"] == relevant and i["layer_a"]]
            for name, pick in list(STRATEGIES.items()) + [("m3_actual", None)]:
                chosen_per_track = []
                for item in group:
                    if name == "m3_actual":
                        if item["item_id"] not in actual:
                            continue
                        chosen = actual[item["item_id"]]
                    else:
                        chosen = pick(item["layer_a"])
                    chosen_per_track.append((item, chosen))
                hits = [c for c in chosen_per_track if any(f["hit"] for f in c[1])]
                first = [next(f["timestamp"] for f in chosen if f["hit"]) - item["layer_a"][0]["timestamp"]
                         for item, chosen in hits if name != "m3_actual"]
                report["strategies"].append({
                    "source": source, "relevant": relevant, "strategy": name,
                    "tracks_with_hit": share(len(hits), len(chosen_per_track)),
                    "mean_attempts": (statistics.mean(len(c) for _, c in chosen_per_track)
                                      if chosen_per_track else None),
                    "median_seconds_to_first_hit": statistics.median(first) if first else None,
                })

    # 2. Gate: all frames of layer A, per stratum.
    for source in sources:
        for stratum in ("reference", "role_blocked", "lifecycle_blocked"):
            for relevant in (True, False):
                group = [i for i in items if i["source"] == source and i["stratum"] == stratum
                         and i["relevant"] == relevant]
                if not group:
                    continue
                frames = [f for i in group for f in i["layer_a"]]
                report["gate"].append({
                    "source": source, "stratum": stratum, "relevant": relevant,
                    "tracks_with_hit": share(sum(any(f["hit"] for f in i["layer_a"]) for i in group), len(group)),
                    "frames_with_hit": share(sum(f["hit"] for f in frames), len(frames)),
                })

    # 3. Visibility along the track: relevant tracks, all layer-A frames.
    for source in sources:
        group = [i for i in items if i["source"] == source and i["relevant"]]
        runs = [length for i in group for length in run_lengths(i["layer_a"])]
        fractions = [sum(f["hit"] for f in i["layer_a"]) / len(i["layer_a"]) for i in group if i["layer_a"]]
        report["visibility"].append({
            "source": source, "tracks": len(group), "hit_runs": len(runs),
            "median_frame_hit_fraction": statistics.median(fractions) if fractions else None,
            "median_run_frames": statistics.median(runs) if runs else None,
            "share_runs_single_frame": (sum(r == 1 for r in runs) / len(runs)) if runs else None,
            "max_run_frames": max(runs) if runs else None,
        })

    # 4. Size: relevant tracks, best frame per pixel band, layers A and B together.
    for source in sources:
        group = [i for i in items if i["source"] == source and i["relevant"]]
        for _, _, name in PX_BINS:
            tracks = [i for i in group if any(px_bin(f["height_px"]) == name for f in i["layer_a"] + i["layer_b"])]
            if not tracks:
                continue
            frames = [f for i in tracks for f in i["layer_a"] + i["layer_b"] if px_bin(f["height_px"]) == name]
            report["size"].append({
                "source": source, "px_bin": name,
                "tracks_with_hit_in_band": share(
                    sum(any(f["hit"] for f in i["layer_a"] + i["layer_b"] if px_bin(f["height_px"]) == name)
                        for i in tracks), len(tracks)),
                "frames_with_hit": share(sum(f["hit"] for f in frames), len(frames)),
            })
    return report, items


def fmt(s: dict) -> str:
    if not s["n"]:
        return "–"
    lo, hi = s["ci95"]
    return f"{s['k']}/{s['n']} ({s['p']:.0%}; {lo:.0%}–{hi:.0%})"


def render(report: dict) -> str:
    lines = ["# Temporale BIB-Studie v1 – Auswertung", "",
             f"Treffer: {report['definitions']['hit']}. Einheit: {report['definitions']['unit']}.", "",
             "## Strategien (Schicht A)", "",
             "| Quelle | Gruppe | Strategie | Tracks mit Treffer | Versuche/Track | Median s bis 1. Treffer |",
             "|---|---|---|---|---:|---:|"]
    for r in report["strategies"]:
        attempts = f"{r['mean_attempts']:.1f}" if r["mean_attempts"] is not None else "–"
        first = f"{r['median_seconds_to_first_hit']:.1f}" if r["median_seconds_to_first_hit"] is not None else "–"
        lines.append(f"| {r['source']} | {'relevant' if r['relevant'] else 'nicht relevant'} | {r['strategy']} | "
                     f"{fmt(r['tracks_with_hit'])} | {attempts} | {first} |")
    lines += ["", "## Rollen-Gate (alle Bilder der Schicht A)", "",
              "| Quelle | Schicht | Gruppe | Tracks mit Treffer | Bilder mit Treffer |", "|---|---|---|---|---|"]
    for r in report["gate"]:
        lines.append(f"| {r['source']} | {r['stratum']} | {'relevant' if r['relevant'] else 'nicht relevant'} | "
                     f"{fmt(r['tracks_with_hit'])} | {fmt(r['frames_with_hit'])} |")
    lines += ["", "## Sichtbarkeit entlang des Tracks (relevante Tracks, Schicht A)", "",
              "| Quelle | Tracks | Treffer-Folgen | Median Anteil Bilder mit Treffer | Median Folgenlänge (Bilder) | Anteil Einzelbild-Folgen | längste Folge |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for r in report["visibility"]:
        def num(v, pct=False):
            return "–" if v is None else (f"{v:.0%}" if pct else f"{v:g}")
        lines.append(f"| {r['source']} | {r['tracks']} | {r['hit_runs']} | {num(r['median_frame_hit_fraction'], True)} | "
                     f"{num(r['median_run_frames'])} | {num(r['share_runs_single_frame'], True)} | {num(r['max_run_frames'])} |")
    lines += ["", "## Größe (relevante Tracks, Schichten A und B)", "",
              "| Quelle | Pixelhöhe | Tracks mit Treffer im Band | Bilder mit Treffer |", "|---|---|---|---|"]
    for r in report["size"]:
        lines.append(f"| {r['source']} | {r['px_bin']} | {fmt(r['tracks_with_hit_in_band'])} | {fmt(r['frames_with_hit'])} |")
    return "\n".join(lines) + "\n"


def check_page(items: list[dict]) -> str:
    """Best-scoring torso hit per track, for a manual plausibility check."""
    rows = []
    for item in items:
        best = None
        for frame in item["layer_a"] + item["layer_b"]:
            for hit in frame["hits"]:
                if best is None or hit["score"] > best[1]["score"]:
                    best = (frame, hit)
        if best is None:
            continue
        frame, hit = best
        width, height = crop_size(frame)
        x1, y1, x2, y2 = hit["box"]
        box = (f"left:{100 * x1 / width:.2f}%;top:{100 * y1 / height:.2f}%;"
               f"width:{100 * (x2 - x1) / width:.2f}%;height:{100 * (y2 - y1) / height:.2f}%")
        label = "relevant" if item["relevant"] else "nicht relevant"
        rows.append(f'<figure><div class="w"><img src="{html.escape(frame["crop"])}"><div class="b" style="{box}"></div></div>'
                    f'<figcaption>{html.escape(item["item_id"])}<br>{label} · {item["stratum"]} · '
                    f'{hit["score"]:.2f} · {frame["height_px"]:.0f} px</figcaption></figure>')
    style = ("body{font:13px system-ui;background:#111;color:#ddd;margin:16px}figure{display:inline-block;margin:6px;"
             "vertical-align:top}.w{position:relative;display:inline-block;line-height:0}img{height:240px}"
             ".b{position:absolute;border:2px solid #f44}figcaption{max-width:260px;font-size:11px}")
    return (f"<!doctype html><meta charset=utf-8><title>Temporale BIB-Studie v1 – Handprüfung</title>"
            f"<style>{style}</style><h1>Bester Treffer je Track</h1>"
            f"<p>Prüffrage je Bild: Trifft die rote Box die BIB der Person in der Bildmitte?</p>{''.join(rows)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run-dir", default=str(HERE / "temporal_runs" / "temporal_v1"))
    parser.add_argument("--review-dir", default=str(HERE / "holdout_reviews" / "holdout_v1_review"))
    args = parser.parse_args()
    run_dir = Path(args.run_dir)
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    judgements = json.loads((Path(args.review_dir) / "judgements.json").read_text(encoding="utf-8"))["items"]
    report, items = build(run_dir, REPO_ROOT / manifest["run_dir"], judgements)
    (run_dir / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    text = render(report)
    (run_dir / "report.md").write_text(text, encoding="utf-8")
    (run_dir / "check.html").write_text(check_page(items), encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
