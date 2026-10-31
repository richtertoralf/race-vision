#!/usr/bin/env python3
"""BIB-Localization-Smoke-Test: experimentelle Regionsuche auf M3-Material.

    python3 review/localize_smoke.py --m3a debug/m3a-candidates --scene m2.1-B-rollski-sport

Das hier ist **keine** Startnummernerkennung und **kein** trainiertes
BIB-Modell. Es laedt einen vortrainierten, allgemeinen Scene-Text-Detektor
(``doctr``, ``db_mobilenet_v3_large``, nur die Detection-Stufe, kein OCR) und
laesst ihn auf bereits vorhandenem Bildmaterial nach Textregionen suchen.
Sponsorentext, Trikotaufdrucke und andere Fremdtreffer werden bewusst nicht
herausgefiltert -- das ist Teil dessen, was der Smoke-Test zeigen soll.

Was hier **nicht** neu berechnet wird
--------------------------------------

* keine Personenerkennung, kein Tracking -- die Personenboxen kommen
  unveraendert aus den vorhandenen M2.1-Beobachtungen
  (``racevision.m3a.load_observations``),
* keine neue Kandidatenauswahl -- ``racevision.bib.geometry`` und
  ``frame_verdict`` laufen mit genau der Konfiguration, die der vorhandene
  M3-Lauf laut seiner ``meta.config`` verwendet hat,
* kein Eingriff in ``racevision/`` -- alle verwendeten Funktionen sind
  bereits oeffentlich und werden nur gelesen/aufgerufen.

Warum nicht nur die vier M3-Kandidaten je Track
------------------------------------------------

M3 waehlt am Ende drei bis vier zeitlich verteilte Bilder je Track fuer einen
spaeteren Leseversuch. Bei Rollski-Aufnahmen ist die Startnummernweste zwar
gross, aber durch Arm- und Koerperbewegung oft nur wenige Bilder lang frei
sichtbar -- eine Auswahl von vier Bildern kann diese Momente verfehlen, ohne
dass das etwas ueber die Localization selbst aussagt. Deshalb laeuft der
Detektor hier ueber **alle** Bilder, die M3s eigene Groessen-/Rand-/
Confidence-Pruefung (``frame_verdict``) als brauchbar durchlaesst -- nicht nur
ueber die am Ende ausgewaehlten vier. Das ist dieselbe Menge, die M3 intern
als ``usable_frames`` zaehlt, nur dass sie hier tatsaechlich alle verarbeitet
statt auf wenige heruntergewaehlt wird.

Ausgabe
-------

``<m3a-verzeichnis>/<szene>/localization_smoke.jsonl`` -- ein Kopf mit
Metadaten, danach eine Zeile je effektivem Athlete-Track mit Kandidat. Bilder,
in denen der Detektor etwas gefunden hat, sowie die urspruenglichen
M3-Kandidaten (zum Vergleich) werden zusaetzlich als JPG unter
``<szene>/localization_crops/`` abgelegt -- nicht jedes gepruefte Bild, sonst
waeren es bei manchen Tracks ueber siebzig Dateien.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import numpy as np
from PIL import Image

from racevision.bib import BibConfig, crop_box, frame_verdict, geometry
from racevision import m3a as core_m3a
from racevision.video import FrameReader, probe_video

import localization_review as loc_review  # noqa: E402
import groundtruth as review_groundtruth  # noqa: E402

TIME_TOLERANCE = 0.002

#: Curated Menge: nicht jedes geprüfte Bild wird als JPG abgelegt, sondern nur
#: Bilder mit gefundener Region plus die ursprünglichen M3-Kandidaten. Ein
#: harter Deckel verhindert trotzdem, dass ein Ausreißertrack hunderte Dateien
#: erzeugt.
MAX_SAVED_FRAMES_PER_TRACK = 24


def config_from_meta(meta: dict) -> BibConfig:
    cfg = meta.get("config") or {}
    return BibConfig(
        min_height_ratio=cfg.get("min_height_ratio", BibConfig.min_height_ratio),
        min_height_px=cfg.get("min_height_px", BibConfig.min_height_px),
        min_confidence=cfg.get("min_confidence", BibConfig.min_confidence),
        margin=cfg.get("margin", BibConfig.margin),
        reject_side_edge=cfg.get("reject_side_edge", BibConfig.reject_side_edge),
    )


def load_effective_population(scene: str, m3a_root: Path, repo_root: Path) -> dict[int, dict]:
    debug_video = f"debug/{scene}.mp4"
    summaries_path = repo_root / "debug" / f"{scene}.tracks.jsonl"
    auto_roles = {
        track_id: row.get("role")
        for track_id, row in core_m3a.load_summaries(str(summaries_path)).items()
    }

    gt_store = review_groundtruth.GroundTruthStore(repo_root / "review" / "track_ground_truth.json")
    session = gt_store.session(debug_video)

    migrated_path = m3a_root.parent / "m3a-labels" / f"{scene}.labels.json"
    human_roles = loc_review.load_human_roles(session, migrated_path if migrated_path.is_file() else None)

    return loc_review.merge_athlete_population(auto_roles, human_roles)


def usable_observations(
    track_id: int, observations: list[dict], width: int, height: int, cfg: BibConfig
) -> list[dict]:
    """Alle Beobachtungen, die M3s eigene Bildpruefung als brauchbar einstuft.

    Reproduziert exakt die Filterung aus ``bib.profile_observations`` --
    ueber die schon oeffentlichen Funktionen ``geometry``/``frame_verdict``,
    ohne ``racevision/bib.py`` selbst anzufassen oder seine interne
    Kandidaten-Kuerzung (``shortlist``) zu uebernehmen.
    """
    usable = []
    for obs in observations:
        geo = geometry(obs["bbox"], width, height, cfg)
        ok, _ = frame_verdict(geo, obs.get("confidence", 0.0), cfg)
        if ok:
            usable.append(obs)
    return usable


def peak_observation(observations: list[dict]) -> dict | None:
    if not observations:
        return None
    return max(observations, key=lambda o: o["bbox"][3] - o["bbox"][1])


def run(args: argparse.Namespace) -> int:
    repo_root = Path(args.root).resolve()
    m3a_root = Path(args.m3a).resolve()
    scene = args.scene
    scene_dir = m3a_root / scene
    m3a_tracks_path = scene_dir / "tracks.jsonl"
    if not m3a_tracks_path.is_file():
        print(f"Fehler: {m3a_tracks_path} nicht gefunden.", file=sys.stderr)
        return 2

    with m3a_tracks_path.open(encoding="utf-8") as handle:
        meta = json.loads(handle.readline())["meta"]
        m3a_rows = {}
        for line in handle:
            row = json.loads(line)
            if "track_id" in row:
                m3a_rows[int(row["track_id"])] = row

    cfg = config_from_meta(meta)
    width, height = int(meta["width"]), int(meta["height"])
    video_path = meta["video"]

    effective = load_effective_population(scene, m3a_root, repo_root)
    print(f"effektive Athlete-Population: {len(effective)} Tracks", file=sys.stderr)

    observations_path = repo_root / "debug" / f"{scene}.jsonl"
    all_observations = core_m3a.load_observations(str(observations_path))

    with_candidate: dict[int, list[dict]] = {}
    without_candidate: dict[int, dict] = {}

    for track_id in sorted(effective):
        m3a_row = m3a_rows.get(track_id)
        obs = all_observations.get(track_id, [])
        if m3a_row and m3a_row.get("bib_eligible") and m3a_row.get("candidates"):
            usable = usable_observations(track_id, obs, width, height, cfg)
            with_candidate[track_id] = usable
        else:
            peak = peak_observation(obs)
            without_candidate[track_id] = {
                "bib_reason": (m3a_row or {}).get("bib_reason", ""),
                "max_person_height_px": (m3a_row or {}).get("max_person_height_px", 0.0),
                "peak_timestamp": peak["timestamp"] if peak else None,
                "peak_frame": peak["frame"] if peak else None,
            }

    total_frames = sum(len(v) for v in with_candidate.values())
    print(
        f"mit Kandidat: {len(with_candidate)} Tracks, {total_frames} zu pruefende Bilder "
        f"(usable_frames, nicht nur M3-Top-N)",
        file=sys.stderr,
    )
    print(f"ohne Kandidat: {len(without_candidate)} Tracks (Candidate-Selection, nicht gelaufen)", file=sys.stderr)

    print("lade Detektor (doctr, db_mobilenet_v3_large, nur Detection) ...", file=sys.stderr)
    from doctr.models import detection_predictor

    predictor = detection_predictor("db_mobilenet_v3_large", pretrained=True, assume_straight_pages=True)

    m3_candidate_times: dict[int, set] = {
        track_id: {round(c["timestamp"], 3) for c in (m3a_rows.get(track_id) or {}).get("candidates", [])}
        for track_id in with_candidate
    }

    wanted: dict[float, list[tuple[int, dict]]] = {}
    for track_id, obs_list in with_candidate.items():
        for obs in obs_list:
            wanted.setdefault(round(obs["timestamp"], 3), []).append((track_id, obs))

    if wanted:
        times = sorted(wanted)
        start = max(0.0, times[0] - 2.0)
        duration = times[-1] - start + 2.0
        info = probe_video(video_path)
        print(f"dekodiere {video_path} von {start:.1f}s ueber {duration:.1f}s ...", file=sys.stderr)
        frames_iter = iter(FrameReader(info, start=start, duration=duration, cadence=0.0))
    else:
        frames_iter = iter(())

    crops_root = scene_dir / "localization_crops"
    results: dict[int, dict] = {
        track_id: {"track_id": track_id, "tier": "candidate", "frames": [],
                   "frames_considered": len(obs_list), "frames_with_region": 0}
        for track_id, obs_list in with_candidate.items()
    }
    saved_per_track: dict[int, int] = {track_id: 0 for track_id in with_candidate}

    seen = set()
    times_sorted = np.array(sorted(wanted), dtype=np.float64) if wanted else np.array([])
    decoded = 0
    matched = 0
    started = time.perf_counter()
    for frame in frames_iter:
        decoded += 1
        if decoded % 50 == 0:
            print(f"  dekodiert {decoded}  t={frame.timestamp:8.2f}s  getroffen {matched}/{len(wanted)}",
                  file=sys.stderr, end="\r")
        idx = int(np.searchsorted(times_sorted, frame.timestamp))
        for probe in (idx - 1, idx):
            if not 0 <= probe < times_sorted.size:
                continue
            key = float(times_sorted[probe])
            if abs(key - frame.timestamp) > TIME_TOLERANCE or key in seen:
                continue
            seen.add(key)
            matched += 1
            for track_id, obs in wanted[round(key, 3)]:
                box = crop_box(obs["bbox"], width, height, cfg)
                if box is None:
                    continue
                x1, y1, x2, y2 = box
                crop = frame.image[y1:y2, x1:x2]
                regions = []
                try:
                    out = predictor([np.ascontiguousarray(crop)])[0]
                    for item in out.get("words", []):
                        rx1, ry1, rx2, ry2, score = (float(v) for v in item)
                        crop_h, crop_w = crop.shape[:2]
                        bbox_crop = [rx1 * crop_w, ry1 * crop_h, rx2 * crop_w, ry2 * crop_h]
                        bbox_source = [
                            x1 + bbox_crop[0], y1 + bbox_crop[1],
                            x1 + bbox_crop[2], y1 + bbox_crop[3],
                        ]
                        regions.append({
                            "bbox_crop": [round(v, 1) for v in bbox_crop],
                            "bbox_source": [round(v, 1) for v in bbox_source],
                            "detector_score": round(score, 4),
                        })
                except Exception as exc:  # Smoke-Test: ein Bild darf scheitern, der Lauf nicht.
                    print(f"  Warnung: Detektor fehlgeschlagen bei Track {track_id} t={key}: {exc}",
                          file=sys.stderr)

                is_m3_candidate = round(key, 3) in m3_candidate_times.get(track_id, set())
                frame_row = {
                    "timestamp": round(float(obs["timestamp"]), 3),
                    "frame": obs.get("frame"),
                    "is_m3_candidate": is_m3_candidate,
                    "regions": regions,
                    "crop": None,
                }
                if regions:
                    results[track_id]["frames_with_region"] += 1

                # Die urspruenglichen M3-Kandidaten werden immer gespeichert,
                # unabhaengig vom Deckel -- sonst kann die Deckelung genau die
                # spaeten, meist groessten M3-Kandidaten verdraengen, wenn
                # viele fruehe Bilder desselben Tracks schon eine (vielleicht
                # winzige) Region gefunden haben. Es sind hoechstens vier je
                # Track, das sprengt den Deckel nicht nennenswert.
                save = is_m3_candidate or (
                    bool(regions) and saved_per_track[track_id] < MAX_SAVED_FRAMES_PER_TRACK
                )
                if save:
                    folder = crops_root / f"track-{track_id:04d}"
                    folder.mkdir(parents=True, exist_ok=True)
                    name = f"t{obs['timestamp']:09.3f}.jpg"
                    path = folder / name
                    Image.fromarray(crop).save(path, quality=90)
                    frame_row["crop"] = f"track-{track_id:04d}/{name}"
                    saved_per_track[track_id] += 1

                results[track_id]["frames"].append(frame_row)
    print(file=sys.stderr)
    print(f"fertig: {decoded} Bilder dekodiert, {matched}/{len(wanted)} getroffen, "
          f"{time.perf_counter() - started:.1f}s", file=sys.stderr)

    for track_id, info_row in without_candidate.items():
        results[track_id] = {"track_id": track_id, "tier": "none", **info_row}

    out_path = scene_dir / "localization_smoke.jsonl"
    with out_path.open("w", encoding="utf-8") as handle:
        handle.write(json.dumps({"meta": {
            "scene": scene,
            "video": video_path,
            "width": width, "height": height,
            "detector": "doctr:db_mobilenet_v3_large:detection_only",
            "generated_at": loc_review.now_iso(),
            "effective_population": len(effective),
            "with_candidate": len(with_candidate),
            "without_candidate": len(without_candidate),
        }}, ensure_ascii=False) + "\n")
        for track_id in sorted(results):
            handle.write(json.dumps(results[track_id], ensure_ascii=False) + "\n")

    print(f"geschrieben: {out_path}", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scene", required=True)
    parser.add_argument("--m3a", required=True, help="Ausgabeverzeichnis eines M3a-Laufs (racevision.m3a --out)")
    parser.add_argument("--root", default=str(ROOT), help="Original-Checkout mit debug/ und review/")
    return parser


if __name__ == "__main__":
    raise SystemExit(run(build_parser().parse_args()))
