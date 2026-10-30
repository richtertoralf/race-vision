#!/usr/bin/env python3
"""Waehlt die erste BIB-Box-Annotationsrunde aus bereits vorhandenen M3-Crops.

    python3 review/annotation_worklist.py --m3a debug/m3a-candidates --out review/annotation_worklist.json

Es wird **nichts** neu erkannt oder decodiert ausser den paar Bildern, die fuer
den ergaenzenden Smoke-Test-Pool (siehe unten) Groessen brauchen. Grundlage
sind ausschliesslich die bereits vorhandenen M3a-Laeufe unter ``--m3a``.

Zwei Pools
----------

``m3a_candidate``
    Die reguraeren M3-Kandidaten aus ``<szene>/tracks.jsonl`` -- das, was
    ``racevision.m3a`` fuer jeden ``bib_eligible`` Track tatsaechlich
    ausgewaehlt und als Crop geschrieben hat. Fuer alle acht vorhandenen
    Szenen verfuegbar.

``localization_smoke``
    Zusaetzliche Bilder desselben Tracks aus dem BIB-Localization-Smoke-Test
    (``localize_smoke.py``), die *nicht* schon einer der M3-Kandidaten waren.
    Nur fuer Szenen verfuegbar, in denen ein Smoke-Test gelaufen ist (aktuell
    m2.1-B-rollski-sport). Dient allein dazu, innerhalb weniger Tracks mehr
    zeitliche Vielfalt zu bekommen, nicht um den Pool zu verdoppeln --
    ueberschneidende Zeitpunkte werden deshalb verworfen.

Provenienz -- ehrlich, nicht erfunden
--------------------------------------

Die acht vorhandenen M3a-Laeufe stammen aus einer Pipeline-Version vor
``SourceContext``/``FrameContext`` (siehe ``docs/PIPELINE.md``, Abschnitt
"source/result metadata added ... 2026-09-21"): ``source_context`` und
``frame_context`` stehen in keiner der vorhandenen ``tracks.jsonl``-Dateien.
``source_id``/``run_id`` bleiben deshalb **``null``**, statt etwas zu
erfinden, das nie berechnet wurde. Tatsaechlich vorhanden und hier verwendet:
``video`` (der reale Quellvideopfad aus ``meta.video``), ``scene``,
``track_id``, ``timestamp``, ``frame``. ``crop_bbox`` steht ebenfalls nicht in
den vorhandenen Dateien (nur ``crop_size``); es wird deterministisch ueber die
bereits oeffentliche Funktion ``racevision.bib.crop_box`` aus der
Rohbeobachtung neu berechnet -- keine neue Geometrie, dieselbe Funktion, die
M3a selbst benutzt hat.

Split-Sicherheit -- vorbereitet, nicht entschieden
----------------------------------------------------

Mehrere Szenen koennen aus demselben Quellvideo stammen. Tatsaechlich
vorhandene Ueberschneidungen in diesem Repository::

    crosslauf/finish-live/2026-09-19_09-31-03-941466.mp4
        -> m2.1-A-crosslauf-sport, m2.1-D-crosslauf-dicht,
           m2.1-full-crosslauf-braunsdorf
    rollski/finish-live/2026-09-13_08-38-04-673392.mp4
        -> m2.1-B-rollski-sport, m2.1-C-rollski-publikum,
           m2.1-full-rollski-oederan
    youtube/...Sayda...mp4
        -> m2.1-E-sayda-zieleinlauf, m2.1-F-sayda-dicht

Jeder Eintrag traegt deshalb ``video`` explizit. Ein spaeterer Split muss
danach gruppieren, nicht nach dem Szenennamen -- das entscheidet dieses
Skript nicht, es liefert nur die Grundlage dafuer.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from racevision.bib import crop_box
from racevision import m3a as core_m3a

from localize_smoke import config_from_meta  # noqa: E402

#: Bekannte schwierige Faelle aus der fruehren visuellen Bestandsaufnahme.
#: Werden unabhaengig von der Stratifizierung mit aufgenommen (bis zu zwei
#: Bilder je Track), damit sie nicht dem Zufall der Stichprobe ueberlassen
#: bleiben.
FORCED_HARD_CASES = [
    ("m2.1-A-crosslauf-sport", 43),           # keine BIB sichtbar trotz gutem M3-Kandidat
    ("m2.1-E-sayda-zieleinlauf", 119),        # keine BIB sichtbar, Rueckenansicht
    ("m2.1-C-rollski-publikum", 136),         # Pulk / mehrere Personen im Crop
    ("m2.1-full-crosslauf-braunsdorf", 101),  # Hueftnummer, gefaltet
]

SPORT_KEYWORDS = (("crosslauf", "crosslauf"), ("rollski", "rollski"), ("sayda", "sayda"))


def sport_of(video: str) -> str:
    low = video.lower()
    for needle, label in SPORT_KEYWORDS:
        if needle in low:
            return label
    return "andere"


def discover_scenes(m3a_root: Path) -> list[str]:
    return sorted(
        p.name for p in m3a_root.iterdir()
        if p.is_dir() and (p / "tracks.jsonl").is_file()
    )


def load_m3a_candidate_pool(scene: str, m3a_root: Path) -> tuple[list[dict], dict]:
    scene_dir = m3a_root / scene
    with (scene_dir / "tracks.jsonl").open(encoding="utf-8") as handle:
        meta = json.loads(handle.readline())["meta"]
        rows = [json.loads(line) for line in handle if line.strip()]

    cfg = config_from_meta(meta)
    video = meta["video"]
    width, height = meta["width"], meta["height"]
    sport = sport_of(video)

    pool = []
    for row in rows:
        for candidate in row.get("candidates") or []:
            box = crop_box(candidate["bbox"], width, height, cfg)
            pool.append({
                "scene": scene,
                "track_id": row["track_id"],
                "timestamp": round(float(candidate["timestamp"]), 3),
                "frame": candidate.get("frame"),
                "crop": candidate["crop"],
                "crop_pool": "m3a_candidate",
                "size_bin": candidate.get("size_bin"),
                "video": video,
                "source_id": None,
                "run_id": None,
                "crop_bbox": list(box) if box else None,
                "crop_size": candidate.get("crop_size"),
                "sport": sport,
            })
    return pool, meta


def load_localization_smoke_pool(scene: str, m3a_root: Path, repo_root: Path, meta: dict) -> list[dict]:
    """Zusaetzliche Bilder aus einem gelaufenen Smoke-Test, wo vorhanden.

    Ueberschneidende Zeitpunkte mit dem M3-Kandidaten-Pool werden nicht neu
    aufgenommen -- ``localize_smoke.py`` markiert sie selbst schon als
    ``is_m3_candidate``.
    """
    smoke_path = m3a_root / scene / "localization_smoke.jsonl"
    if not smoke_path.is_file():
        return []

    from PIL import Image

    video = meta["video"]
    sport = sport_of(video)
    cfg = config_from_meta(meta)
    width, height = meta["width"], meta["height"]
    observations = core_m3a.load_observations(str(repo_root / "debug" / f"{scene}.jsonl"))

    pool = []
    with smoke_path.open(encoding="utf-8") as handle:
        next(handle)  # meta-Zeile
        for line in handle:
            row = json.loads(line)
            if row.get("tier") != "candidate":
                continue
            track_id = row["track_id"]
            by_time = {round(o["timestamp"], 3): o for o in observations.get(track_id, [])}
            for frame in row.get("frames", []):
                if frame.get("is_m3_candidate") or not frame.get("crop"):
                    continue
                obs = by_time.get(round(frame["timestamp"], 3))
                if obs is None:
                    continue
                box = crop_box(obs["bbox"], width, height, cfg)
                crop_path = m3a_root / scene / "localization_crops" / frame["crop"]
                try:
                    with Image.open(crop_path) as img:
                        size = list(img.size)
                except OSError:
                    size = None
                pool.append({
                    "scene": scene,
                    "track_id": track_id,
                    "timestamp": round(float(frame["timestamp"]), 3),
                    "frame": frame.get("frame"),
                    "crop": "localization_crops/" + frame["crop"],
                    "crop_pool": "localization_smoke",
                    "size_bin": None,
                    "video": video,
                    "source_id": None,
                    "run_id": None,
                    "crop_bbox": list(box) if box else None,
                    "crop_size": size,
                    "sport": sport,
                })
    return pool


def _image_hash(m3a_root: Path, entry: dict) -> str:
    path = m3a_root / entry["scene"] / entry["crop"]
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_pool(m3a_root: Path, repo_root: Path) -> list[dict]:
    """Sammelt den Pool und dedupliziert doppelt.

    Zwei unabhaengige Faelle von Doppelung sind hier zu unterscheiden, beide
    kommen im vorhandenen Material tatsaechlich vor:

    1. **Derselbe Identitaets-Schluessel** (Szene, Track, Zeitpunkt) taucht
       zweimal auf, z. B. weil ein Bild sowohl im regulaeren M3-Kandidaten-
       Pool als auch im Localization-Smoke-Pool steht.
    2. **Dasselbe Foto unter verschiedener Identitaet**: mehrere Szenen
       koennen aus demselben Quellvideo stammen (etwa eine "benannte" Szene
       und der zugehoerige "full"-Lauf ueber dasselbe Material), und derselbe
       Zeitpunkt bekommt dort unabhaengig vergebene Track-Kennungen. Der
       Szenenname allein verraet das nicht -- nur der tatsaechliche
       Bildinhalt. Deshalb wird hier zusaetzlich der SHA-256 jedes Crops
       gebildet; ein Treffer dedupliziert unabhaengig von Szene/Track.
       Bevorzugt bleibt die Seite aus einer "benannten" Szene, nicht aus
       einem "full"-Lauf -- konsistent mit der manuellen Bereinigung der
       ersten Annotationsrunde. Die verworfene Seite wird als
       ``merged_duplicates`` an der verbleibenden Zeile vermerkt, damit die
       Provenienz nicht verschwindet.
    """
    pool: list[dict] = []
    seen: set[tuple] = set()
    for scene in discover_scenes(m3a_root):
        scene_pool, meta = load_m3a_candidate_pool(scene, m3a_root)
        for entry in scene_pool:
            key = (entry["scene"], entry["track_id"], entry["timestamp"])
            if key in seen:
                continue
            seen.add(key)
            pool.append(entry)
        for entry in load_localization_smoke_pool(scene, m3a_root, repo_root, meta):
            key = (entry["scene"], entry["track_id"], entry["timestamp"])
            if key in seen:
                continue
            seen.add(key)
            pool.append(entry)

    by_hash: dict[str, list[dict]] = {}
    for entry in pool:
        by_hash.setdefault(_image_hash(m3a_root, entry), []).append(entry)

    deduped: list[dict] = []
    for h, group in by_hash.items():
        if len(group) == 1:
            deduped.append(group[0])
            continue
        named = [e for e in group if not e["scene"].startswith("m2.1-full")]
        keep, drop = (named[0], [e for e in group if e is not named[0]]) if named else (group[0], group[1:])
        keep = dict(keep)
        keep["merged_duplicates"] = [
            {"scene": e["scene"], "track_id": e["track_id"], "crop": e["crop"]} for e in drop
        ]
        deduped.append(keep)
    return deduped


def select_worklist(
    pool: list[dict], target_size: int, max_per_track: int, seed: int
) -> list[dict]:
    rng = random.Random(seed)
    by_track: dict[tuple, list[dict]] = {}
    for entry in pool:
        by_track.setdefault((entry["scene"], entry["track_id"]), []).append(entry)
    for entries in by_track.values():
        entries.sort(key=lambda e: e["timestamp"])

    chosen: list[dict] = []
    chosen_keys: set[tuple] = set()
    per_track_count: dict[tuple, int] = {}

    def take(entry: dict, cap: int) -> bool:
        track_key = (entry["scene"], entry["track_id"])
        key = (entry["scene"], entry["track_id"], entry["timestamp"])
        if key in chosen_keys or per_track_count.get(track_key, 0) >= cap:
            return False
        chosen.append(entry)
        chosen_keys.add(key)
        per_track_count[track_key] = per_track_count.get(track_key, 0) + 1
        return True

    # 1. Bekannte schwierige Faelle zuerst, unabhaengig von der Stratifizierung.
    for scene, track_id in FORCED_HARD_CASES:
        entries = by_track.get((scene, track_id), [])
        for entry in entries[:2]:
            entry = dict(entry)
            entry["forced_hard_case"] = True
            take(entry, cap=2)

    # 2. Stratifizierte Fuellung, drei Ebenen verschachtelt: zuerst
    # gleichmaessig ueber die Sportarten, dann *innerhalb* einer Sportart
    # gleichmaessig ueber die Szenen, erst dann ueber die Groessenbins einer
    # Szene. Ohne die Szenen-Ebene wuerde eine grosse "full"-Szene mit vielen
    # Tracks jede Runde staendig gewinnen, nur weil sie mehr Kandidaten pro
    # Groessenbin uebrig hat als eine kleine Szene desselben Sports -- genau
    # das soll die Auswahl nicht proportional zur Rohgroesse machen.
    by_sport: dict[str, dict[str, dict]] = {}
    for entry in pool:
        by_scene = by_sport.setdefault(entry["sport"], {})
        by_bin = by_scene.setdefault(entry["scene"], {})
        by_bin.setdefault(entry.get("size_bin"), []).append(entry)
    for by_scene in by_sport.values():
        for by_bin in by_scene.values():
            for entries in by_bin.values():
                rng.shuffle(entries)

    sports = sorted(by_sport)
    scenes_of = {s: sorted(by_sport[s]) for s in sports}
    bins_of = {
        (s, scene): sorted(by_sport[s][scene], key=lambda b: (b or ""))
        for s in sports for scene in scenes_of[s]
    }

    # Rotierender Zeiger je Sportart, damit jede Szene abwechselnd an der
    # Reihe ist statt eine grosse Szene erst vollstaendig auszuschoepfen.
    scene_cursor: dict[str, int] = {sport: 0 for sport in sports}

    def take_one_from_scene(sport: str, scene: str) -> bool:
        for size_bin in bins_of[(sport, scene)]:
            for entry in by_sport[sport][scene][size_bin]:
                if take(entry, cap=max_per_track):
                    return True
        return False

    def take_one_from_sport(sport: str) -> bool:
        scenes = scenes_of[sport]
        for offset in range(len(scenes)):
            index = (scene_cursor[sport] + offset) % len(scenes)
            scene = scenes[index]
            if take_one_from_scene(sport, scene):
                scene_cursor[sport] = index + 1
                return True
        return False

    progressed = True
    while len(chosen) < target_size and progressed:
        progressed = False
        for sport in sports:
            if len(chosen) >= target_size:
                break
            if take_one_from_sport(sport):
                progressed = True

    chosen.sort(key=lambda e: (e["scene"], e["track_id"], e["timestamp"]))
    return chosen[:target_size]


def run(args: argparse.Namespace) -> int:
    m3a_root = Path(args.m3a).resolve()
    repo_root = Path(args.root).resolve()
    pool = build_pool(m3a_root, repo_root)
    print(f"Gesamtpool: {len(pool)} Bilder ueber "
          f"{len({(e['scene'], e['track_id']) for e in pool})} Tracks", file=sys.stderr)

    worklist = select_worklist(pool, args.target_size, args.max_per_track, args.seed)
    print(f"Arbeitsliste: {len(worklist)} Bilder", file=sys.stderr)

    from collections import Counter
    print("  je Sportart:", dict(Counter(e["sport"] for e in worklist)), file=sys.stderr)
    print("  je Szene:", dict(Counter(e["scene"] for e in worklist)), file=sys.stderr)
    print("  erzwungene Schwierigkeitsfaelle:",
          sum(1 for e in worklist if e.get("forced_hard_case")), file=sys.stderr)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as handle:
        json.dump(
            {
                "version": 1,
                "seed": args.seed,
                "target_size": args.target_size,
                "max_per_track": args.max_per_track,
                "pool_size": len(pool),
                "images": worklist,
            },
            handle, indent=2, ensure_ascii=False,
        )
        handle.write("\n")
    print(f"geschrieben: {out_path}", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--m3a", required=True, help="Ausgabeverzeichnis eines M3a-Laufs (racevision.m3a --out)")
    parser.add_argument("--root", default=str(ROOT), help="Original-Checkout mit debug/")
    parser.add_argument("--out", default=str(HERE / "annotation_worklist.json"))
    parser.add_argument("--target-size", type=int, default=250)
    parser.add_argument("--max-per-track", type=int, default=2)
    parser.add_argument("--seed", type=int, default=20260921, help="fuer reproduzierbare Auswahl")
    return parser


if __name__ == "__main__":
    raise SystemExit(run(build_parser().parse_args()))
