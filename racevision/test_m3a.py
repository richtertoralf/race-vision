"""Tests der BIB-Eignung und der Kandidatenauswahl (M3a).

    python3 -m racevision.test_m3a

Geprueft wird das, was M3a behauptet -- und ausdruecklich nicht mehr:

* die Groesse wird zweifach gemessen, in Pixeln **und** im Verhaeltnis zur
  Bildhoehe, damit 720p und 1080p vergleichbar bleiben,
* ein Bild scheitert am erstbesten Grund, und der Grund wird protokolliert,
* der seitliche Bildrand schliesst aus, der obere und untere nicht,
* ``bib_eligible`` sagt nichts ueber eine Startnummer, nur ueber die Groesse,
* die Auswahl nimmt verschiedene Momente und nicht fuenfmal denselben,
* der Ausschnitt kommt aus dem Originalbild und wird nicht skaliert.

Ohne Video und ohne Modell, wie die uebrigen Tests.
"""

from __future__ import annotations

import os
import unittest

import numpy as np

from .bib import (
    FrameCandidate,
    crop_box,
    frame_verdict,
    geometry,
    geometry_score,
    quality_factor,
    select_candidates,
    sharpness_factor,
    size_bin,
)

from .bib_offline import OfflineBibConfig as BibConfig, profile_track

BREITE, HOEHE = 1280, 720


def _box(hoehe: float, x: float = 400.0, y: float = 100.0, breite: float | None = None):
    breite = hoehe / 2.5 if breite is None else breite
    return [x, y, x + breite, y + hoehe]


def _obs(zeit: float, hoehe: float, confidence: float = 0.9, x: float = 400.0, y: float = 100.0):
    return {
        "timestamp": zeit,
        "bbox": _box(hoehe, x, y),
        "confidence": confidence,
        "frame": int(zeit * 10),
        "state": "confirmed",
    }


def _summary(role: str = "athlete", state: str = "confirmed"):
    return {"state": state, "role": role, "role_score": 0.9}


# ---------------------------------------------------------------------------
# Groesse: Pixel und Verhaeltnis
# ---------------------------------------------------------------------------


class TestGroesse(unittest.TestCase):
    def test_hoehe_in_pixeln_und_als_anteil(self):
        geo = geometry(_box(360.0), BREITE, HOEHE)
        self.assertAlmostEqual(geo.height_px, 360.0)
        self.assertAlmostEqual(geo.height_ratio, 0.5)

    def test_gleiche_person_in_720p_und_1080p_hat_gleiches_verhaeltnis(self):
        """Der eigentliche Grund fuer das Verhaeltnis.

        Dieselbe Person, dieselbe Entfernung, nur eine andere Aufloesung: die
        Pixelzahl steigt, das Verhaeltnis bleibt. Eine Schwelle allein auf
        Pixeln wuerde 1080p faelschlich fuer naeher halten.
        """
        klein = geometry(_box(240.0), 1280, 720)
        gross = geometry(_box(360.0), 1920, 1080)
        self.assertAlmostEqual(klein.height_ratio, gross.height_ratio)
        self.assertNotAlmostEqual(klein.height_px, gross.height_px)

    def test_bins_sind_nur_eine_einteilung(self):
        self.assertEqual(size_bin(0.03), "<5%")
        self.assertEqual(size_bin(0.05), "5-10%")
        self.assertEqual(size_bin(0.199), "10-20%")
        self.assertEqual(size_bin(0.20), "20-30%")
        self.assertEqual(size_bin(0.95), ">50%")


# ---------------------------------------------------------------------------
# Ein einzelnes Bild
# ---------------------------------------------------------------------------


class TestBildEignung(unittest.TestCase):
    def test_grosse_freistehende_person_ist_geeignet(self):
        ok, grund = frame_verdict(geometry(_box(360.0), BREITE, HOEHE), 0.9)
        self.assertTrue(ok)
        self.assertEqual(grund, "geeignet")

    def test_zu_klein_im_bild(self):
        ok, grund = frame_verdict(geometry(_box(72.0), BREITE, HOEHE), 0.9)
        self.assertFalse(ok)
        self.assertEqual(grund, "zu klein im Bild")

    def test_verhaeltnis_reicht_aber_pixel_nicht(self):
        """Ein kleines Bild kann ein gutes Verhaeltnis haben und trotzdem
        zu wenige Pixel tragen -- deshalb beide Schranken."""
        geo = geometry([10, 10, 30, 70], 160, 120)   # 60 px = 50 % der Bildhoehe
        self.assertGreater(geo.height_ratio, 0.4)
        ok, grund = frame_verdict(geo, 0.9)
        self.assertFalse(ok)
        self.assertEqual(grund, "zu wenige Pixel")

    def test_seitlich_angeschnitten_faellt_aus(self):
        """Links und rechts fehlt der Oberkoerper -- und dort sitzt die Nummer."""
        geo = geometry([0.0, 100.0, 140.0, 460.0], BREITE, HOEHE)
        self.assertTrue(geo.touches_left)
        ok, grund = frame_verdict(geo, 0.9)
        self.assertFalse(ok)
        self.assertEqual(grund, "seitlich angeschnitten")

    def test_oben_und_unten_angeschnitten_bleibt_zulaessig(self):
        """Bei einer nahen Person ist der untere Rand der Normalfall."""
        geo = geometry([400.0, 0.0, 560.0, 720.0], BREITE, HOEHE)
        self.assertTrue(geo.touches_top and geo.touches_bottom)
        ok, _ = frame_verdict(geo, 0.9)
        self.assertTrue(ok)

    def test_rand_wird_trotzdem_abgewertet(self):
        cfg = BibConfig()
        frei = geometry(_box(360.0), BREITE, HOEHE)
        unten = geometry([400.0, 360.0, 544.0, 720.0], BREITE, HOEHE)
        self.assertEqual(frei.edge_factor(cfg), 1.0)
        self.assertLess(unten.edge_factor(cfg), 1.0)
        self.assertGreater(geometry_score(frei, 0.9), geometry_score(unten, 0.9))

    def test_unplausible_box_faellt_aus(self):
        breit = geometry([400.0, 100.0, 900.0, 300.0], BREITE, HOEHE)
        ok, grund = frame_verdict(breit, 0.9)
        self.assertFalse(ok)
        self.assertEqual(grund, "unplausibles Seitenverhaeltnis")

    def test_unsichere_erkennung_faellt_aus(self):
        ok, grund = frame_verdict(geometry(_box(360.0), BREITE, HOEHE), 0.2)
        self.assertFalse(ok)
        self.assertEqual(grund, "Detection zu unsicher")

    def test_groesser_ist_besser(self):
        klein = geometry(_box(140.0), BREITE, HOEHE)
        gross = geometry(_box(420.0), BREITE, HOEHE)
        self.assertGreater(geometry_score(gross, 0.9), geometry_score(klein, 0.9))


# ---------------------------------------------------------------------------
# Der ganze Track
# ---------------------------------------------------------------------------


class TestTrackprofil(unittest.TestCase):
    def _heranlaufen(self):
        """Eine Person, die ueber sechs Sekunden von 60 auf 500 px waechst."""
        return [
            _obs(i * 0.1, 60.0 + i * 7.5) for i in range(60)
        ]

    def test_profil_haelt_groesse_und_zeitpunkt_fest(self):
        profil = profile_track(7, self._heranlaufen(), _summary(), BREITE, HOEHE)
        self.assertTrue(profil.bib_eligible)
        self.assertAlmostEqual(profil.max_height_px, 60.0 + 59 * 7.5)
        self.assertGreater(profil.max_height_ratio, 0.6)
        self.assertIn(">50%", profil.bin_first_reached)
        # Der Zeitpunkt, an dem ein Bereich zuerst erreicht wird, muss
        # monoton mit dem Bereich wachsen -- die Person kommt naeher.
        erreicht = profil.bin_first_reached
        self.assertLess(erreicht["5-10%"], erreicht["10-20%"])
        self.assertLess(erreicht["10-20%"], erreicht[">50%"])

    def test_zu_kleiner_track_ist_nicht_geeignet(self):
        beobachtungen = [_obs(i * 0.1, 60.0) for i in range(40)]
        profil = profile_track(7, beobachtungen, _summary(), BREITE, HOEHE)
        self.assertFalse(profil.bib_eligible)
        self.assertIn("zu klein im Bild", profil.reason)
        self.assertEqual(profil.candidates, [])

    def test_eignung_sagt_nichts_ueber_eine_startnummer(self):
        """Der Begriff muss eng bleiben: gross genug, mehr nicht.

        Es gibt in M3a kein Feld, das eine erkannte Nummer behauptet.
        """
        profil = profile_track(7, self._heranlaufen(), _summary(), BREITE, HOEHE)
        ausgabe = profil.to_dict()
        self.assertTrue(ausgabe["bib_eligible"])
        verboten = ("bib_number", "bib_text", "start_number", "startnummer")
        felder = set(ausgabe) | {k for c in ausgabe["candidates"] for k in c}
        for name in verboten:
            self.assertNotIn(name, felder)
        # Was 'bib' heisst, darf nur ueber die Eignung sprechen.
        self.assertEqual(
            {f for f in felder if f.startswith("bib")}, {"bib_eligible", "bib_reason"}
        )

    def test_vorlaeufiger_track_wird_nicht_betrachtet(self):
        profil = profile_track(
            7, self._heranlaufen(), _summary(state="provisional"), BREITE, HOEHE
        )
        self.assertFalse(profil.bib_eligible)
        self.assertEqual(profil.reason, "Track nicht bestaetigt")

    def test_rolle_schrankt_ein_und_sagt_das_auch(self):
        profil = profile_track(
            7, self._heranlaufen(), _summary(role="spectator"), BREITE, HOEHE
        )
        self.assertFalse(profil.bib_eligible)
        self.assertIn("spectator", profil.reason)

    def test_ohne_rollenschranke_zaehlt_nur_die_groesse(self):
        cfg = BibConfig(roles=())
        profil = profile_track(
            7, self._heranlaufen(), _summary(role="spectator"), BREITE, HOEHE, cfg
        )
        self.assertTrue(profil.bib_eligible)

    def test_gruende_werden_gezaehlt(self):
        beobachtungen = [_obs(i * 0.1, 60.0) for i in range(10)]
        beobachtungen += [_obs(1.0 + i * 0.1, 400.0, confidence=0.1) for i in range(10)]
        profil = profile_track(7, beobachtungen, _summary(), BREITE, HOEHE)
        self.assertEqual(profil.reject_reasons["zu klein im Bild"], 10)
        self.assertEqual(profil.reject_reasons["Detection zu unsicher"], 10)


# ---------------------------------------------------------------------------
# Auswahl der Kandidaten
# ---------------------------------------------------------------------------


def _kandidat(zeit: float, hoehe: float, schaerfe: float = 100.0):
    geo = geometry(_box(hoehe), BREITE, HOEHE)
    kandidat = FrameCandidate(
        track_id=1, timestamp=zeit, frame=int(zeit * 10), bbox=tuple(_box(hoehe)),
        confidence=0.9, geometry=geo, geometry_score=geometry_score(geo, 0.9),
    )
    kandidat.sharpness = schaerfe
    return kandidat


class TestAuswahl(unittest.TestCase):
    def test_nimmt_verschiedene_momente(self):
        """Der eigentliche Zweck: nicht fuenfmal dieselbe halbe Sekunde."""
        kandidaten = [_kandidat(i * 0.1, 300.0) for i in range(60)]
        gewaehlt = select_candidates(kandidaten, BibConfig(candidates_per_track=4))
        self.assertEqual(len(gewaehlt), 4)
        abstaende = [
            b.timestamp - a.timestamp for a, b in zip(gewaehlt, gewaehlt[1:])
        ]
        self.assertTrue(all(d >= 1.0 for d in abstaende), abstaende)

    def test_weniger_kandidaten_als_plaetze_bleiben_vollstaendig(self):
        kandidaten = [_kandidat(0.0, 300.0), _kandidat(0.5, 320.0)]
        gewaehlt = select_candidates(kandidaten, BibConfig(candidates_per_track=4))
        self.assertEqual(len(gewaehlt), 2)

    def test_bei_gleicher_zeitlage_gewinnt_das_schaerfere(self):
        kandidaten = [
            _kandidat(0.0, 300.0, schaerfe=10.0),
            _kandidat(0.1, 300.0, schaerfe=900.0),
            _kandidat(2.0, 300.0, schaerfe=900.0),
        ]
        gewaehlt = select_candidates(kandidaten, BibConfig(candidates_per_track=2))
        self.assertAlmostEqual(gewaehlt[0].timestamp, 0.1)

    def test_aufgefuellt_wird_nur_mit_abstand(self):
        """Bleiben Plaetze frei, duerfen sie keine Nachbarbilder bekommen."""
        kandidaten = [_kandidat(t, 300.0) for t in (0.0, 0.05, 0.10, 5.0)]
        gewaehlt = select_candidates(
            kandidaten, BibConfig(candidates_per_track=3, min_spacing=1.0)
        )
        zeiten = [round(k.timestamp, 2) for k in gewaehlt]
        self.assertIn(5.0, zeiten)
        self.assertLessEqual(len(zeiten), 3)
        for a, b in zip(gewaehlt, gewaehlt[1:]):
            self.assertGreaterEqual(b.timestamp - a.timestamp, 1.0)

    def test_schaerfe_wertet_ab_aber_schliesst_nicht_aus(self):
        """Bewegungsunschaerfe ist bei Sportlern die Regel."""
        cfg = BibConfig()
        self.assertAlmostEqual(sharpness_factor(900.0, 900.0, cfg), 1.0)
        self.assertGreaterEqual(sharpness_factor(0.0, 900.0, cfg), cfg.sharpness_floor)
        self.assertLess(sharpness_factor(100.0, 900.0, cfg), 1.0)

    def test_schaerfe_wird_im_track_verglichen(self):
        """Ein absoluter Schwellenwert waere auf anderem Material falsch."""
        self.assertAlmostEqual(
            sharpness_factor(25.0, 100.0), sharpness_factor(2500.0, 10000.0)
        )


# ---------------------------------------------------------------------------
# Der Ausschnitt
# ---------------------------------------------------------------------------


class TestAusschnitt(unittest.TestCase):
    def test_ausschnitt_enthaelt_die_box_mit_kontext(self):
        kasten = crop_box([400.0, 100.0, 544.0, 460.0], BREITE, HOEHE)
        x1, y1, x2, y2 = kasten
        self.assertLessEqual(x1, 400)
        self.assertGreaterEqual(x2, 544)
        self.assertLessEqual(y1, 100)
        self.assertGreaterEqual(y2, 460)

    def test_ausschnitt_bleibt_im_bild(self):
        kasten = crop_box([0.0, 0.0, 144.0, 360.0], BREITE, HOEHE)
        x1, y1, x2, y2 = kasten
        self.assertGreaterEqual(x1, 0)
        self.assertGreaterEqual(y1, 0)
        self.assertLessEqual(x2, BREITE)
        self.assertLessEqual(y2, HOEHE)

    def test_ausschnitt_wird_nicht_skaliert(self):
        """Der Kern der Anforderung: Originalpixel, nichts umgerechnet."""
        bild = np.zeros((HOEHE, BREITE, 3), dtype=np.uint8)
        bild[100:460, 400:544] = 200
        x1, y1, x2, y2 = crop_box([400.0, 100.0, 544.0, 460.0], BREITE, HOEHE)
        ausschnitt = bild[y1:y2, x1:x2]
        self.assertEqual(ausschnitt.shape[0], y2 - y1)
        self.assertEqual(ausschnitt.shape[1], x2 - x1)
        # Und es sind wirklich dieselben Pixel.
        self.assertTrue(np.array_equal(ausschnitt, bild[y1:y2, x1:x2]))

    def test_winzige_box_gibt_keinen_ausschnitt(self):
        self.assertIsNone(crop_box([10.0, 10.0, 10.5, 10.5], BREITE, HOEHE))


# ---------------------------------------------------------------------------
# Die M2.1-Ausgabe wird nur gelesen
# ---------------------------------------------------------------------------


class TestEingabeUnveraendert(unittest.TestCase):
    def test_beobachtungen_werden_nicht_veraendert(self):
        """M3a rechnet nichts neu und schreibt nichts zurueck."""
        beobachtungen = [_obs(i * 0.1, 60.0 + i * 8.0) for i in range(50)]
        vorher = [dict(o) for o in beobachtungen]
        profile_track(3, beobachtungen, _summary(), BREITE, HOEHE)
        self.assertEqual(beobachtungen, vorher)


class TestGroessenleiter(unittest.TestCase):
    """Der Untersuchungsbetrieb: dieselbe Person von klein nach gross."""

    def _herankommen(self):
        return [_obs(i * 0.1, 30.0 + i * 8.0) for i in range(80)]

    def test_je_groessenbereich_hoechstens_ein_bild(self):
        cfg = BibConfig(min_height_ratio=0.04, min_height_px=30.0, ladder=True)
        profil = profile_track(1, self._herankommen(), _summary(), BREITE, HOEHE, cfg)
        gewaehlt = select_candidates(profil.candidates, cfg)
        bereiche = [size_bin(k.geometry.height_ratio) for k in gewaehlt]
        self.assertEqual(len(bereiche), len(set(bereiche)))
        self.assertGreater(len(bereiche), 3)

    def test_leiter_steigt_an(self):
        cfg = BibConfig(min_height_ratio=0.04, min_height_px=30.0, ladder=True)
        profil = profile_track(1, self._herankommen(), _summary(), BREITE, HOEHE, cfg)
        gewaehlt = select_candidates(profil.candidates, cfg)
        hoehen = [k.geometry.height_px for k in gewaehlt]
        self.assertEqual(hoehen, sorted(hoehen))

    def test_innerhalb_eines_bereichs_entscheidet_nicht_die_groesse(self):
        """Sonst saesse jede Sprosse am oberen Rand ihres Bereichs."""
        klein = geometry(_box(80.0), BREITE, HOEHE)
        gross = geometry(_box(140.0), BREITE, HOEHE)
        self.assertEqual(size_bin(klein.height_ratio), size_bin(gross.height_ratio))
        self.assertGreater(geometry_score(gross, 0.9), geometry_score(klein, 0.9))
        self.assertAlmostEqual(quality_factor(gross, 0.9), quality_factor(klein, 0.9))


# ---------------------------------------------------------------------------
# Menschliche Ground Truth (M2.2) als Auswahlgrundlage
# ---------------------------------------------------------------------------


class TestMenschlicheGroundTruth(unittest.TestCase):
    """Der Kern der Aenderung: der Mensch waehlt aus, nicht die Heuristik."""

    def _track(self):
        return [_obs(i * 0.1, 60.0 + i * 8.0) for i in range(60)]

    def _profil(self, human, auto="athlete", state="confirmed", **kwargs):
        cfg = BibConfig(evaluation=True, **kwargs)
        return profile_track(
            1, self._track(), _summary(role=auto, state=state),
            BREITE, HOEHE, cfg, human_role=human,
        )

    def test_mensch_athlete_zaehlt_egal_was_die_heuristik_sagt(self):
        for auto in ("athlete", "unknown", "spectator", "official"):
            with self.subTest(auto=auto):
                profil = self._profil("athlete", auto=auto)
                self.assertTrue(profil.bib_eligible)
                self.assertEqual(profil.selection_source, "human_ground_truth")

    def test_mensch_not_athlete_faellt_aus_obwohl_auto_athlete(self):
        profil = self._profil("not_athlete", auto="athlete")
        self.assertFalse(profil.bib_eligible)
        self.assertIn("not_athlete", profil.reason)

    def test_unclear_faellt_aus(self):
        self.assertFalse(self._profil("unclear").bib_eligible)

    def test_unbewertet_bleibt_im_produktionspfad(self):
        """Ohne Urteil entscheidet die Heuristik -- wie im Livebetrieb."""
        profil = self._profil(None, auto="athlete")
        self.assertTrue(profil.bib_eligible)
        self.assertEqual(profil.selection_source, "automatic_athlete")

    def test_unbewertet_und_auto_kein_athlet_faellt_aus(self):
        profil = self._profil(None, auto="spectator")
        self.assertFalse(profil.bib_eligible)
        self.assertIn("spectator", profil.reason)

    def test_unbewertet_ist_keine_aussage_ueber_die_person(self):
        """Eine Teilsichtung ist kein Fehler.

        ``human_role is None`` heisst, dass niemand hingesehen hat -- und
        nicht, dass die Person kein Sportler sei. Deshalb steht das Urteil
        unveraendert in der Ausgabe und wird nicht zu ``not_athlete``.
        """
        profil = self._profil(None)
        self.assertIsNone(profil.to_dict()["human_role"])

    def test_lifecycle_und_menschliche_rolle_sind_zwei_bedingungen(self):
        profil = self._profil("athlete", state="provisional")
        self.assertFalse(profil.bib_eligible)
        self.assertEqual(profil.reason, "Track nicht bestaetigt")

    def test_automatische_rolle_bleibt_in_der_ausgabe_stehen(self):
        """Nebeneinander, nie ineinander umgerechnet."""
        ausgabe = self._profil("athlete", auto="spectator").to_dict()
        self.assertEqual(ausgabe["role"], "spectator")
        self.assertEqual(ausgabe["human_role"], "athlete")
        self.assertFalse(ausgabe["production_selected"])
        self.assertEqual(ausgabe["selection_source"], "human_ground_truth")


class TestGroundTruthZuordnung(unittest.TestCase):
    """Track-Kennungen sind zwischen Laeufen nicht stabil -- also wird geprueft."""

    def _beobachtungen(self):
        return {1: [_obs(0.5, 300.0), _obs(0.6, 310.0)]}

    def _label(self, obs, **kwargs):
        from .groundtruth import Label

        felder = dict(
            track_id=1, human_role="athlete", anchor_t=0.5,
            anchor_frame=obs[1][0]["frame"], anchor_bbox=tuple(obs[1][0]["bbox"]),
        )
        felder.update(kwargs)
        return {felder["track_id"]: Label(**felder)}

    def test_passende_bewertung_wird_bestaetigt(self):
        from .groundtruth import verify

        obs = self._beobachtungen()
        self.assertEqual(verify(self._label(obs), obs), [])

    def test_abweichende_box_wird_nicht_zurechtgebogen(self):
        from .groundtruth import verify

        obs = self._beobachtungen()
        problems = verify(self._label(obs, anchor_bbox=(0.0, 0.0, 10.0, 20.0)), obs)
        self.assertEqual(len(problems), 1)
        self.assertIn("weicht", problems[0])

    def test_fehlender_zeitpunkt_faellt_auf(self):
        from .groundtruth import verify

        obs = self._beobachtungen()
        problems = verify(self._label(obs, anchor_t=99.0), obs)
        self.assertEqual(len(problems), 1)
        self.assertIn("keine Beobachtung", problems[0])

    def test_unbekannte_sitzung_wird_abgelehnt(self):
        import json
        import tempfile

        from .groundtruth import GroundTruthError, load_session

        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump({"version": 1, "sessions": {"debug/a.mp4": {"tracks": {}}}}, handle)
            pfad = handle.name
        try:
            with self.assertRaises(GroundTruthError):
                load_session(pfad, "debug/b.mp4")
        finally:
            os.unlink(pfad)


# ---------------------------------------------------------------------------
# Migration M2 -> M2.1
# ---------------------------------------------------------------------------


def _ziel(track_id=22, hoehe=300.0, zeit=12.3, state="confirmed"):
    """Ein Ziel-Lauf mit einem Track, der zum Ankerzeitpunkt existiert."""
    beobachtungen = {
        track_id: [
            _obs(zeit - 0.2, hoehe - 20),
            _obs(zeit, hoehe),
            _obs(zeit + 0.2, hoehe + 20),
        ]
    }
    return beobachtungen, {track_id: state}


def _quelle(track_id=17, hoehe=300.0, zeit=12.3, role="athlete"):
    from .groundtruth import Label

    return {
        track_id: Label(
            track_id=track_id, human_role=role, anchor_t=zeit,
            anchor_frame=int(zeit * 10), anchor_bbox=tuple(_box(hoehe)),
            source_review_video="debug/m2-A.mp4",
        )
    }


class TestMigration(unittest.TestCase):
    """Uebertragen wird ein Track-Label -- streng eindeutig oder gar nicht."""

    def _migrate(self, quelle, beobachtungen, states, **kwargs):
        from .groundtruth import migrate

        return migrate(
            quelle, "debug/m2-A.mp4", "debug/m2.1-A.mp4",
            beobachtungen, states, **kwargs,
        )

    def test_eindeutiger_treffer_wird_migriert(self):
        obs, states = _ziel()
        migriert, offen = self._migrate(_quelle(), obs, states)
        self.assertEqual(offen, [])
        self.assertEqual(list(migriert), [22])
        self.assertEqual(migriert[22].human_role, "athlete")

    def test_provenienz_bleibt_erhalten(self):
        """Nicht so tun, als haette der Mensch den M2.1-Track gesichtet."""
        obs, states = _ziel()
        migriert, _ = self._migrate(_quelle(), obs, states)
        ausgabe = migriert[22].to_dict()
        self.assertEqual(ausgabe["label_origin"], "migrated_from_m2")
        self.assertEqual(ausgabe["source_review_video"], "debug/m2-A.mp4")
        self.assertEqual(ausgabe["source_track_id"], 17)
        self.assertEqual(ausgabe["target_run"], "debug/m2.1-A.mp4")
        self.assertEqual(ausgabe["match_method"], "source_time+bbox_exact")
        self.assertIn("review_anchor_t", ausgabe)
        self.assertIn("review_anchor_bbox", ausgabe)

    def test_abweichende_box_verhindert_migration(self):
        obs, states = _ziel()
        migriert, offen = self._migrate(_quelle(hoehe=320.0), obs, states)
        self.assertEqual(migriert, {})
        self.assertIn("Toleranz", offen[0].reason)

    def test_keine_grosszuegige_toleranz(self):
        """Eine um 2 px verschobene Box ist keine Uebereinstimmung."""
        from .groundtruth import Label

        obs, states = _ziel()
        verschoben = tuple(v + 2.0 for v in _box(300.0))
        quelle = {17: Label(track_id=17, human_role="athlete", anchor_t=12.3,
                            anchor_bbox=verschoben)}
        migriert, offen = self._migrate(quelle, obs, states)
        self.assertEqual(migriert, {})
        self.assertEqual(len(offen), 1)

    def test_abweichender_zeitpunkt_verhindert_migration(self):
        obs, states = _ziel()
        migriert, offen = self._migrate(_quelle(zeit=12.4), obs, states)
        self.assertEqual(migriert, {})
        self.assertIn("keine Beobachtung", offen[0].reason)

    def test_mehrdeutigkeit_verhindert_migration(self):
        """Zwei Tracks mit derselben Box zum selben Zeitpunkt -- also keiner."""
        obs, states = _ziel()
        obs[23] = [_obs(12.3, 300.0)]
        states[23] = "confirmed"
        migriert, offen = self._migrate(_quelle(), obs, states)
        self.assertEqual(migriert, {})
        self.assertIn("mehrdeutig", offen[0].reason)
        self.assertEqual(sorted(offen[0].candidates), [22, 23])

    def test_nicht_bestaetigter_zieltrack_verhindert_migration(self):
        obs, states = _ziel(state="provisional")
        migriert, offen = self._migrate(_quelle(), obs, states)
        self.assertEqual(migriert, {})
        self.assertIn("nicht confirmed", offen[0].reason)

    def test_vorhandenes_gleiches_urteil_wird_als_dublette_gemeldet(self):
        """Still verschwinden darf keine Bewertung -- auch keine doppelte."""
        from .groundtruth import Label

        obs, states = _ziel()
        vorhanden = {22: Label(track_id=22, human_role="athlete", anchor_t=12.3)}
        migriert, offen = self._migrate(_quelle(), obs, states, existing=vorhanden)
        self.assertEqual(migriert, {})
        self.assertEqual(len(offen), 1)
        self.assertTrue(offen[0].is_duplicate)

    def test_widersprechende_bewertung_verhindert_migration(self):
        from .groundtruth import Label

        obs, states = _ziel()
        vorhanden = {22: Label(track_id=22, human_role="not_athlete", anchor_t=12.3)}
        migriert, offen = self._migrate(_quelle(), obs, states, existing=vorhanden)
        self.assertEqual(migriert, {})
        self.assertIn("widerspricht", offen[0].reason)
        self.assertFalse(offen[0].is_duplicate)

    def test_zwei_quelltracks_auf_ein_ziel_ist_mehrdeutig(self):
        obs, states = _ziel()
        quelle = _quelle(17)
        quelle.update(_quelle(18))
        migriert, offen = self._migrate(quelle, obs, states)
        self.assertEqual(len(migriert), 1)
        self.assertEqual(len(offen), 1)
        self.assertIn("beansprucht", offen[0].reason)

    def test_not_athlete_wird_ebenfalls_migriert(self):
        """Auch ein Nein ist ein Urteil und geht nicht verloren."""
        obs, states = _ziel()
        migriert, offen = self._migrate(_quelle(role="not_athlete"), obs, states)
        self.assertEqual(migriert[22].human_role, "not_athlete")


# ---------------------------------------------------------------------------
# Der Review Anchor ist kein BIB-Zeitpunkt
# ---------------------------------------------------------------------------


class TestReviewAnchor(unittest.TestCase):
    """Ein menschliches Urteil gilt dem Track, nicht dem angeklickten Bild."""

    def _herankommen(self):
        # 8,0 s bei 80 px bis 15,8 s bei 620 px -- geklickt wird bei 12,3 s.
        return [_obs(8.0 + i * 0.1, 80.0 + i * 7.0) for i in range(78)]

    def test_auswahl_bevorzugt_den_ankerzeitpunkt_nicht(self):
        cfg = BibConfig(evaluation=True)
        profil = profile_track(
            1, self._herankommen(), _summary(role="unknown"), BREITE, HOEHE, cfg,
            human_role="athlete",
        )
        gewaehlt = select_candidates(profil.candidates, cfg)
        zeiten = [k.timestamp for k in gewaehlt]
        self.assertTrue(profil.bib_eligible)
        # Der Anker liegt bei 12,3 s. Gewaehlt wird ueber das ganze brauchbare
        # Fenster -- davor und danach. Der Klick bekommt keinen Vorzug.
        self.assertTrue(any(t < 12.3 for t in zeiten), zeiten)
        self.assertTrue(any(t > 12.3 for t in zeiten), zeiten)
        # Und das groesste Bild liegt spaeter als der Klick, weil die Person
        # danach noch naeher kommt.
        groesstes = max(gewaehlt, key=lambda k: k.geometry.height_px)
        self.assertGreater(groesstes.timestamp, 12.3)

    def test_der_ganze_track_ist_suchraum(self):
        """Nicht nur ein Fenster um den Anker."""
        cfg = BibConfig(evaluation=True, min_height_ratio=0.04, min_height_px=30.0)
        profil = profile_track(
            1, self._herankommen(), _summary(), BREITE, HOEHE, cfg,
            human_role="athlete",
        )
        self.assertLess(profil.usable_first, 12.3)
        self.assertGreater(profil.usable_last, 12.3)
        zeiten = [k.timestamp for k in profil.candidates]
        self.assertTrue(any(t < 12.3 for t in zeiten))
        self.assertTrue(any(t > 12.3 for t in zeiten))

    def test_auswahl_kennt_den_anker_gar_nicht(self):
        """Die Auswahl bekommt ihn nicht einmal zu sehen."""
        import inspect

        from . import bib

        quelle = inspect.getsource(bib)
        self.assertNotIn("anchor", quelle)
        # bib.py kennt die Ground Truth ueberhaupt nicht, nur eine Rolle als
        # Zeichenkette. Damit kann der Bewertungszeitpunkt die Auswahl nicht
        # einmal versehentlich erreichen.
        self.assertNotIn("groundtruth", quelle)
        self.assertNotIn("anchor", str(inspect.signature(bib.profile_observations)))


# ---------------------------------------------------------------------------
# Produktionspfad und Evaluationsschicht
# ---------------------------------------------------------------------------


class TestProduktionUndEvaluation(unittest.TestCase):
    """Im Livebetrieb gibt es keinen Menschen -- also darf nichts davon abhaengen."""

    def _track(self):
        return [_obs(i * 0.1, 60.0 + i * 8.0) for i in range(60)]

    def test_ohne_ground_truth_laeuft_der_produktionspfad(self):
        profil = profile_track(1, self._track(), _summary(), BREITE, HOEHE)
        self.assertTrue(profil.bib_eligible)
        self.assertTrue(profil.production_selected)
        self.assertEqual(profil.selection_source, "automatic_athlete")
        self.assertIsNone(profil.to_dict()["human_role"])

    def test_evaluationsschicht_aendert_den_produktionspfad_nicht(self):
        ohne = profile_track(1, self._track(), _summary(), BREITE, HOEHE)
        mit = profile_track(
            1, self._track(), _summary(), BREITE, HOEHE,
            BibConfig(evaluation=True), human_role="athlete",
        )
        self.assertEqual(ohne.production_selected, mit.production_selected)
        self.assertEqual(
            [c.timestamp for c in ohne.candidates],
            [c.timestamp for c in mit.candidates],
        )

    def test_production_selected_ignoriert_das_menschliche_urteil(self):
        for human in (None, "athlete", "not_athlete", "unclear"):
            with self.subTest(human=human):
                profil = profile_track(
                    1, self._track(), _summary(role="athlete"), BREITE, HOEHE,
                    BibConfig(evaluation=True), human_role=human,
                )
                self.assertTrue(profil.production_selected)

    def test_gruppen_werden_nicht_vermischt(self):
        cfg = BibConfig(evaluation=True)
        referenz = profile_track(
            1, self._track(), _summary(role="unknown"), BREITE, HOEHE, cfg,
            human_role="athlete",
        )
        exploration = profile_track(
            2, self._track(), _summary(role="athlete"), BREITE, HOEHE, cfg,
        )
        self.assertEqual(referenz.selection_source, "human_ground_truth")
        self.assertEqual(exploration.selection_source, "automatic_athlete")

    def test_leere_rollenliste_heisst_alle_rollen(self):
        """Und nicht 'keine' -- das hat schon einmal eine Leiter geflutet."""
        profil = profile_track(
            1, self._track(), _summary(role="spectator"), BREITE, HOEHE,
            BibConfig(roles=()),
        )
        self.assertTrue(profil.production_selected)

    def test_produktionspfad_laesst_sich_ganz_abschalten(self):
        cfg = BibConfig(production=False, evaluation=True)
        ohne_urteil = profile_track(
            2, self._track(), _summary(role="athlete"), BREITE, HOEHE, cfg
        )
        mit_urteil = profile_track(
            1, self._track(), _summary(role="athlete"), BREITE, HOEHE, cfg,
            human_role="athlete",
        )
        self.assertFalse(ohne_urteil.production_selected)
        self.assertIsNone(ohne_urteil.selection_source)
        self.assertEqual(mit_urteil.selection_source, "human_ground_truth")

    def test_menschliches_nein_sticht_die_heuristik(self):
        cfg = BibConfig(evaluation=True)
        profil = profile_track(
            1, self._track(), _summary(role="athlete"), BREITE, HOEHE, cfg,
            human_role="not_athlete",
        )
        self.assertTrue(profil.production_selected)
        self.assertIsNone(profil.selection_source)
        self.assertFalse(profil.bib_eligible)


# ---------------------------------------------------------------------------
# Auswertung: was diese Ground Truth hergibt -- und was nicht
# ---------------------------------------------------------------------------


def _summary_row(track_id, role="athlete", state="confirmed", **kwargs):
    row = {
        "track_id": track_id, "role": role, "state": state, "role_score": 0.9,
        "duration": 10.0, "number_of_detections": 100,
        "max_bbox_size": [200.0, 500.0], "confirmation_evidence": {},
    }
    row.update(kwargs)
    return row


def _human(track_id, role="athlete"):
    from .groundtruth import Label

    return Label(track_id=track_id, human_role=role, anchor_t=1.0)


class TestAuswertung(unittest.TestCase):
    """Die Ground Truth deckt die Ziellinie ab, nicht das ganze Video."""

    def _evaluate(self, labels, summaries):
        from .evaluate import evaluate

        return evaluate(labels, summaries)

    def test_recall_ueber_bestaetigte_ziellaeufer(self):
        labels = {1: _human(1), 2: _human(2), 3: _human(3), 4: _human(4)}
        summaries = {
            1: _summary_row(1, "athlete"), 2: _summary_row(2, "athlete"),
            3: _summary_row(3, "unknown"), 4: _summary_row(4, "spectator"),
        }
        result = self._evaluate(labels, summaries)
        self.assertEqual(result["confirmed"], 4)
        self.assertEqual(result["hits"], [1, 2])
        self.assertEqual(result["misses"], [3, 4])
        self.assertAlmostEqual(result["recall"], 0.5)

    def test_unbewerteter_automatischer_athlet_ist_kein_false_positive(self):
        """Der entscheidende Punkt: niemand hat hingesehen.

        Wer ihn als Fehler zaehlt, bestraft die Heuristik fuer Personen, die
        gar nicht geprueft wurden -- und die Zahl wird umso schlechter, je
        mehr echte Athleten ausserhalb des Ziels im Bild sind.
        """
        labels = {1: _human(1)}
        summaries = {1: _summary_row(1), 2: _summary_row(2), 3: _summary_row(3)}
        result = self._evaluate(labels, summaries)
        self.assertEqual(result["confirmed"], 1)
        self.assertAlmostEqual(result["recall"], 1.0)
        self.assertEqual(result["contradicted"], [])
        for key in result:
            self.assertNotIn("precision", key)
            self.assertNotIn("false_positive", key)

    def test_widersprochener_track_ist_ein_belegter_fehler(self):
        labels = {1: _human(1, "not_athlete")}
        summaries = {1: _summary_row(1, "athlete")}
        result = self._evaluate(labels, summaries)
        self.assertEqual(result["contradicted"], [1])
        self.assertIsNone(result["recall"])

    def test_unclear_geht_in_keine_quote_ein(self):
        labels = {1: _human(1), 2: _human(2, "unclear")}
        summaries = {1: _summary_row(1), 2: _summary_row(2, "unknown")}
        result = self._evaluate(labels, summaries)
        self.assertEqual(result["confirmed"], 1)
        self.assertAlmostEqual(result["recall"], 1.0)
        self.assertEqual(result["unclear"], 1)

    def test_vorlaeufiger_ziellaeufer_faerbt_den_rollen_recall_nicht(self):
        """Eine verfehlte Bestaetigung ist ein anderer Fehler als eine
        verfehlte Rolle."""
        labels = {1: _human(1), 2: _human(2)}
        summaries = {
            1: _summary_row(1, "athlete"),
            2: _summary_row(2, "athlete", state="provisional"),
        }
        result = self._evaluate(labels, summaries)
        self.assertEqual(result["provisional"], [2])
        self.assertEqual(result["confirmed"], 1)
        self.assertAlmostEqual(result["recall"], 1.0)

    def test_ziellaeufer_ohne_track_wird_gemeldet(self):
        labels = {1: _human(1), 9: _human(9)}
        result = self._evaluate(labels, {1: _summary_row(1)})
        self.assertEqual(result["track_absent"], [9])
        self.assertEqual(result["track_present"], 1)

    def test_umfang_steht_im_ergebnis(self):
        result = self._evaluate({1: _human(1)}, {1: _summary_row(1)})
        self.assertEqual(result["scope"], "confirmed_finish_passages")


if __name__ == "__main__":
    unittest.main()
