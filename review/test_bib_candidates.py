#!/usr/bin/env python3
"""Tests für die Anzeige der M3a-Eignung im Sichtungswerkzeug.

Aufruf:
    python3 review/test_bib_candidates.py

Drei Regeln stehen im Mittelpunkt, weil sie am leichtesten verlorengehen:

1. **Eine Eignung ist keine gelesene Startnummer.** BIB Localization und BIB
   Recognition gibt es noch nicht. Nichts in dieser Anzeige darf eine Nummer
   oder eine Erkennungssicherheit behaupten, und ein M3a-Score darf nicht als
   solche umgedeutet werden.
2. **Nur was schon vorlag.** Zum Videozeitpunkt *t* ist zu sehen, was bis *t*
   feststand -- nie ein späterer, besserer Kandidat.
3. **Fehlende M3a-Daten sind der Normalfall**, kein Fehler.

Dazu die Zusicherung, dass die vorhandenen Review-Funktionen unverändert
weiterarbeiten.
"""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bibresults  # noqa: E402
import groundtruth  # noqa: E402
import server  # noqa: E402


# ---------------------------------------------------------------------------
# Testdaten
# ---------------------------------------------------------------------------

#: Ein M3a-Lauf mit drei Tracks, die die drei möglichen Ausgänge abdecken:
#: geeignet mit wachsendem Score, betrachtet aber verworfen, gar nicht
#: betrachtet. Die Zeitstempel liegen auf der Quellzeitachse.
M3A_META = {
    "meta": {
        "scene": "lauf",
        "video": "/irgendwo/quelle.mp4",
        "width": 1280,
        "height": 720,
        "tracks_total": 3,
    }
}

M3A_TRACKS = [
    {
        "track_id": 1,
        "state": "confirmed",
        "role": "athlete",
        "role_score": 0.94,
        "human_role": "athlete",
        "production_selected": True,
        "selection_source": "human_ground_truth",
        "first_seen": 100.0,
        "last_seen": 100.9,
        "usable_first": 100.3,
        "usable_last": 100.9,
        "size_bin_first_reached": {"<5%": 100.0, "10-20%": 100.2, "30-50%": 100.6},
        "bib_eligible": True,
        "bib_reason": "geeignet",
        "candidates": [
            {"timestamp": 100.3, "score": 0.2, "size_bin": "10-20%",
             "person_height_px": 150.0},
            {"timestamp": 100.6, "score": 0.5, "size_bin": "30-50%",
             "person_height_px": 260.0},
            {"timestamp": 100.9, "score": 0.9, "size_bin": "30-50%",
             "person_height_px": 300.0},
        ],
    },
    {
        "track_id": 2,
        "state": "confirmed",
        "role": "athlete",
        "role_score": 0.71,
        "human_role": None,
        "production_selected": True,
        "selection_source": "automatic_athlete",
        "first_seen": 100.5,
        "last_seen": 100.7,
        "usable_first": None,
        "usable_last": None,
        "size_bin_first_reached": {"<5%": 100.5},
        "bib_eligible": False,
        "bib_reason": "kein brauchbares Bild (zu klein im Bild)",
        "candidates": [],
    },
    {
        "track_id": 3,
        "state": "provisional",
        "role": "unknown",
        "role_score": 0.0,
        "human_role": None,
        "production_selected": False,
        "selection_source": None,
        "first_seen": 100.0,
        "last_seen": 100.4,
        "usable_first": None,
        "usable_last": None,
        "size_bin_first_reached": {"<5%": 100.0},
        "bib_eligible": False,
        "bib_reason": "Track nicht bestaetigt",
        "candidates": [],
    },
]

#: So sähe ein echter Erkennungsdatensatz aus, wenn es ihn gäbe. Er wird hier
#: ausschließlich zur Abgrenzung benutzt -- nichts erzeugt ihn, und nichts
#: stellt ihn dar.
RECOGNITION_ROW = {
    "track_id": 1,
    "source_pts": 100.6,
    "bib": "128",
    "evidence": 0.95,
}

#: Was in der Anzeige der Eignung unter keinen Umständen auftauchen darf.
FORBIDDEN = ("bib", "bib_number", "bib_text", "start_number", "startnummer",
             "evidence", "confidence", "source_pts")


def write_m3a(directory: Path, scene: str = "lauf", tracks=None) -> Path:
    """Legt eine M3a-Ausgabe an, so wie ``racevision.m3a`` sie schreibt."""
    path = directory / scene / "tracks.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [M3A_META] + list(M3A_TRACKS if tracks is None else tracks)
    path.write_text(
        "\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8"
    )
    return path


def keys_anywhere(payload) -> set:
    """Alle Schlüssel, die irgendwo in einer Antwort vorkommen."""
    found = set()
    if isinstance(payload, dict):
        found |= set(payload)
        for value in payload.values():
            found |= keys_anywhere(value)
    elif isinstance(payload, list):
        for value in payload:
            found |= keys_anywhere(value)
    return found


# ---------------------------------------------------------------------------
# Das Einlesen für sich
# ---------------------------------------------------------------------------


class BibResultsTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.path = write_m3a(self.dir)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def results(self) -> bibresults.BibResults:
        return bibresults.BibResults(self.path).load()

    # -- Laden -------------------------------------------------------------

    def test_m3a_ausgabe_wird_gelesen(self):
        results = self.results()
        self.assertEqual(sorted(results.tracks), [1, 2, 3])
        self.assertEqual(results.meta["scene"], "lauf")
        self.assertEqual(len(results.tracks[1]["candidates"]), 3)

    def test_kopfzeile_wird_nicht_als_track_gelesen(self):
        self.assertNotIn(0, self.results().tracks)

    def test_kaputte_zeile_wird_uebergangen(self):
        self.path.write_text(
            json.dumps(M3A_META) + "\nkein JSON\n" + json.dumps(M3A_TRACKS[0]) + "\n",
            encoding="utf-8",
        )
        self.assertEqual(sorted(self.results().tracks), [1])

    def test_fehlende_datei_ist_kein_fehler(self):
        results = bibresults.BibResults(self.dir / "fehlt" / "tracks.jsonl").load()
        self.assertFalse(results.available())
        self.assertEqual(results.tracks, {})
        self.assertEqual(results.view(100.0, [1, 2]), {"active": {}, "history": []})

    # -- Nur was bereits vorlag -------------------------------------------

    def test_nur_kandidaten_bis_zum_zeitpunkt(self):
        track = self.results().tracks[1]
        self.assertEqual(bibresults.at_time(track, 100.0)["m3a_scores"], [])
        self.assertEqual(bibresults.at_time(track, 100.3)["m3a_scores"], [0.2])
        self.assertEqual(bibresults.at_time(track, 100.6)["m3a_scores"], [0.2, 0.5])
        self.assertEqual(
            bibresults.at_time(track, 100.9)["m3a_scores"], [0.2, 0.5, 0.9]
        )

    def test_spaeterer_score_erscheint_nicht_frueher(self):
        """Der entscheidende Test: 0.9 darf bei 100.3 s nirgends auftauchen."""
        track = self.results().tracks[1]
        for t in (100.0, 100.1, 100.3, 100.5):
            view = bibresults.at_time(track, t)
            self.assertNotIn(0.9, view["m3a_scores"])
            self.assertNotIn(0.5, view["m3a_scores"])

    def test_vor_dem_ersten_kandidaten_wartet_der_track(self):
        view = bibresults.at_time(self.results().tracks[1], 100.1)
        self.assertEqual(view["stage"], "wartet")
        self.assertEqual(view["m3a_scores"], [])

    def test_groessenbin_folgt_der_zeit(self):
        track = self.results().tracks[1]
        self.assertEqual(bibresults.at_time(track, 100.0)["size_bin"], "<5%")
        self.assertEqual(bibresults.at_time(track, 100.3)["size_bin"], "10-20%")
        self.assertEqual(bibresults.at_time(track, 100.7)["size_bin"], "30-50%")

    def test_endurteil_erst_wenn_der_track_vorbei_ist(self):
        """'nicht geeignet' ist eine Aussage über Bilder, die noch kommen."""
        track = self.results().tracks[2]
        waehrend = bibresults.at_time(track, 100.6)
        self.assertEqual(waehrend["stage"], "wartet")
        self.assertEqual(waehrend["reason"], "")

        danach = bibresults.at_time(track, 100.8)
        self.assertEqual(danach["stage"], "verworfen")
        self.assertEqual(danach["reason"], "kein brauchbares Bild (zu klein im Bild)")

    def test_nicht_betrachteter_track_sagt_nichts(self):
        track = self.results().tracks[3]
        self.assertFalse(track["considered"])
        self.assertEqual(bibresults.at_time(track, 100.2)["stage"], "aus")

    def test_verlauf_enthaelt_nur_schon_begonnene_tracks(self):
        history = self.results().view(100.2, [])["history"]
        self.assertEqual([row["track_id"] for row in history], [1])

    def test_verlauf_zeigt_den_juengsten_track_zuerst(self):
        history = self.results().view(100.9, [])["history"]
        # Track 3 ist nicht betrachtet und gehört nicht in die Liste.
        self.assertEqual([row["track_id"] for row in history], [2, 1])

    def test_aktive_tracks_werden_einzeln_beantwortet(self):
        view = self.results().view(100.6, [1, 2, 99])
        self.assertEqual(sorted(view["active"]), ["1", "2"])
        self.assertEqual(view["active"]["1"]["m3a_scores"], [0.2, 0.5])

    # -- Abgrenzung zur echten Erkennung -----------------------------------

    def test_kein_feld_behauptet_eine_startnummer(self):
        view = self.results().view(100.9, [1, 2, 3])
        felder = keys_anywhere(view)
        for name in FORBIDDEN:
            self.assertNotIn(name, felder)
        # Was 'bib' heisst, darf nur über die Eignung sprechen.
        self.assertEqual({f for f in felder if f.startswith("bib")}, set())

    def test_jeder_datensatz_weist_sich_als_eignung_aus(self):
        for row in self.results().view(100.9, [1, 2]).get("active").values():
            self.assertEqual(row["kind"], bibresults.KIND_CANDIDATE)
            self.assertIsNone(row["recognition"])

    def test_erkennungsdatensatz_ist_unterscheidbar(self):
        self.assertTrue(bibresults.describes_recognition(RECOGNITION_ROW))
        for row in M3A_TRACKS:
            self.assertFalse(bibresults.describes_recognition(row))

    def test_erkennungszeile_wird_nicht_als_eignung_umgedeutet(self):
        """Käme eines Tages eine gelesene Nummer in dieselbe Datei."""
        write_m3a(self.dir, tracks=M3A_TRACKS + [RECOGNITION_ROW])
        results = self.results()
        self.assertEqual(sorted(results.tracks), [1, 2, 3])
        self.assertEqual(results.skipped, 1)
        self.assertEqual(results.tracks[1]["candidates"][0]["m3a_score"], 0.2)

    def test_score_heisst_m3a_score(self):
        """Der Name trägt die Aussage: Bildgüte, keine Erkennungssicherheit."""
        view = self.results().view(100.9, [1])["active"]["1"]
        self.assertIn("m3a_scores", view)
        self.assertNotIn("scores", view)


# ---------------------------------------------------------------------------
# Das Finden der Ausgabe
# ---------------------------------------------------------------------------


class BibLibraryTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        write_m3a(self.dir)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_szene_wird_am_dateinamen_gefunden(self):
        library = bibresults.BibLibrary(self.dir)
        self.assertEqual(sorted(library.results("lauf").tracks), [1, 2, 3])

    def test_ohne_verzeichnis_gibt_es_nichts(self):
        self.assertIsNone(bibresults.BibLibrary(None).results("lauf"))

    def test_unbekannte_szene_gibt_nichts(self):
        self.assertIsNone(bibresults.BibLibrary(self.dir).results("anderer-lauf"))

    def test_kein_pfadausbruch_ueber_den_szenennamen(self):
        library = bibresults.BibLibrary(self.dir)
        for scene in ("../lauf", "a/b", "..", "", "/etc"):
            self.assertIsNone(library.path_for(scene), scene)

    def test_geaenderte_datei_wird_neu_gelesen(self):
        library = bibresults.BibLibrary(self.dir)
        self.assertEqual(len(library.results("lauf").tracks), 3)
        write_m3a(self.dir, tracks=M3A_TRACKS[:1])
        self.assertEqual(len(library.results("lauf").tracks), 1)


# ---------------------------------------------------------------------------
# Der Weg über den Server
# ---------------------------------------------------------------------------


class ServerBibTestCase(unittest.TestCase):
    """Server mit Trackdaten und -- je nach Test -- einer M3a-Ausgabe."""

    with_m3a = True

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "debug").mkdir()
        self.video = self.root / "debug" / "lauf.mp4"
        self.video.write_bytes(b"kein echtes Video")
        self.rel = "debug/lauf.mp4"

        summaries = [
            {"track_id": 1, "role": "athlete", "role_score": 0.94,
             "state": "confirmed", "duration": 0.9, "number_of_detections": 10},
            {"track_id": 2, "role": "athlete", "role_score": 0.71,
             "state": "confirmed", "duration": 0.2, "number_of_detections": 3},
            {"track_id": 3, "role": "unknown", "role_score": 0.0,
             "state": "provisional", "duration": 0.4, "number_of_detections": 5},
        ]
        (self.root / "debug" / "lauf.tracks.jsonl").write_text(
            "\n".join(json.dumps(r) for r in summaries) + "\n", encoding="utf-8"
        )

        # Bild n liegt bei Quellsekunde 100.0 + n/10. Bild 8 bleibt leer --
        # eine Luecke ohne Beobachtung, wie sie in echten Laeufen vorkommt.
        observations = []
        for frame in range(10):
            if frame == 8:
                continue
            observations.append({
                "timestamp": round(100.0 + frame * 0.1, 3), "track_id": 1,
                "class": "person", "confidence": 0.9, "bbox": [10, 20, 60, 220],
                "frame": frame, "state": "confirmed",
            })
        for frame in (5, 6, 7):
            observations.append({
                "timestamp": round(100.0 + frame * 0.1, 3), "track_id": 2,
                "class": "person", "confidence": 0.4, "bbox": [300, 100, 330, 180],
                "frame": frame, "state": "confirmed",
            })
        for frame in range(5):
            observations.append({
                "timestamp": round(100.0 + frame * 0.1, 3), "track_id": 3,
                "class": "person", "confidence": 0.3, "bbox": [600, 100, 620, 150],
                "frame": frame, "state": "provisional",
            })
        (self.root / "debug" / "lauf.jsonl").write_text(
            "\n".join(json.dumps(r) for r in observations) + "\n", encoding="utf-8"
        )

        self.m3a = self.root / "anderswo" / "m3a-candidates"
        if self.with_m3a:
            write_m3a(self.m3a)

        self.reviews = self.root / "review" / "reviews.json"
        self.reviews.parent.mkdir()
        self.httpd = server.build_server(
            self.root, self.reviews, "127.0.0.1", 0,
            m3a=self.m3a if self.with_m3a else None,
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
        url = f"http://127.0.0.1:{self.port}{path}"
        with urllib.request.urlopen(url, timeout=5) as response:
            return json.loads(response.read())

    def frame(self, number: int):
        return self.get_json(f"/api/tracks/frame?path={self.rel}&frame={number}")

    # -- Anzeige -----------------------------------------------------------

    def test_lauf_meldet_vorhandene_m3a_daten(self):
        self.assertTrue(self.get_json(f"/api/tracks?path={self.rel}")["has_bib"])

    def test_bild_liefert_die_eignung_der_aktiven_tracks(self):
        data = self.frame(3)
        self.assertTrue(data["bib"]["available"])
        self.assertAlmostEqual(data["bib"]["timestamp"], 100.3)
        eins = data["bib"]["active"]["1"]
        self.assertEqual(eins["stage"], "kandidat")
        self.assertEqual(eins["m3a_scores"], [0.2])
        self.assertEqual(eins["candidate_total"], 3)

    def test_der_verlauf_waechst_mit_dem_video(self):
        self.assertEqual(self.frame(3)["bib"]["active"]["1"]["m3a_scores"], [0.2])
        self.assertEqual(
            self.frame(6)["bib"]["active"]["1"]["m3a_scores"], [0.2, 0.5]
        )
        self.assertEqual(
            self.frame(9)["bib"]["active"]["1"]["m3a_scores"], [0.2, 0.5, 0.9]
        )

    def test_am_anfang_ist_nichts_von_spaeter_zu_sehen(self):
        data = self.frame(0)
        self.assertEqual(data["bib"]["active"]["1"]["stage"], "wartet")
        self.assertEqual(data["bib"]["active"]["1"]["m3a_scores"], [])
        self.assertEqual(
            [row["track_id"] for row in data["bib"]["history"]], [1]
        )

    def test_nicht_betrachteter_track_bleibt_stumm(self):
        data = self.frame(2)
        self.assertEqual(data["bib"]["active"]["3"]["stage"], "aus")
        self.assertNotIn(3, [row["track_id"] for row in data["bib"]["history"]])

    def test_luecke_ohne_beobachtung_behaelt_den_quellzeitpunkt(self):
        """Bild 8 hat keine Beobachtung; die Anzeige darf nicht zurückfallen."""
        data = self.frame(8)
        self.assertIsNone(data["timestamp"])      # unverändertes Verhalten
        self.assertEqual(data["observations"], [])
        self.assertAlmostEqual(data["bib"]["timestamp"], 100.7)
        self.assertEqual(
            [row["track_id"] for row in data["bib"]["history"]], [2, 1]
        )

    def test_keine_startnummer_in_der_antwort(self):
        felder = keys_anywhere(self.frame(9)["bib"])
        for name in FORBIDDEN:
            self.assertNotIn(name, felder)

    def test_m3a_dateien_werden_nur_gelesen(self):
        path = self.m3a / "lauf" / "tracks.jsonl"
        vorher = (path.read_bytes(), path.stat().st_mtime_ns)
        for number in range(10):
            self.frame(number)
        self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), vorher)

    # -- Bestehendes bleibt ------------------------------------------------

    def test_bestehende_trackantwort_bleibt_vollstaendig(self):
        data = self.get_json(f"/api/tracks?path={self.rel}")
        for key in ("has_tracks", "frames", "fps", "tracks", "spans", "session",
                    "coverage", "evaluation"):
            self.assertIn(key, data)
        self.assertEqual(sorted(data["tracks"]), ["1", "2", "3"])

    def test_bestehende_bildantwort_bleibt_vollstaendig(self):
        data = self.frame(6)
        self.assertEqual(data["path"], self.rel)
        self.assertEqual(data["frame"], 6)
        self.assertAlmostEqual(data["timestamp"], 100.6)
        self.assertEqual(
            sorted(row["track_id"] for row in data["observations"]), [1, 2]
        )

    def test_bewertung_funktioniert_weiterhin(self):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/ground-truth/track",
            data=json.dumps({"path": self.rel, "track_id": 1,
                             "human_role": "athlete", "frame": 3}).encode(),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            session = json.loads(response.read())["session"]
        self.assertEqual(session["tracks"]["1"]["human_role"], "athlete")


class ServerOhneM3aTestCase(ServerBibTestCase):
    """Derselbe Server ohne M3a-Ausgabe -- der Normalfall."""

    with_m3a = False

    # Was M3a betrifft, gilt hier das Gegenteil; der Rest wird geerbt.
    def test_lauf_meldet_vorhandene_m3a_daten(self):
        self.assertFalse(self.get_json(f"/api/tracks?path={self.rel}")["has_bib"])

    def test_bild_liefert_die_eignung_der_aktiven_tracks(self):
        data = self.frame(3)
        self.assertFalse(data["bib"]["available"])
        self.assertEqual(data["bib"]["active"], {})
        self.assertEqual(data["bib"]["history"], [])

    def test_der_verlauf_waechst_mit_dem_video(self):
        for number in (3, 6, 9):
            self.assertEqual(self.frame(number)["bib"]["history"], [])

    def test_am_anfang_ist_nichts_von_spaeter_zu_sehen(self):
        self.assertEqual(self.frame(0)["bib"]["active"], {})

    def test_nicht_betrachteter_track_bleibt_stumm(self):
        self.assertEqual(self.frame(2)["bib"]["active"], {})

    def test_luecke_ohne_beobachtung_behaelt_den_quellzeitpunkt(self):
        data = self.frame(8)
        self.assertIsNone(data["timestamp"])
        self.assertFalse(data["bib"]["available"])

    def test_m3a_dateien_werden_nur_gelesen(self):
        self.assertFalse((self.m3a / "lauf" / "tracks.jsonl").exists())
        for number in range(10):
            self.frame(number)
        self.assertFalse(self.m3a.exists())


# ---------------------------------------------------------------------------
# Quellzeitpunkt eines Bildes
# ---------------------------------------------------------------------------


class TimeOfTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "debug").mkdir()
        self.video = self.root / "debug" / "lauf.mp4"
        self.video.write_bytes(b"x")
        (self.root / "debug" / "lauf.tracks.jsonl").write_text(
            json.dumps({"track_id": 1, "role": "athlete", "state": "confirmed"}) + "\n",
            encoding="utf-8",
        )
        rows = [
            {"timestamp": 10.0, "track_id": 1, "bbox": [0, 0, 1, 1], "frame": 0},
            {"timestamp": 10.5, "track_id": 1, "bbox": [0, 0, 1, 1], "frame": 5},
        ]
        (self.root / "debug" / "lauf.jsonl").write_text(
            "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8"
        )
        self.data = groundtruth.TrackData(self.video, self.root).load()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_bekanntes_bild(self):
        self.assertEqual(self.data.time_of(0), 10.0)
        self.assertEqual(self.data.time_of(5), 10.5)

    def test_luecke_nimmt_das_letzte_bekannte_bild(self):
        self.assertEqual(self.data.time_of(3), 10.0)
        self.assertEqual(self.data.time_of(99), 10.5)

    def test_vor_der_ersten_beobachtung_gibt_es_keinen_zeitpunkt(self):
        self.assertIsNone(groundtruth.TrackData(
            self.video, self.root
        ).load().time_of(-1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
