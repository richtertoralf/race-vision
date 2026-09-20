#!/usr/bin/env python3
"""Tests für die menschliche Ground Truth.

Aufruf:
    python3 review/test_ground_truth.py

Geprüft wird beides: die Logik für sich (``groundtruth.py``) und der Weg über
den Server. Der Schwerpunkt liegt auf der Regel, die am leichtesten
verlorengeht:

    Was nicht bewertet wurde, ist kein Fehler.
"""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import groundtruth  # noqa: E402
import server  # noqa: E402


# ---------------------------------------------------------------------------
# Die Logik für sich
# ---------------------------------------------------------------------------


class StoreTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "gt.json"
        self.store = groundtruth.GroundTruthStore(self.path)
        self.video = "debug/lauf.mp4"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_urteil_wird_gespeichert_und_liegt_in_der_datei(self):
        self.store.set_track(
            self.video, 47, "athlete",
            observation={"timestamp": 128.31, "frame": 783, "bbox": [1, 2, 3, 4]},
            automatic={"role": "athlete", "role_score": 0.94, "state": "confirmed"},
            source_video="crosslauf/a.mp4",
        )
        data = json.loads(self.path.read_text(encoding="utf-8"))
        entry = data["sessions"][self.video]["tracks"]["47"]
        self.assertEqual(entry["human_role"], "athlete")
        self.assertEqual(entry["automatic_role"], "athlete")
        self.assertEqual(entry["t"], 128.31)
        self.assertEqual(entry["bbox"], [1.0, 2.0, 3.0, 4.0])
        self.assertEqual(
            data["sessions"][self.video]["source_video"], "crosslauf/a.mp4"
        )

    def test_vorhandene_bewertung_wird_wieder_geladen(self):
        self.store.set_track(self.video, 47, "athlete", note="klarer Zieleinlauf")
        wieder = groundtruth.GroundTruthStore(self.path)
        entry = wieder.session(self.video)["tracks"]["47"]
        self.assertEqual(entry["human_role"], "athlete")
        self.assertEqual(entry["note"], "klarer Zieleinlauf")

    def test_aenderung_ersetzt_und_verdoppelt_nicht(self):
        self.store.set_track(self.video, 47, "athlete")
        self.store.set_track(self.video, 47, "not_athlete", note="doch nicht")
        tracks = self.store.session(self.video)["tracks"]
        self.assertEqual(len(tracks), 1)
        self.assertEqual(tracks["47"]["human_role"], "not_athlete")
        self.assertEqual(tracks["47"]["note"], "doch nicht")

    def test_aenderung_behaelt_den_ersten_zeitpunkt(self):
        self.store.set_track(self.video, 47, "athlete")
        erst = self.store.session(self.video)["tracks"]["47"]["created_at"]
        self.store.set_track(self.video, 47, "unclear")
        danach = self.store.session(self.video)["tracks"]["47"]
        self.assertEqual(danach["created_at"], erst)

    def test_mehrfaches_speichern_erzeugt_keine_duplikate(self):
        for _ in range(5):
            self.store.set_track(self.video, 12, "athlete")
        self.assertEqual(len(self.store.session(self.video)["tracks"]), 1)

    def test_unbekannte_rolle_wird_abgelehnt(self):
        with self.assertRaises(ValueError):
            self.store.set_track(self.video, 1, "sportler")

    def test_unbekannter_trackfehler_wird_abgelehnt(self):
        with self.assertRaises(ValueError):
            self.store.set_track(self.video, 1, "athlete", track_error="kaputt")

    def test_trackfehler_neben_der_rolle(self):
        """Ein Track kann richtig als Athlet erkannt und trotzdem kaputt sein."""
        self.store.set_track(self.video, 8, "athlete", track_error="id_switch")
        entry = self.store.session(self.video)["tracks"]["8"]
        self.assertEqual(entry["human_role"], "athlete")
        self.assertEqual(entry["track_error"], "id_switch")

    def test_athlete_fehlt_wird_vermerkt(self):
        self.store.add_missing_athlete(
            self.video, 132.5, note="läuft rechts durch", position=(0.8, 0.5)
        )
        missing = self.store.session(self.video)["missing_athletes"]
        self.assertEqual(len(missing), 1)
        self.assertEqual(missing[0]["t"], 132.5)
        self.assertEqual(missing[0]["x"], 0.8)

    def test_athlete_fehlt_laesst_sich_entfernen(self):
        self.store.add_missing_athlete(self.video, 10.0)
        self.store.add_missing_athlete(self.video, 20.0)
        self.store.delete_missing_athlete(self.video, 10.0)
        missing = self.store.session(self.video)["missing_athletes"]
        self.assertEqual([m["t"] for m in missing], [20.0])

    def test_abdeckungsgrad(self):
        self.assertEqual(
            self.store.session(self.video).get("coverage", "partial"), "partial"
        )
        self.store.set_coverage(self.video, "complete")
        self.assertEqual(self.store.session(self.video)["coverage"], "complete")

    def test_unbekannter_abdeckungsgrad_wird_abgelehnt(self):
        with self.assertRaises(ValueError):
            self.store.set_coverage(self.video, "halb")

    def test_gesichtete_bereiche_werden_zusammengelegt(self):
        self.store.add_reviewed_range(self.video, 10, 40)
        self.store.add_reviewed_range(self.video, 35, 60)
        self.store.add_reviewed_range(self.video, 200, 220)
        ranges = self.store.session(self.video)["reviewed_ranges"]
        self.assertEqual(
            [(r["from"], r["to"]) for r in ranges], [(10.0, 60.0), (200.0, 220.0)]
        )

    def test_leere_sitzung_verschwindet_wieder(self):
        self.store.set_track(self.video, 3, "athlete")
        self.store.delete_track(self.video, 3)
        self.assertEqual(self.store.snapshot(), {})


class EffectiveCoverageTestCase(unittest.TestCase):
    """Die drei Zustaende der Sichtung -- unabhaengig von der Trackanzahl."""

    def test_keine_sitzung_ist_nicht_gesichtet(self):
        self.assertIsNone(groundtruth.effective_coverage(None))
        self.assertIsNone(groundtruth.effective_coverage({}))

    def test_sitzung_ohne_ausdruecklichen_wert_ist_teilweise(self):
        self.assertEqual(
            groundtruth.effective_coverage({"tracks": {"1": {}}}), "partial"
        )

    def test_ausdrueckliche_werte(self):
        self.assertEqual(
            groundtruth.effective_coverage({"coverage": "partial"}), "partial"
        )
        self.assertEqual(
            groundtruth.effective_coverage({"coverage": "complete"}), "complete"
        )

    def test_trackanzahl_aendert_nichts(self):
        wenig = {"coverage": "complete", "tracks": {"1": {}}}
        viel = {"coverage": "complete", "tracks": {str(i): {} for i in range(50)}}
        self.assertEqual(
            groundtruth.effective_coverage(wenig),
            groundtruth.effective_coverage(viel),
        )
        # Und ohne einen einzigen bewerteten Track bleibt es "complete".
        self.assertEqual(
            groundtruth.effective_coverage({"coverage": "complete", "tracks": {}}),
            "complete",
        )


# ---------------------------------------------------------------------------
# Oberflaeche: statische Pruefung der Darstellung
# ---------------------------------------------------------------------------


STATIC = Path(__file__).resolve().parent / "static"


class DarstellungTestCase(unittest.TestCase):
    """Prüft die Auszeichnung, nicht das Aussehen.

    Der Fehler, der hier gefunden wurde: das JavaScript setzte die Klasse
    ``is-active`` korrekt, aber es gab keine einzige CSS-Regel dafür — der
    ausgewählte Zustand war schlicht unsichtbar. Genau das fangen diese Tests.
    """

    def setUp(self) -> None:
        self.css = (STATIC / "style.css").read_text(encoding="utf-8")
        self.html = (STATIC / "index.html").read_text(encoding="utf-8")
        self.js = (STATIC / "app.js").read_text(encoding="utf-8")

    def test_auswahlknoepfe_haben_eine_sichtbare_aktivregel(self):
        for klasse in ("coverage", "human", "trackerr"):
            with self.subTest(klasse=klasse):
                self.assertIn(f".{klasse}.is-active", self.css)

    def test_aktiver_zustand_nicht_allein_ueber_farbe(self):
        block = self.css.split(".human.is-active, .trackerr.is-active, .coverage.is-active")[1]
        block = block.split("}")[0]
        self.assertIn("font-weight", block)
        self.assertIn("border-color", block)
        # Zusaetzlich ein Haekchen, damit es auch ohne Farbwahrnehmung lesbar ist.
        self.assertIn(".coverage.is-active::before", self.css)
        self.assertIn('content: "✓ "', self.css)

    def test_beide_sichtungsknoepfe_vorhanden(self):
        self.assertIn('data-coverage="partial"', self.html)
        self.assertIn('data-coverage="complete"', self.html)

    def test_zustand_wird_aus_dem_serverwert_gerendert(self):
        # Nicht optimistisch beim Klick einfaerben, sondern aus gt.coverage.
        self.assertIn("const coverage = gt.coverage;", self.js)
        self.assertIn('setAttribute("aria-pressed"', self.js)

    def test_sichtungsgrad_steht_in_der_videoliste(self):
        self.assertIn('coverage.className', self.js)
        self.assertIn("coverage-tag", self.js)
        self.assertIn(".item .coverage-tag", self.css)
        self.assertIn("Sichtung: ${coverageText(video.coverage)}", self.js)

    def test_drei_beschriftungen(self):
        self.assertIn('"nicht gesichtet"', self.js)
        self.assertIn('partial: "teilweise"', self.js)
        self.assertIn('complete: "vollständig"', self.js)

    def test_sichtungsgrad_nicht_aus_der_trackanzahl(self):
        """Die Anzeige haengt am coverage-Wert, nicht an bewerteten Tracks."""
        self.assertIn("coverageText(video.coverage)", self.js)
        self.assertNotIn("coverageText(video.tracks", self.js)

    def test_videostatus_bleibt_eigenstaendig(self):
        # Das Haekchen links bedeutet weiterhin "geeignet".
        self.assertIn('STATUS_BADGE = { geeignet: "✓"', self.js)
        self.assertIn(".item .badge.geeignet", self.css)
        # ... und ist etwas anderes als der Sichtungsgrad.
        self.assertIn(".item .coverage-tag.is-complete", self.css)

    def test_sichtungsfilter_unabhaengig_vom_statusfilter(self):
        self.assertIn('data-coverage-filter="none"', self.html)
        self.assertIn("state.coverageFilter", self.js)
        self.assertIn("statusOk && coverageOk", self.js)

    def test_seitenleiste_wird_ohne_neuladen_aktualisiert(self):
        self.assertIn("function syncCoverageInList()", self.js)
        self.assertIn("syncCoverageInList();", self.js)


# ---------------------------------------------------------------------------
# Auswertung
# ---------------------------------------------------------------------------


def _session(urteile, missing=0, coverage="partial"):
    return {
        "coverage": coverage,
        "tracks": {
            str(i): {
                "track_id": i,
                "human_role": human,
                "track_error": error,
                "automatic_role": automatic,
            }
            for i, (human, automatic, error) in enumerate(urteile, start=1)
        },
        "missing_athletes": [{"t": float(i)} for i in range(missing)],
    }


class EvaluationTestCase(unittest.TestCase):
    def test_true_positive_false_positive_und_verfehlter_athlet(self):
        session = _session([
            ("athlete", "athlete", None),        # richtig erkannt
            ("athlete", "athlete", None),        # richtig erkannt
            ("not_athlete", "athlete", None),    # faelschlich Athlet
            ("athlete", "spectator", None),      # Athlet verfehlt
            ("not_athlete", "spectator", None),  # richtig verworfen
        ])
        result = groundtruth.evaluate(session, {str(i): {} for i in range(1, 9)})
        counters = result["counters"]
        self.assertEqual(counters["true_positive"], 2)
        self.assertEqual(counters["false_positive"], 1)
        self.assertEqual(counters["missed_athlete"], 1)
        self.assertEqual(counters["true_negative"], 1)
        self.assertAlmostEqual(result["precision"], 2 / 3, places=4)
        self.assertAlmostEqual(result["recall"], 2 / 3, places=4)

    def test_unklar_faellt_ganz_heraus(self):
        ohne = groundtruth.evaluate(_session([("athlete", "athlete", None)]))
        mit = groundtruth.evaluate(
            _session([("athlete", "athlete", None), ("unclear", "athlete", None)])
        )
        self.assertEqual(mit["precision"], ohne["precision"])
        self.assertEqual(mit["recall"], ohne["recall"])
        self.assertEqual(mit["counters"]["unclear"], 1)
        self.assertEqual(mit["counters"]["true_positive"], 1)
        self.assertEqual(mit["counters"]["false_positive"], 0)

    def test_unbewertete_tracks_sind_kein_fehler(self):
        """Der Kern: 3 von 100 bewertet ergibt keine 97 Fehler."""
        session = _session([("athlete", "athlete", None)])
        result = groundtruth.evaluate(session, {str(i): {} for i in range(1, 101)})
        self.assertEqual(result["tracks_total"], 100)
        self.assertEqual(result["tracks_reviewed"], 1)
        self.assertEqual(result["tracks_unreviewed"], 99)
        self.assertEqual(result["counters"]["missed_athlete"], 0)
        self.assertEqual(result["counters"]["false_positive"], 0)
        self.assertEqual(result["recall"], 1.0)

    def test_ohne_bewertung_gibt_es_keine_quote(self):
        result = groundtruth.evaluate({"tracks": {}}, {"1": {}, "2": {}})
        self.assertIsNone(result["precision"])
        self.assertIsNone(result["recall"])
        self.assertEqual(result["tracks_unreviewed"], 2)

    def test_athlete_fehlt_zaehlt_getrennt_und_nicht_im_recall(self):
        ohne = groundtruth.evaluate(_session([("athlete", "athlete", None)]))
        mit = groundtruth.evaluate(_session([("athlete", "athlete", None)], missing=3))
        self.assertEqual(mit["missing_athletes"], 3)
        self.assertEqual(mit["recall"], ohne["recall"])
        self.assertEqual(mit["counters"]["missed_athlete"], 0)

    def test_trackfehler_wird_getrennt_ausgewiesen(self):
        session = _session([
            ("athlete", "athlete", "id_switch"),
            ("athlete", "athlete", "merged"),
            ("athlete", "athlete", None),
        ])
        result = groundtruth.evaluate(session)
        self.assertEqual(result["counters"]["track_errors"], 2)
        self.assertEqual(result["track_error_kinds"], {"id_switch": 1, "merged": 1})
        # Ein Trackfehler aendert nichts daran, dass die Person ein Athlet ist.
        self.assertEqual(result["counters"]["true_positive"], 3)

    def test_teilweise_und_vollstaendig_gesichtet(self):
        teil = groundtruth.evaluate(_session([("athlete", "athlete", None)]))
        ganz = groundtruth.evaluate(
            _session([("athlete", "athlete", None)], coverage="complete")
        )
        self.assertEqual(teil["coverage"], "partial")
        self.assertEqual(ganz["coverage"], "complete")
        # Der Abdeckungsgrad beschreibt die Sichtung, er verrechnet nichts.
        self.assertEqual(teil["counters"], ganz["counters"])


# ---------------------------------------------------------------------------
# Trackdaten und Zuordnung zum Videozeitpunkt
# ---------------------------------------------------------------------------


class TrackDataTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "debug").mkdir()
        self.video = self.root / "debug" / "lauf.mp4"
        self.video.write_bytes(b"kein echtes Video")

        summaries = [
            {"track_id": 1, "role": "athlete", "role_score": 0.94,
             "state": "confirmed", "duration": 2.0, "number_of_detections": 20},
            {"track_id": 2, "role": "unknown", "role_score": 0.0,
             "state": "provisional", "duration": 0.3, "number_of_detections": 3},
        ]
        (self.root / "debug" / "lauf.tracks.jsonl").write_text(
            "\n".join(json.dumps(r) for r in summaries) + "\n", encoding="utf-8"
        )

        observations = []
        for frame in range(10):
            observations.append({
                "timestamp": 100.0 + frame * 0.1, "track_id": 1, "class": "person",
                "confidence": 0.9, "bbox": [10, 20, 60, 220], "frame": frame,
                "state": "confirmed" if frame >= 2 else "provisional",
            })
        for frame in (5, 6, 7):
            observations.append({
                "timestamp": 100.0 + frame * 0.1, "track_id": 2, "class": "person",
                "confidence": 0.4, "bbox": [300, 100, 330, 180], "frame": frame,
                "state": "provisional",
            })
        (self.root / "debug" / "lauf.jsonl").write_text(
            "\n".join(json.dumps(r) for r in observations) + "\n", encoding="utf-8"
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def data(self) -> groundtruth.TrackData:
        return groundtruth.TrackData(self.video, self.root).load()

    def test_aktive_tracks_zum_zeitpunkt(self):
        data = self.data()
        self.assertEqual(data.active_ids(0), [1])
        self.assertEqual(sorted(data.active_ids(6)), [1, 2])
        self.assertEqual(data.active_ids(9), [1])
        self.assertEqual(data.active_ids(99), [])

    def test_beobachtung_traegt_box_und_zustand(self):
        row = self.data().observation_for(1, 4)
        self.assertEqual(row["frame"], 4)
        self.assertEqual(row["bbox"], [10, 20, 60, 220])
        self.assertEqual(row["state"], "confirmed")

    def test_naechste_beobachtung_wenn_das_bild_nicht_passt(self):
        """Beim Bewerten steht das Video selten genau auf einem Treffer."""
        row = self.data().observation_for(2, 0)
        self.assertIsNotNone(row)
        self.assertEqual(row["track_id"], 2)
        self.assertEqual(row["frame"], 5)

    def test_spans_und_zusammenfassungen(self):
        data = self.data()
        payload = data.to_payload()
        self.assertTrue(payload["has_tracks"])
        self.assertEqual(payload["frames"], 10)
        self.assertEqual(payload["tracks"]["1"]["role"], "athlete")
        self.assertEqual(payload["tracks"]["2"]["state"], "provisional")
        self.assertIn([1, 0, 9], payload["spans"])
        self.assertIn([2, 5, 7], payload["spans"])
        # Die Beobachtungen selbst bleiben draussen -- ein Volllauf hat
        # hunderttausende davon.
        self.assertNotIn("observations", payload)

    def test_video_ohne_trackdaten(self):
        leer = self.root / "debug" / "ohne.mp4"
        leer.write_bytes(b"x")
        data = groundtruth.TrackData(leer, self.root)
        self.assertFalse(data.available())
        self.assertFalse(data.load().to_payload()["has_tracks"])


# ---------------------------------------------------------------------------
# Über den Server
# ---------------------------------------------------------------------------


class ApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "debug").mkdir()
        (self.root / "crosslauf").mkdir()
        (self.root / "crosslauf" / "quelle.mp4").write_bytes(b"quelle")
        (self.root / "debug" / "lauf.mp4").write_bytes(b"debug")

        (self.root / "debug" / "lauf.tracks.jsonl").write_text(
            json.dumps({
                "track_id": 1, "role": "athlete", "role_score": 0.94,
                "state": "confirmed", "duration": 1.0, "number_of_detections": 10,
            }) + "\n",
            encoding="utf-8",
        )
        (self.root / "debug" / "lauf.jsonl").write_text(
            "\n".join(
                json.dumps({
                    "timestamp": 50.0 + f * 0.1, "track_id": 1, "class": "person",
                    "confidence": 0.9, "bbox": [10, 20, 60, 220], "frame": f,
                    "state": "confirmed",
                })
                for f in range(10)
            ) + "\n",
            encoding="utf-8",
        )

        self.reviews = self.root / "review" / "reviews.json"
        self.reviews.parent.mkdir()
        self.truth = self.root / "review" / "track_ground_truth.json"

        self.httpd = server.build_server(
            self.root, self.reviews, "127.0.0.1", 0, ground_truth=self.truth
        )
        self.httpd.RequestHandlerClass.library._ffprobe = None
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)
        self.tmp.cleanup()

    def get_json(self, path: str):
        with urllib.request.urlopen(
            f"http://127.0.0.1:{self.port}{path}", timeout=5
        ) as response:
            return json.loads(response.read())

    def post(self, path: str, payload: dict):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            return json.loads(response.read())

    # -- Lesen -------------------------------------------------------------

    def test_tracks_werden_geliefert(self):
        data = self.get_json("/api/tracks?path=debug/lauf.mp4")
        self.assertTrue(data["has_tracks"])
        self.assertEqual(data["tracks"]["1"]["role"], "athlete")
        self.assertEqual(data["evaluation"]["tracks_reviewed"], 0)
        self.assertEqual(data["evaluation"]["tracks_unreviewed"], 1)
        self.assertIsNone(data["evaluation"]["precision"])

    def test_video_ohne_trackdaten_meldet_das_ruhig(self):
        data = self.get_json("/api/tracks?path=crosslauf/quelle.mp4")
        self.assertFalse(data["has_tracks"])

    def test_beobachtungen_eines_bildes(self):
        data = self.get_json("/api/tracks/frame?path=debug/lauf.mp4&frame=3")
        self.assertEqual(len(data["observations"]), 1)
        self.assertEqual(data["observations"][0]["track_id"], 1)
        self.assertAlmostEqual(data["timestamp"], 50.3, places=3)

    def test_leeres_bild_ist_kein_fehler(self):
        data = self.get_json("/api/tracks/frame?path=debug/lauf.mp4&frame=999")
        self.assertEqual(data["observations"], [])

    # -- Schreiben ---------------------------------------------------------

    def test_urteil_ueber_die_api(self):
        res = self.post("/api/ground-truth/track", {
            "path": "debug/lauf.mp4", "track_id": 1, "human_role": "athlete",
            "frame": 3, "source_video": "crosslauf/quelle.mp4",
        })
        entry = res["entry"]
        self.assertEqual(entry["human_role"], "athlete")
        # Die automatische Rolle wird mitgeschrieben, nicht ueberschrieben.
        self.assertEqual(entry["automatic_role"], "athlete")
        self.assertEqual(entry["track_state"], "confirmed")
        self.assertEqual(entry["frame"], 3)
        self.assertEqual(entry["bbox"], [10.0, 20.0, 60.0, 220.0])

    def test_automatische_dateien_bleiben_unveraendert(self):
        vorher = (self.root / "debug" / "lauf.tracks.jsonl").read_bytes()
        beobachtungen = (self.root / "debug" / "lauf.jsonl").read_bytes()
        self.post("/api/ground-truth/track", {
            "path": "debug/lauf.mp4", "track_id": 1, "human_role": "not_athlete",
            "frame": 1,
        })
        self.assertEqual((self.root / "debug" / "lauf.tracks.jsonl").read_bytes(), vorher)
        self.assertEqual((self.root / "debug" / "lauf.jsonl").read_bytes(), beobachtungen)

    def test_auswertung_nach_einem_urteil(self):
        self.post("/api/ground-truth/track", {
            "path": "debug/lauf.mp4", "track_id": 1, "human_role": "athlete",
            "frame": 3,
        })
        data = self.get_json("/api/tracks?path=debug/lauf.mp4")
        evaluation = data["evaluation"]
        self.assertEqual(evaluation["counters"]["true_positive"], 1)
        self.assertEqual(evaluation["tracks_unreviewed"], 0)
        self.assertEqual(evaluation["precision"], 1.0)

    def test_athlete_fehlt_ueber_die_api(self):
        res = self.post("/api/ground-truth/missing", {
            "path": "debug/lauf.mp4", "t": 3.5, "note": "rechts am Rand",
        })
        self.assertEqual(len(res["session"]["missing_athletes"]), 1)
        report = self.get_json("/api/ground-truth/report")
        eintrag = report["videos"][0]
        self.assertEqual(eintrag["evaluation"]["missing_athletes"], 1)
        self.assertEqual(eintrag["evaluation"]["counters"]["missed_athlete"], 0)

    def test_abdeckungsgrad_ueber_die_api(self):
        res = self.post("/api/ground-truth/coverage", {
            "path": "debug/lauf.mp4", "coverage": "complete",
        })
        self.assertEqual(res["session"]["coverage"], "complete")

    def test_ungueltige_rolle_wird_abgewiesen(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.post("/api/ground-truth/track", {
                "path": "debug/lauf.mp4", "track_id": 1, "human_role": "laeufer",
            })
        self.assertEqual(ctx.exception.code, 400)

    def test_unbekanntes_video_wird_abgewiesen(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.post("/api/ground-truth/track", {
                "path": "debug/gibtsnicht.mp4", "track_id": 1, "human_role": "athlete",
            })
        self.assertEqual(ctx.exception.code, 404)

    def test_persistenz_ueber_einen_neustart(self):
        self.post("/api/ground-truth/track", {
            "path": "debug/lauf.mp4", "track_id": 1, "human_role": "athlete",
            "frame": 2,
        })
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)
        self.httpd = server.build_server(
            self.root, self.reviews, "127.0.0.1", 0, ground_truth=self.truth
        )
        self.httpd.RequestHandlerClass.library._ffprobe = None
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        data = self.get_json("/api/tracks?path=debug/lauf.mp4")
        self.assertEqual(data["session"]["tracks"]["1"]["human_role"], "athlete")

    # -- Sichtungsgrad in der Videoliste -----------------------------------

    def videos(self):
        data = self.get_json("/api/videos")
        return {v["path"]: v for g in data["groups"] for v in g["videos"]}

    def test_ohne_eintrag_ist_nicht_gesichtet(self):
        self.assertIsNone(self.videos()["debug/lauf.mp4"]["coverage"])
        self.assertIsNone(self.videos()["crosslauf/quelle.mp4"]["coverage"])

    def test_partial_erscheint_in_der_liste(self):
        self.post("/api/ground-truth/coverage",
                  {"path": "debug/lauf.mp4", "coverage": "partial"})
        self.assertEqual(self.videos()["debug/lauf.mp4"]["coverage"], "partial")

    def test_complete_erscheint_in_der_liste(self):
        self.post("/api/ground-truth/coverage",
                  {"path": "debug/lauf.mp4", "coverage": "complete"})
        self.assertEqual(self.videos()["debug/lauf.mp4"]["coverage"], "complete")

    def test_wechsel_von_partial_nach_complete(self):
        self.post("/api/ground-truth/coverage",
                  {"path": "debug/lauf.mp4", "coverage": "partial"})
        self.post("/api/ground-truth/coverage",
                  {"path": "debug/lauf.mp4", "coverage": "complete"})
        self.assertEqual(self.videos()["debug/lauf.mp4"]["coverage"], "complete")

    def test_sichtungsgrad_ueberlebt_einen_neustart(self):
        self.post("/api/ground-truth/coverage",
                  {"path": "debug/lauf.mp4", "coverage": "complete"})
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)
        self.httpd = server.build_server(
            self.root, self.reviews, "127.0.0.1", 0, ground_truth=self.truth
        )
        self.httpd.RequestHandlerClass.library._ffprobe = None
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.assertEqual(self.videos()["debug/lauf.mp4"]["coverage"], "complete")

    def test_jedes_video_hat_seinen_eigenen_sichtungsgrad(self):
        self.post("/api/ground-truth/coverage",
                  {"path": "debug/lauf.mp4", "coverage": "complete"})
        videos = self.videos()
        self.assertEqual(videos["debug/lauf.mp4"]["coverage"], "complete")
        self.assertIsNone(videos["crosslauf/quelle.mp4"]["coverage"])

    def test_trackanzahl_aendert_den_sichtungsgrad_nicht(self):
        """Vollstaendig gesichtet heisst nicht, dass jeder Track bewertet ist."""
        self.post("/api/ground-truth/coverage",
                  {"path": "debug/lauf.mp4", "coverage": "complete"})
        vorher = self.videos()["debug/lauf.mp4"]["coverage"]
        self.post("/api/ground-truth/track", {
            "path": "debug/lauf.mp4", "track_id": 1, "human_role": "athlete",
            "frame": 2,
        })
        nachher = self.videos()["debug/lauf.mp4"]["coverage"]
        self.assertEqual(vorher, "complete")
        self.assertEqual(nachher, "complete")
        # Der eine Track ist bewertet, aber das ist eine andere Groesse.
        data = self.get_json("/api/tracks?path=debug/lauf.mp4")
        self.assertEqual(data["evaluation"]["tracks_reviewed"], 1)
        self.assertEqual(data["evaluation"]["coverage"], "complete")

    def test_sichtungsgrad_und_videostatus_sind_unabhaengig(self):
        """geeignet + teilweise gesichtet ist ein voellig normaler Zustand."""
        self.post("/api/review", {"path": "debug/lauf.mp4", "status": "geeignet"})
        self.post("/api/ground-truth/coverage",
                  {"path": "debug/lauf.mp4", "coverage": "partial"})
        video = self.videos()["debug/lauf.mp4"]
        self.assertEqual(video["status"], "geeignet")
        self.assertEqual(video["coverage"], "partial")

        # Und andersherum: der Sichtungsgrad ruehrt den Videostatus nicht an.
        self.post("/api/ground-truth/coverage",
                  {"path": "debug/lauf.mp4", "coverage": "complete"})
        self.assertEqual(self.videos()["debug/lauf.mp4"]["status"], "geeignet")

    def test_videostatus_laesst_den_sichtungsgrad_unberuehrt(self):
        self.post("/api/ground-truth/coverage",
                  {"path": "debug/lauf.mp4", "coverage": "complete"})
        self.post("/api/review", {"path": "debug/lauf.mp4", "status": "ungeeignet"})
        self.assertEqual(self.videos()["debug/lauf.mp4"]["coverage"], "complete")

    def test_gesichtete_bereiche_sind_unabhaengig_vom_sichtungsgrad(self):
        self.post("/api/ground-truth/range",
                  {"path": "debug/lauf.mp4", "from": 10, "to": 200})
        self.post("/api/ground-truth/range",
                  {"path": "debug/lauf.mp4", "from": 720, "to": 870})
        self.assertEqual(self.videos()["debug/lauf.mp4"]["coverage"], "partial")

        res = self.post("/api/ground-truth/coverage",
                        {"path": "debug/lauf.mp4", "coverage": "complete"})
        # coverage geaendert, Bereiche unveraendert.
        self.assertEqual(len(res["session"]["reviewed_ranges"]), 2)
        self.assertEqual(res["session"]["coverage"], "complete")

    def test_oeffnen_speichert_nichts(self):
        """Ein Video anzusehen darf keinen Ground-Truth-Eintrag anlegen."""
        self.get_json("/api/tracks?path=debug/lauf.mp4")
        self.get_json("/api/tracks/frame?path=debug/lauf.mp4&frame=1")
        self.assertFalse(self.truth.exists())
        self.assertIsNone(self.videos()["debug/lauf.mp4"]["coverage"])

    # -- Das Alte bleibt --------------------------------------------------

    def test_alte_videobewertung_funktioniert_weiter(self):
        """reviews.json und track_ground_truth.json sind zwei Paar Schuhe."""
        self.post("/api/review", {"path": "crosslauf/quelle.mp4", "status": "geeignet"})
        self.post("/api/marks/add", {"path": "crosslauf/quelle.mp4", "t": 12.5,
                                     "note": "Zieleinlauf"})
        self.post("/api/ground-truth/track", {
            "path": "debug/lauf.mp4", "track_id": 1, "human_role": "athlete",
        })

        videos = self.get_json("/api/videos")
        quelle = [
            v for g in videos["groups"] for v in g["videos"]
            if v["path"] == "crosslauf/quelle.mp4"
        ][0]
        self.assertEqual(quelle["status"], "geeignet")
        self.assertEqual(len(quelle["marks"]), 1)

        # Die beiden Dateien wissen nichts voneinander.
        reviews = json.loads(self.reviews.read_text(encoding="utf-8"))
        truth = json.loads(self.truth.read_text(encoding="utf-8"))
        self.assertIn("crosslauf/quelle.mp4", reviews["videos"])
        self.assertNotIn("sessions", reviews)
        self.assertIn("debug/lauf.mp4", truth["sessions"])
        self.assertNotIn("videos", truth)


if __name__ == "__main__":
    unittest.main(verbosity=2)
