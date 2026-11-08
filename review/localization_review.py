#!/usr/bin/env python3
"""Effektive Athlete-Population fuer ``review/localize_smoke.py``.

Zusammengefuehrt werden die **automatische Rolle**
(``debug/<szene>.tracks.jsonl``) und das **menschliche Urteil** (live-Sitzung
in ``review/track_ground_truth.json`` plus migrierte Labeldateien); beides wird
nur gelesen. Die frueheren Localization-Urteile der Review-Oberflaeche
(``review/localization_ground_truth.json``) bleiben als Daten erhalten; die
Ansicht und ihre Lese-/Schreibschicht wurden mit Issue #86 entfernt
(siehe ``docs/BIB_LOCALIZATION.md``).

Population
----------

Ein Track ist ein *effektiver Athlete*, wenn:

* ein menschliches Urteil ``athlete`` vorliegt (unabhaengig von der
  automatischen Rolle), oder
* kein entscheidendes menschliches Urteil vorliegt (keins, oder ``unclear``)
  und die automatische Rolle ``athlete`` ist.

Ein menschliches ``not_athlete`` schliesst immer aus, auch wenn die
automatische Rolle ``athlete`` war. Ein menschliches ``unclear`` schliesst
**nicht** aus -- es ist kein Nein, nur ein "nicht zuverlaessig zu sagen", und
faellt deshalb auf die automatische Rolle zurueck.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

#: Herkunft eines effektiven Athlete-Tracks -- fuer den Bericht, nicht fuer
#: die Auswahl selbst.
ORIGIN_AUTOMATIC = "automatic"          # automatisch athlete, nicht bewertet (oder 'unclear')
ORIGIN_CONFIRMED = "confirmed"          # automatisch athlete, menschlich bestaetigt
ORIGIN_ADDED = "added_by_human"         # automatisch nicht athlete, menschlich athlete


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Effektive Athlete-Population
# ---------------------------------------------------------------------------


def merge_athlete_population(
    automatic_roles: dict[int, str], human_roles: dict[int, str]
) -> dict[int, dict]:
    """Fuehrt automatische Rolle und menschliches Urteil zur Review-Population.

    ``automatic_roles``  track_id -> automatische Rolle (u. a. 'athlete').
    ``human_roles``      track_id -> 'athlete' | 'not_athlete' | 'unclear'.

    Rueckgabe: track_id -> {"automatic_role", "human_role", "origin"} fuer
    jeden *effektiven* Athlete-Track. Ausgeschlossene und nie-athlete Tracks
    stehen nicht in der Rueckgabe -- sie sind fuer die Localization-Sichtung
    nicht relevant.
    """
    effective: dict[int, dict] = {}
    for track_id in set(automatic_roles) | set(human_roles):
        auto_role = automatic_roles.get(track_id)
        human_role = human_roles.get(track_id)

        if human_role == "athlete":
            origin = ORIGIN_CONFIRMED if auto_role == "athlete" else ORIGIN_ADDED
        elif human_role == "not_athlete":
            continue
        else:
            # kein Urteil oder 'unclear': faellt auf die automatische Rolle
            # zurueck, schliesst nichts aus.
            if auto_role != "athlete":
                continue
            origin = ORIGIN_AUTOMATIC

        effective[track_id] = {
            "automatic_role": auto_role,
            "human_role": human_role,
            "origin": origin,
        }
    return effective


def population_breakdown(effective: dict[int, dict]) -> dict[str, int]:
    """Die vier Kategorien aus der Diskussion, als Zaehlung."""
    counts = {ORIGIN_AUTOMATIC: 0, ORIGIN_CONFIRMED: 0, ORIGIN_ADDED: 0}
    for row in effective.values():
        counts[row["origin"]] += 1
    counts["effective_total"] = len(effective)
    return counts


# ---------------------------------------------------------------------------
# Menschliche Ground Truth zusammenfuehren (live-Sitzung + migrierte Labels)
# ---------------------------------------------------------------------------


def load_human_roles(review_session: dict, migrated_labels_path: Path | None) -> dict[int, str]:
    """Live-Sitzung plus migrierte M2-Urteile, live-Sitzung hat Vorrang.

    Beide Quellen werden nur gelesen. Migrierte Urteile decken Tracks ab, die
    nie in der live-Sitzung selbst landen (die Migration schreibt eine eigene
    Datei, siehe ``docs/BIB_CANDIDATES.md#migration-m2-urteile-auf-m21-heben``).
    In der Praxis sind beide Mengen disjunkt; ueberlappt es doch, gewinnt die
    live-Sitzung, weil sie die tatsaechlich aktiv gepflegte Quelle ist.
    """
    human: dict[int, str] = {}
    if migrated_labels_path is not None and migrated_labels_path.is_file():
        import sys

        root = str(Path(__file__).resolve().parent.parent)
        if root not in sys.path:
            sys.path.insert(0, root)
        from racevision import groundtruth as core_groundtruth

        labels, _ = core_groundtruth.read_labels(str(migrated_labels_path))
        for track_id, label in labels.items():
            human[track_id] = label.human_role

    for key, entry in (review_session.get("tracks") or {}).items():
        role = entry.get("human_role")
        if role:
            human[int(key)] = role
    return human


# ---------------------------------------------------------------------------
# Localization-Smoke-Ausgabe (nur gelesen)
# ---------------------------------------------------------------------------
