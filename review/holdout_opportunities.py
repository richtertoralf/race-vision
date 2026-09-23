#!/usr/bin/env python3
"""Beobachtungsgelegenheiten der im Holdout-Review als relevant beurteilten Tracks.

    .venv/bin/python review/holdout_opportunities.py

Relevant heisst wie im Report: Person ``athlete`` und BIB mindestens
``visible`` (``holdout_review.USABLE_BIB``). Fuer jeden solchen Track wird aus
den unveraenderten Rohbeobachtungen von ``holdout_v1`` gezaehlt:

* Trackdauer (erste bis letzte Beobachtung),
* Beobachtungen (Detektionsrate des Laufs, 10 Hz),
* davon M3-taugliche Beobachtungen (unveraenderte Bildregel ``frame_verdict``
  mit der Konfiguration des Laufs, ohne Rollen- und Lifecycle-Filter),
* Zeitfenster zwischen erster und letzter tauglicher Beobachtung,
* Quellbilder in diesem Fenster (Bildrate des Quellvideos),
* von M3 tatsaechlich ausgewaehlte Crops.

Reine Auswertung vorhandener Daten; keine Detektion, keine Inferenz. Ergebnis
als Markdown fuer ``docs/HOLDOUT_V1.md``.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO_ROOT))

import holdout_review as hr  # noqa: E402
from holdout_review_sample import load_observations, load_scene, run_config, usable  # noqa: E402

METRICS = (
    ("duration", "Trackdauer (s)"),
    ("observations", "Beobachtungen (10 Hz)"),
    ("usable", "davon M3-tauglich"),
    ("window", "taugliches Zeitfenster (s)"),
    ("source_frames", "Quellbilder im Fenster"),
    ("m3a_crops", "von M3 gewaehlte Crops"),
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--review-dir", default=str(hr.DEFAULT_REVIEW_DIR))
    args = parser.parse_args()

    review = hr.ReviewSet(Path(args.review_dir))
    manifest = review.data
    judgements = json.loads((review.directory / "judgements.json").read_text(encoding="utf-8"))["items"]
    run_dir = REPO_ROOT / manifest["run_dir"]
    sources = {v["id"]: v for v in json.loads(
        (REPO_ROOT / "artifacts/holdout-v1-sources.json").read_text(encoding="utf-8"))["videos"]}

    rows: dict[str, list[dict]] = defaultdict(list)
    cache: dict[str, tuple] = {}
    for item in manifest["items"]:
        answers = judgements.get(item["item_id"], {}).get("answers", {})
        if not (answers.get("person") == "athlete" and answers.get("bib") in hr.USABLE_BIB):
            continue
        scene = item["scene"]
        if scene not in cache:
            meta, tracks = load_scene(run_dir, scene)
            cache[scene] = (meta, {t["track_id"]: t for t in tracks},
                            load_observations(run_dir / "raw" / f"{scene}.jsonl"))
        meta, tracks, observations = cache[scene]
        obs = sorted(observations[item["track_id"]], key=lambda o: o["timestamp"])
        cfg = run_config(meta)
        good = [o for o in obs if usable(o, meta["width"], meta["height"], cfg)]
        num, den = (int(x) for x in sources[item["source"]]["avg_frame_rate"].split("/"))
        window = good[-1]["timestamp"] - good[0]["timestamp"] if good else 0.0
        rows[item["source"]].append({
            "stratum": item["stratum"],
            "duration": obs[-1]["timestamp"] - obs[0]["timestamp"],
            "observations": len(obs),
            "usable": len(good),
            "window": window,
            "source_frames": window * num / den,
            "m3a_crops": len(tracks[item["track_id"]].get("candidates", [])),
        })

    out = []
    for source, group in sorted(rows.items()):
        strata = defaultdict(int)
        for row in group:
            strata[row["stratum"]] += 1
        out += [f"**{source}** – {len(group)} relevante Tracks ({dict(strata)})", "",
                "| Größe | Min | Q1 | Median | Q3 | Max |", "|---|---:|---:|---:|---:|---:|"]
        for key, label in METRICS:
            values = sorted(r[key] for r in group)
            q1, _, q3 = statistics.quantiles(values, n=4) if len(values) > 3 else (values[0],) * 3
            out.append(f"| {label} | {values[0]:.1f} | {q1:.1f} | {statistics.median(values):.1f} | "
                       f"{q3:.1f} | {values[-1]:.1f} |")
        out += ["", f"Taugliches Fenster < 1 s: {sum(r['window'] < 1 for r in group)}, "
                    f"< 3 s: {sum(r['window'] < 3 for r in group)}; "
                    f"Trackdauer < 3 s: {sum(r['duration'] < 3 for r in group)}; "
                    f"ohne M3-Crops: {sum(r['m3a_crops'] == 0 for r in group)}", ""]
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
