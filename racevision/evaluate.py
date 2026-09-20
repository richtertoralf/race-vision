"""Was die automatische Athlete-Einstufung auf bestaetigten Zielläufen leistet.

    python3 -m racevision.evaluate \\
      --labels    debug/m3a-labels/m2.1-full-crosslauf-braunsdorf.labels.json \\
      --summaries /home/tori/race-vision/debug/m2.1-full-crosslauf-braunsdorf.tracks.jsonl

Der Umfang dieser Ground Truth
------------------------------

Das ist der wichtigste Satz dieses Moduls:

    Die menschlichen Label sind Ground Truth fuer **bestaetigte Zielläufe**,
    nicht fuer saemtliche Athleten im Video.

Gesichtet wurde entlang der Ziellinie. Wer dort durchlaeuft, wurde beurteilt.
Wer im Hintergrund joggt, sich warmlaeuft, eine Runde vorher vorbeikommt oder
am Bildrand vorbeizieht, wurde in aller Regel **nicht** beurteilt -- auch dann
nicht, wenn er ein Athlet ist.

Daraus folgt unmittelbar, was sich rechnen laesst und was nicht:

**Recall laesst sich rechnen.** Von den bestaetigten Zielläufen ist bekannt,
dass es Athleten sind. Wie viele davon hat die Heuristik ``athlete`` genannt?
Das ist eine ehrliche Zahl.

**Precision laesst sich nicht rechnen.** Ein automatisch als ``athlete``
eingestufter Track ohne menschliches Urteil ist **kein** False Positive. Er ist
ein Track, den niemand angesehen hat. Ihn als Fehler zu zaehlen, wuerde die
Heuristik fuer etwas bestrafen, das gar nicht geprueft wurde -- und die Zahl
waere umso schlechter, je mehr echte Athleten ausserhalb des Ziels im Bild
sind.

Messbar sind nur die Faelle, in denen ein Mensch hingesehen und widersprochen
hat: ``human_role == not_athlete`` bei automatisch ``athlete``. Das sind
belegte Fehlklassifikationen, aber sie ergeben keine Precision -- dafuer
fehlt der Nenner.

``missing_athletes`` aus der Sichtung ist die dritte Groesse: Zielläufe, zu
denen es ueberhaupt keinen Track gab. Das waere ein Fehler der Erkennung oder
des Trackings, nicht der Rolleneinstufung.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from . import groundtruth as gt
from .roles import ALL_ROLES

SCOPE = "confirmed_finish_passages"
SCOPE_TEXT = (
    "bestaetigte Zielläufe -- nicht saemtliche Athleten im Video"
)


def load_summaries(path: str) -> dict[int, dict]:
    summaries: dict[int, dict] = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                record = json.loads(line)
                summaries[int(record["track_id"])] = record
    return summaries


def evaluate(labels: dict[int, gt.Label], summaries: dict[int, dict]) -> dict:
    """Stellt die Zahlen zusammen, die diese Ground Truth hergibt."""
    finishers = {t: l for t, l in labels.items() if l.human_role == gt.ATHLETE}
    rejected = {t: l for t, l in labels.items() if l.human_role == gt.NOT_ATHLETE}
    unclear = {t: l for t, l in labels.items() if l.human_role == gt.UNCLEAR}

    present = {t: summaries[t] for t in finishers if t in summaries}
    absent = sorted(set(finishers) - set(summaries))

    by_role: dict[str, list[int]] = {role: [] for role in ALL_ROLES}
    by_state: dict[str, int] = {}
    for track_id, summary in present.items():
        by_role.setdefault(str(summary.get("role", "unknown")), []).append(track_id)
        state = str(summary.get("state", "?"))
        by_state[state] = by_state.get(state, 0) + 1

    confirmed = {
        t: s for t, s in present.items() if s.get("state") == "confirmed"
    }
    # Ein bestaetigter Zielläufer, dessen Spur nur 'provisional' geblieben
    # ist, ist ein Fehler der **Bestaetigung**, nicht der Rolleneinstufung.
    # Die beiden duerfen sich nicht gegenseitig die Zahlen faerben.
    provisional = sorted(set(present) - set(confirmed))
    hits = [t for t in confirmed if confirmed[t].get("role") == "athlete"]
    misses = [t for t in confirmed if confirmed[t].get("role") != "athlete"]

    contradicted = [
        t for t in rejected
        if t in summaries and summaries[t].get("role") == "athlete"
    ]

    return {
        "scope": SCOPE,
        "finishers": len(finishers),
        "track_present": len(present),
        "track_absent": absent,
        "by_state": by_state,
        "by_role": {role: sorted(ids) for role, ids in by_role.items() if ids},
        "confirmed": len(confirmed),
        "provisional": provisional,
        "hits": sorted(hits),
        "misses": sorted(misses),
        "recall": len(hits) / len(confirmed) if confirmed else None,
        "rejected": len(rejected),
        "contradicted": sorted(contradicted),
        "unclear": len(unclear),
    }


def report(result: dict, labels: dict[int, gt.Label], summaries: dict[int, dict],
           meta: dict) -> None:
    print()
    print("Umfang dieser Ground Truth")
    print(f"  Bedeutung                 {SCOPE_TEXT}")
    print(f"  Kennung                   {SCOPE}")
    print("  Gesichtet wurde entlang der Ziellinie. Wer dort durchlief, wurde")
    print("  beurteilt; wer im Hintergrund lief, in aller Regel nicht.")
    if meta.get("provenance"):
        provenance = meta["provenance"]
        print(f"  Quelle                    {provenance.get('ground_truth_file')}")
        print(f"    sha256                  {provenance.get('ground_truth_sha256')}")
        if provenance.get("direct_session"):
            print(f"    direkt gesichtet        {provenance['direct_session']} "
                  f"({provenance.get('direct_coverage') or 'teilweise'})")
        for entry in provenance.get("migrated_from", []):
            print(f"    migriert aus            {entry['source_review_video']}: "
                  f"{entry['migrated']}")
    origins: dict[str, int] = {}
    for label in labels.values():
        origins[label.origin] = origins.get(label.origin, 0) + 1
    print("  Herkunft der Label        "
          + ", ".join(f"{k} {v}" for k, v in sorted(origins.items())))

    print()
    print("Bestaetigte Zielläufe")
    print(f"  menschlich 'athlete'      {result['finishers']}")
    print(f"  davon mit Track           {result['track_present']}")
    if result["track_absent"]:
        print(f"  ohne Track in dieser Ausgabe {len(result['track_absent'])}: "
              + ", ".join(str(t) for t in result["track_absent"][:20]))
    else:
        print("  ohne Track                0")
    for state, count in sorted(result["by_state"].items()):
        print(f"    Lebenszyklus '{state}'{'':>4s}{count:4d}")

    if result["provisional"]:
        print()
        print("Bestaetigte Zielläufe, deren Track nur vorlaeufig blieb")
        print("  Das ist ein Fehler der M2.1-Bestaetigung, nicht der Rolle.")
        for track_id in result["provisional"]:
            summary = summaries[track_id]
            evidence = summary.get("confirmation_evidence", {})
            print(f"    Track {track_id:<6d} {summary.get('duration', 0):5.1f} s, "
                  f"{summary.get('number_of_detections', 0):3d} Beobachtungen, "
                  f"Continuity {evidence.get('continuity', 0):.2f}, "
                  f"mittlere Confidence {evidence.get('mean_confidence', 0):.2f}")

    print()
    print("Automatische Rolle dieser bestaetigten Zielläufe")
    for role in ALL_ROLES:
        ids = result["by_role"].get(role, [])
        if ids:
            print(f"  {role:12s}{len(ids):5d}")
    print(f"  {'zusammen':12s}{result['track_present']:5d}")

    print()
    print("Recall der Athlete-Einstufung auf bestaetigten Zielläufen")
    print(f"  Grundmenge                {result['confirmed']} "
          f"(bestaetigte Zielläufe mit confirmed Track)")
    print(f"  automatisch 'athlete'     {len(result['hits'])}")
    print(f"  verfehlt                  {len(result['misses'])}")
    if result["recall"] is not None:
        print(f"  Recall                    {result['recall']:.1%}")

    if result["misses"]:
        print()
        print("False Negatives der Athlete-Einstufung")
        rows = []
        for track_id in result["misses"]:
            summary = summaries[track_id]
            rows.append((
                float(summary.get("max_bbox_size", [0, 0])[1]),
                track_id, summary.get("role", "?"),
                float(summary.get("role_score", 0.0)),
                float(summary.get("duration", 0.0)),
                int(summary.get("number_of_detections", 0)),
            ))
        rows.sort(reverse=True)
        print("    Track  auto-Rolle    Score   Dauer   Beob.   max Boxhoehe")
        for height, track_id, role, score, duration, count in rows:
            print(f"  {track_id:7d}  {role:12s}{score:6.2f} {duration:7.1f}s "
                  f"{count:6d}   {height:7.0f} px")

    print()
    print("Was hier NICHT gerechnet wird")
    print("  Keine Precision. Ein automatisch als 'athlete' eingestufter Track")
    print("  ohne menschliches Urteil ist kein False Positive -- er ist ein")
    print("  Track, den niemand angesehen hat. Der Nenner fehlt.")
    if result["contradicted"]:
        print()
        print(f"  Belegte Fehlklassifikationen (Mensch sagt 'not_athlete', "
              f"Automatik 'athlete'): {len(result['contradicted'])}")
        for track_id in result["contradicted"]:
            summary = summaries[track_id]
            print(f"    Track {track_id:<6d} Score {summary.get('role_score', 0):.2f}, "
                  f"{summary.get('duration', 0):.1f} s, "
                  f"{summary.get('number_of_detections', 0)} Beobachtungen")
        print("  Das sind belegte Fehler, aber keine Precision: gezaehlt werden")
        print("  kann nur, wo ein Mensch hingesehen hat.")
    if result["unclear"]:
        print(f"  {result['unclear']} Tracks stehen auf 'unclear' und gehen in "
              f"keine Quote ein.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m racevision.evaluate",
        description=(
            "Misst den Recall der automatischen Athlete-Einstufung auf "
            "menschlich bestaetigten Zielläufen. Rechnet ausdruecklich keine "
            "Precision -- die Ground Truth deckt nur die Ziellinie ab."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--labels", required=True, help="Labeldatei aus racevision.migrate")
    parser.add_argument("--summaries", required=True, help="Track-Zusammenfassungen des Laufs")
    parser.add_argument("--json", default=None, help="Ergebnis zusaetzlich als JSON schreiben")
    return parser


def run(args: argparse.Namespace) -> int:
    labels, payload = gt.read_labels(args.labels)
    summaries = load_summaries(args.summaries)
    result = evaluate(labels, summaries)
    print()
    print(f"Lauf  {payload.get('target_run')}")
    report(result, labels, summaries, payload)
    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump(
                {"target_run": payload.get("target_run"),
                 "provenance": payload.get("provenance"), **result},
                handle, ensure_ascii=False, indent=2,
            )
            handle.write("\n")
        print()
        print(f"JSON  {args.json}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    except gt.GroundTruthError as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
