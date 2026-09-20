"""Menschliche Label eines M2-Laufs auf den M2.1-Lauf derselben Szene heben.

    python3 -m racevision.migrate \\
      --ground-truth /home/tori/race-vision/review/track_ground_truth.json \\
      --target-run   debug/m2.1-A-crosslauf-sport.mp4 \\
      --observations /home/tori/race-vision/debug/m2.1-A-crosslauf-sport.jsonl \\
      --summaries    /home/tori/race-vision/debug/m2.1-A-crosslauf-sport.tracks.jsonl \\
      --from         debug/m2-A-crosslauf-sport.mp4 \\
      --out          debug/m3a-labels/m2.1-A-crosslauf-sport.labels.json

Warum es das braucht: ein Teil der Sichtung fand an M2-Debugvideos statt.
Diese Laeufe sind aelter als der Track-Lebenszyklus und tragen kein Feld
``state``; die M3a-Bedingung ``state == confirmed`` laesst sich dort gar nicht
pruefen. Die Urteile selbst sind trotzdem gueltig -- sie gelten einer Person,
nicht einem Dateiformat.

M2.1 hat am Detektor, an der Duplikatpruefung und am Tracker nichts geaendert,
nur den Lebenszyklus ergaenzt. Dieselbe Szene liefert deshalb dieselben
Erkennungen, Zahl fuer Zahl -- nur die Track-Kennungen koennen anders vergeben
sein. Genau dafuer speichert M2.2 zu jedem Urteil Zeitpunkt, Bildnummer und
Box: als Identitaetsanker.

Uebertragen wird ausschliesslich **eins zu eins und vollstaendig eindeutig**.
Was nicht eindeutig ist, wird nicht uebertragen, sondern als ``unresolved``
gemeldet. Keine Naechster-Nachbar-Suche, keine grosszuegige IoU, keine
Vermutung ueber aehnliche Kennungen.

Uebertragen wird das **Track-Label**, nicht der Bewertungszeitpunkt. Aus
"M2 Track 17 ist ein Athlet" wird "M2.1 Track 22 ist ein Athlet" -- fuer den
ganzen Track. Wo M3a danach seine Kandidatenframes hernimmt, entscheidet es
selbst; der Anker ist Nachweis, kein Vorschlag.

Geschrieben wird eine eigene Datei im M3a-Arbeitsbaum. Die
Ground-Truth-Datei des Original-Checkouts wird nur gelesen.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone

from . import groundtruth as gt


def load_observations(path: str) -> dict[int, list[dict]]:
    from .m3a import load_observations as _load

    return _load(path)


def load_states(path: str) -> tuple[dict[int, str], dict[int, str]]:
    """Lebenszyklus und automatische Rolle je Track des Ziel-Laufs."""
    states: dict[int, str] = {}
    roles: dict[int, str] = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            track_id = int(record["track_id"])
            states[track_id] = str(record.get("state", "?"))
            roles[track_id] = str(record.get("role", "unknown"))
    return states, roles


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m racevision.migrate",
        description=(
            "Hebt menschliche Track-Label aus aelteren M2-Sichtungen streng "
            "eindeutig auf den M2.1-Lauf derselben Szene. Schreibt eine eigene "
            "Labeldatei und veraendert die Ground Truth nicht."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--ground-truth", required=True, help="M2.2-Datei, nur lesend")
    parser.add_argument(
        "--target-run", required=True,
        help="Debugvideo des Ziel-Laufs, z.B. debug/m2.1-A-crosslauf-sport.mp4",
    )
    parser.add_argument("--observations", required=True, help="Beobachtungen des Ziel-Laufs")
    parser.add_argument("--summaries", required=True, help="Zusammenfassungen des Ziel-Laufs")
    parser.add_argument(
        "--from", dest="sources", action="append", default=[],
        help="Debugvideo einer Sichtung, deren Label uebertragen werden "
             "(mehrfach moeglich)",
    )
    parser.add_argument("--out", required=True, help="zu schreibende Labeldatei")
    parser.add_argument(
        "--tolerance", type=float, default=gt.MATCH_TOLERANCE_PX,
        help="erlaubte Boxabweichung in Pixeln; absichtlich winzig",
    )
    parser.add_argument("--quiet", action="store_true")
    return parser


def run(args: argparse.Namespace) -> int:
    digest_before = gt.file_digest(args.ground_truth)
    observations = load_observations(args.observations)
    states, roles = load_states(args.summaries)

    # 1. Direkte Urteile: am Ziel-Lauf selbst gesichtet.
    direct: dict[int, gt.Label] = {}
    direct_session: dict = {}
    sessions = gt.sessions_in(args.ground_truth)
    if args.target_run in sessions:
        direct, direct_session = gt.load_session(args.ground_truth, args.target_run)
        problems = gt.verify(direct, observations)
        if problems:
            raise gt.GroundTruthError(
                f"Die direkten Bewertungen aus '{args.target_run}' gehoeren nicht "
                f"zu dieser Lauf-Ausgabe. Es wird nichts zurechtgebogen.\n  "
                + "\n  ".join(problems[:10])
            )

    labels: dict[int, gt.Label] = dict(direct)
    unresolved: list[gt.Unresolved] = []
    per_source: list[dict] = []

    # 2. Migrierte Urteile: an einem aelteren Lauf derselben Szene gesichtet.
    for source in args.sources:
        source_labels, source_session = gt.load_session(args.ground_truth, source)
        migrated, open_cases = gt.migrate(
            source_labels,
            source_review_video=source,
            target_run=args.target_run,
            target_observations=observations,
            target_states=states,
            existing=labels,
            tolerance=args.tolerance,
        )
        labels.update(migrated)
        unresolved.extend(open_cases)
        duplicates = [c for c in open_cases if c.is_duplicate]
        per_source.append({
            "source_review_video": source,
            "coverage": source_session.get("coverage"),
            "source_video_recorded": source_session.get("source_video"),
            "labels_in_source": len(source_labels),
            "migrated": len(migrated),
            "already_labelled": len(duplicates),
            "unresolved": len(open_cases) - len(duplicates),
        })

    digest_after = gt.file_digest(args.ground_truth)
    if digest_before != digest_after:
        raise gt.GroundTruthError(
            "Die Ground-Truth-Datei hat sich waehrend des Laufs geaendert. "
            "Ergebnis verworfen -- bitte wiederholen."
        )

    provenance = {
        "ground_truth_file": os.path.abspath(args.ground_truth),
        "ground_truth_sha256": digest_before,
        "read_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "target_observations": os.path.abspath(args.observations),
        "target_summaries": os.path.abspath(args.summaries),
        "direct_session": args.target_run if direct else None,
        "direct_coverage": direct_session.get("coverage") if direct else None,
        "migrated_from": per_source,
        "match_tolerance_px": args.tolerance,
    }
    gt.write_labels(args.out, args.target_run, labels, unresolved, provenance)

    if not args.quiet:
        report(args, labels, direct, unresolved, per_source, states, roles, digest_before)
    return 0


def report(args, labels, direct, unresolved, per_source, states, roles, digest) -> None:
    migrated = {k: v for k, v in labels.items() if v.origin == gt.MIGRATED}
    print()
    print(f"Ziel-Lauf   {args.target_run}")
    print(f"Ground Truth {os.path.abspath(args.ground_truth)}")
    print(f"  sha256    {digest}")
    print()
    print("Label")
    print(f"  direkt am Ziel-Lauf gesichtet   {len(direct)}")
    for source in per_source:
        print(f"  aus {source['source_review_video']}")
        print(f"    Bewertungen dort              {source['labels_in_source']}")
        print(f"    davon migriert                {source['migrated']}")
        print(f"    schon am Ziel bewertet        {source['already_labelled']}")
        print(f"    nicht migriert                {source['unresolved']}")
        recorded = source.get("source_video_recorded")
        if recorded:
            print(f"    dort vermerkte Quelle         {recorded}")
    print(f"  zusammen                        {len(labels)}")
    by_role: dict[str, int] = {}
    for label in labels.values():
        key = f"{label.human_role} ({label.origin})"
        by_role[key] = by_role.get(key, 0) + 1
    for key, count in sorted(by_role.items()):
        print(f"    {key:30s}{count:4d}")

    if migrated:
        print()
        print("Migrierte Tracks: Quelle -> Ziel (Lebenszyklus, automatische Rolle)")
        for target_id in sorted(migrated):
            label = migrated[target_id]
            print(f"  {label.source_review_video.split('/')[-1]:32s} "
                  f"T{label.source_track_id:<4d} -> T{target_id:<4d} "
                  f"{states.get(target_id, '?'):11s} {roles.get(target_id, '?')}")

    offen = [c for c in unresolved if not c.is_duplicate]
    dubletten = [c for c in unresolved if c.is_duplicate]
    if dubletten:
        print()
        print(f"Bereits am Ziel-Lauf bewertet, nicht noch einmal uebertragen: "
              f"{len(dubletten)}")
    if offen:
        print()
        print("Nicht migriert")
        grouped: dict[str, int] = {}
        for case in offen:
            grouped[case.reason] = grouped.get(case.reason, 0) + 1
        for reason, count in sorted(grouped.items(), key=lambda kv: -kv[1]):
            print(f"  {reason:60s}{count:4d}")
        for case in offen[:20]:
            print(f"    T{case.source_track_id:<4d} {case.human_role:12s} "
                  f"t={case.anchor_t:9.3f} s  {case.reason}")

    print()
    print(f"Labeldatei  {args.out}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    except gt.GroundTruthError as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
