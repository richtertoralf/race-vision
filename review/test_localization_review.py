#!/usr/bin/env python3
"""Tests fuer die effektive Athlete-Population und die Localization-Review-
Persistenz (BIB-Localization-Smoke-Test).

    python3 review/test_localization_review.py

Im Mittelpunkt steht die Merge-Regel: menschliches ``athlete``/``not_athlete``
sticht die automatische Rolle, ``unclear`` schliesst nicht aus. Dazu die
Trennung von Ursachen (kein Kandidat vs. keine Region vs. manuelles Urteil)
in der Auswertung.
"""

from __future__ import annotations

import sys
import tempfile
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


class TestLocalizationStore(unittest.TestCase):
    def _store(self) -> tuple[lr.LocalizationStore, Path]:
        tmp = Path(tempfile.mkdtemp()) / "localization_ground_truth.json"
        return lr.LocalizationStore(tmp), tmp

    def test_review_wird_gespeichert_und_wiedergefunden(self):
        store, path = self._store()
        store.set_track_review(
            "debug/m2.1-B-rollski-sport.mp4", 142, "found",
            hit_timestamp=197.024, hit_frame=1234, hit_region_index=0,
        )
        session = store.session("debug/m2.1-B-rollski-sport.mp4")
        self.assertEqual(session["tracks"]["142"]["state"], "found")
        self.assertAlmostEqual(session["tracks"]["142"]["hit_timestamp"], 197.024)

        reloaded = lr.LocalizationStore(path)
        session2 = reloaded.session("debug/m2.1-B-rollski-sport.mp4")
        self.assertEqual(session2["tracks"]["142"]["state"], "found")

    def test_zweite_bewertung_ersetzt_die_erste(self):
        store, _ = self._store()
        store.set_track_review("v.mp4", 1, "not_found")
        store.set_track_review("v.mp4", 1, "not_visible", note="doch nicht")
        session = store.session("v.mp4")
        self.assertEqual(len(session["tracks"]), 1)
        self.assertEqual(session["tracks"]["1"]["state"], "not_visible")
        self.assertEqual(session["tracks"]["1"]["note"], "doch nicht")

    def test_unbekannter_zustand_wird_abgelehnt(self):
        store, _ = self._store()
        with self.assertRaises(ValueError):
            store.set_track_review("v.mp4", 1, "gefunden")

    def test_leere_sitzung_fuer_unbekanntes_video(self):
        store, _ = self._store()
        session = store.session("nie-gesichtet.mp4")
        self.assertEqual(session, {"tracks": {}})


class TestEvaluate(unittest.TestCase):
    """Trennt: kein Kandidat (Candidate-Selection) von keine Region
    (Localization) von der eigentlichen manuellen Bewertung."""

    def _smoke(self, tracks: dict[int, dict]) -> lr.SmokeResults:
        results = lr.SmokeResults(Path("/dev/null"))
        results._loaded = True
        results.tracks = tracks
        return results

    def test_kein_kandidat_wird_getrennt_gezaehlt(self):
        effective = {1: {}, 2: {}}
        smoke = self._smoke({
            1: {"tier": "candidate", "frames": []},
            2: {"tier": "none"},
        })
        result = lr.evaluate(effective, smoke, {"tracks": {}})
        self.assertEqual(result["with_candidate"], 1)
        self.assertEqual(result["without_candidate"], 1)
        self.assertEqual(result["track_ids"]["without_candidate"], [2])

    def test_gefundene_region_zaehlt_als_found_und_kein_false_positive_fuer_den_treffer(self):
        effective = {1: {}}
        smoke = self._smoke({
            1: {
                "tier": "candidate",
                "frames": [
                    {"timestamp": 10.0, "frame": 5, "regions": [{"detector_score": 0.9}]},
                    {"timestamp": 11.0, "frame": 6, "regions": [{"detector_score": 0.4}]},
                ],
            }
        })
        review = {"tracks": {"1": {"state": "found", "hit_timestamp": 10.0, "hit_region_index": 0}}}
        result = lr.evaluate(effective, smoke, review)
        self.assertEqual(result["found"], 1)
        # Der zweite Frame liefert eine Region, die nicht der markierte Treffer
        # ist -- das ist ein False Positive.
        self.assertEqual(len(result["false_positive_regions"]), 1)
        self.assertAlmostEqual(result["false_positive_regions"][0]["timestamp"], 11.0)

    def test_not_visible_macht_jede_region_zum_false_positive(self):
        effective = {1: {}}
        smoke = self._smoke({
            1: {"tier": "candidate", "frames": [
                {"timestamp": 10.0, "frame": 5, "regions": [{"detector_score": 0.9}]},
            ]},
        })
        review = {"tracks": {"1": {"state": "not_visible"}}}
        result = lr.evaluate(effective, smoke, review)
        self.assertEqual(result["not_visible"], 1)
        self.assertEqual(len(result["false_positive_regions"]), 1)

    def test_unbewertete_tracks_gehen_in_keine_quote_ein(self):
        effective = {1: {}, 2: {}}
        smoke = self._smoke({
            1: {"tier": "candidate", "frames": []},
            2: {"tier": "candidate", "frames": []},
        })
        result = lr.evaluate(effective, smoke, {"tracks": {"1": {"state": "found"}}})
        self.assertEqual(result["found"], 1)
        self.assertEqual(result["unreviewed"], 1)
        self.assertEqual(result["reviewed"], 1)

    def test_ohne_smoke_ausgabe_gilt_alles_als_ohne_kandidat(self):
        effective = {1: {}}
        result = lr.evaluate(effective, None, {"tracks": {}})
        self.assertEqual(result["with_candidate"], 0)
        self.assertEqual(result["without_candidate"], 1)


if __name__ == "__main__":
    unittest.main()
