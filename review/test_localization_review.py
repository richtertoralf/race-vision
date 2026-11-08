#!/usr/bin/env python3
"""Tests fuer die effektive Athlete-Population (``review/localize_smoke.py``).

    python3 review/test_localization_review.py

Im Mittelpunkt steht die Merge-Regel: menschliches ``athlete``/``not_athlete``
sticht die automatische Rolle, ``unclear`` schliesst nicht aus.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import localization_review as lr  # noqa: E402


class TestPopulationMerge(unittest.TestCase):
    def test_automatisch_athlete_ohne_urteil_zaehlt(self):
        eff = lr.merge_athlete_population({1: "athlete"}, {})
        self.assertIn(1, eff)
        self.assertEqual(eff[1]["origin"], lr.ORIGIN_AUTOMATIC)

    def test_menschlich_bestaetigt(self):
        eff = lr.merge_athlete_population({1: "athlete"}, {1: "athlete"})
        self.assertEqual(eff[1]["origin"], lr.ORIGIN_CONFIRMED)

    def test_menschlich_hinzugefuegt_obwohl_automatisch_nicht_athlete(self):
        eff = lr.merge_athlete_population({1: "unknown"}, {1: "athlete"})
        self.assertIn(1, eff)
        self.assertEqual(eff[1]["origin"], lr.ORIGIN_ADDED)
        self.assertEqual(eff[1]["automatic_role"], "unknown")

    def test_menschlich_ausgeschlossen_trotz_automatisch_athlete(self):
        eff = lr.merge_athlete_population({1: "athlete"}, {1: "not_athlete"})
        self.assertNotIn(1, eff)

    def test_unclear_schliesst_nicht_aus(self):
        """Der Kern der Praezisierung: unclear ist kein Nein."""
        eff = lr.merge_athlete_population({1: "athlete"}, {1: "unclear"})
        self.assertIn(1, eff)
        self.assertEqual(eff[1]["origin"], lr.ORIGIN_AUTOMATIC)

    def test_unclear_allein_macht_keinen_athlete(self):
        """Ohne automatische athlete-Rolle bringt 'unclear' niemanden hinein."""
        eff = lr.merge_athlete_population({1: "spectator"}, {1: "unclear"})
        self.assertNotIn(1, eff)

    def test_automatisch_nicht_athlete_ohne_urteil_bleibt_draussen(self):
        eff = lr.merge_athlete_population({1: "spectator"}, {})
        self.assertNotIn(1, eff)

    def test_breakdown_zaehlt_alle_kategorien(self):
        eff = lr.merge_athlete_population(
            {1: "athlete", 2: "athlete", 3: "unknown"},
            {2: "athlete", 3: "athlete"},
        )
        counts = lr.population_breakdown(eff)
        self.assertEqual(counts["effective_total"], 3)
        self.assertEqual(counts[lr.ORIGIN_AUTOMATIC], 1)
        self.assertEqual(counts[lr.ORIGIN_CONFIRMED], 1)
        self.assertEqual(counts[lr.ORIGIN_ADDED], 1)


class TestLoadHumanRoles(unittest.TestCase):
    def test_live_sitzung_ohne_migrierte_datei(self):
        session = {"tracks": {"5": {"human_role": "athlete"}, "6": {"human_role": "not_athlete"}}}
        roles = lr.load_human_roles(session, None)
        self.assertEqual(roles, {5: "athlete", 6: "not_athlete"})

    def test_fehlende_migrationsdatei_wird_nicht_als_fehler_behandelt(self):
        session = {"tracks": {}}
        roles = lr.load_human_roles(session, Path("/nicht/vorhanden.json"))
        self.assertEqual(roles, {})


if __name__ == "__main__":
    unittest.main()
