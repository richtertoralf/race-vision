#!/usr/bin/env python3
"""Tests für den Sichtungsserver.

Aufruf:
    python3 review/test_server.py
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

import server  # noqa: E402


class ServerTestCase(unittest.TestCase):
    """Startet für jeden Test einen Server auf einem freien Port."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

        # Videobaum aufbauen: der Inhalt ist für die Tests beliebig.
        (self.root / "rollski" / "finish-live").mkdir(parents=True)
        (self.root / "crosslauf" / "finish-live").mkdir(parents=True)
        self.big = self.root / "rollski" / "finish-live" / "a.mp4"
        self.big.write_bytes(bytes(range(256)) * 8)  # 2048 Bytes
        (self.root / "crosslauf" / "finish-live" / "b.mp4").write_bytes(b"xyz")
        (self.root / "crosslauf" / "notizen.txt").write_text("kein Video")

        self.reviews = self.root / "review" / "reviews.json"
        self.reviews.parent.mkdir()

        self.httpd = server.build_server(self.root, self.reviews, "127.0.0.1", 0)
        # ffprobe im Test nicht aufrufen: die Dateien sind keine echten Videos.
        self.httpd.RequestHandlerClass.library._ffprobe = None
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)
        self.tmp.cleanup()

    # -- Hilfsfunktionen ---------------------------------------------------

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.port}{path}"

    def get(self, path: str, headers: dict | None = None):
        request = urllib.request.Request(self.url(path), headers=headers or {})
        return urllib.request.urlopen(request, timeout=5)

    def get_json(self, path: str):
        with self.get(path) as response:
            return json.loads(response.read())

    def post(self, path: str, payload: dict):
        request = urllib.request.Request(
            self.url(path),
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            return json.loads(response.read())

    def restart(self) -> None:
        """Server neu starten, um die Persistenz zu prüfen."""
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)
        self.httpd = server.build_server(self.root, self.reviews, "127.0.0.1", 0)
        self.httpd.RequestHandlerClass.library._ffprobe = None
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    # -- Videosuche --------------------------------------------------------

    def test_findet_videos_rekursiv_und_gruppiert_nach_verzeichnis(self):
        data = self.get_json("/api/videos")
        names = [g["name"] for g in data["groups"]]
        self.assertEqual(names, ["crosslauf", "rollski"])
        paths = [v["path"] for g in data["groups"] for v in g["videos"]]
        self.assertEqual(
            paths,
            ["crosslauf/finish-live/b.mp4", "rollski/finish-live/a.mp4"],
        )

    def test_nicht_video_dateien_werden_ignoriert(self):
        data = self.get_json("/api/videos")
        paths = [v["path"] for g in data["groups"] for v in g["videos"]]
        self.assertNotIn("crosslauf/notizen.txt", paths)

    def test_neue_datei_erscheint_ohne_neustart(self):
        (self.root / "biathlon").mkdir()
        (self.root / "biathlon" / "neu.mp4").write_bytes(b"neu")
        data = self.get_json("/api/videos")
        paths = [v["path"] for g in data["groups"] for v in g["videos"]]
        self.assertIn("biathlon/neu.mp4", paths)

    def test_videos_sind_zunaechst_ungeprueft(self):
        data = self.get_json("/api/videos")
        for group in data["groups"]:
            for video in group["videos"]:
                self.assertEqual(video["status"], "ungeprueft")

    # -- Bewertungen -------------------------------------------------------

    def test_status_und_notiz_werden_gespeichert(self):
        result = self.post(
            "/api/review",
            {
                "path": "rollski/finish-live/a.mp4",
                "status": "geeignet",
                "note": "Startnummern gut sichtbar",
            },
        )
        self.assertEqual(result["entry"]["status"], "geeignet")
        self.assertEqual(result["entry"]["note"], "Startnummern gut sichtbar")

        stored = json.loads(self.reviews.read_text(encoding="utf-8"))
        entry = stored["videos"]["rollski/finish-live/a.mp4"]
        self.assertEqual(entry["status"], "geeignet")

    def test_bewertung_ueberlebt_neustart(self):
        self.post(
            "/api/review",
            {"path": "rollski/finish-live/a.mp4", "status": "ungeeignet", "note": "leer"},
        )
        self.restart()
        data = self.get_json("/api/videos")
        video = next(
            v
            for g in data["groups"]
            for v in g["videos"]
            if v["path"] == "rollski/finish-live/a.mp4"
        )
        self.assertEqual(video["status"], "ungeeignet")
        self.assertEqual(video["note"], "leer")

    def test_unbekannter_status_wird_abgelehnt(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.post(
                "/api/review",
                {"path": "rollski/finish-live/a.mp4", "status": "vielleicht"},
            )
        self.assertEqual(ctx.exception.code, 400)

    def test_bewertung_fuer_unbekanntes_video_wird_abgelehnt(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.post("/api/review", {"path": "gibt/es/nicht.mp4", "status": "geeignet"})
        self.assertEqual(ctx.exception.code, 404)

    def test_zuruecksetzen_auf_ungeprueft_raeumt_den_eintrag_auf(self):
        path = "rollski/finish-live/a.mp4"
        self.post("/api/review", {"path": path, "status": "geeignet"})
        self.post("/api/review", {"path": path, "status": "ungeprueft", "note": ""})
        stored = json.loads(self.reviews.read_text(encoding="utf-8"))
        self.assertNotIn(path, stored["videos"])

    # -- Zeitmarken --------------------------------------------------------

    def test_zeitmarken_werden_sortiert_gespeichert(self):
        path = "rollski/finish-live/a.mp4"
        self.post("/api/marks/add", {"path": path, "t": 517.4, "note": "Pulk"})
        result = self.post("/api/marks/add", {"path": path, "t": 154.25, "note": "BIB"})
        marks = result["entry"]["marks"]
        self.assertEqual([m["t"] for m in marks], [154.25, 517.4])
        self.assertEqual(marks[0]["note"], "BIB")

    def test_zeitmarke_aendern_und_loeschen(self):
        path = "rollski/finish-live/a.mp4"
        self.post("/api/marks/add", {"path": path, "t": 12.0, "note": "alt"})
        result = self.post("/api/marks/update", {"path": path, "t": 12.0, "note": "neu"})
        self.assertEqual(result["entry"]["marks"][0]["note"], "neu")
        result = self.post("/api/marks/delete", {"path": path, "t": 12.0})
        self.assertEqual(result["entry"].get("marks", []), [])

    def test_zeitmarken_ueberleben_neustart(self):
        path = "crosslauf/finish-live/b.mp4"
        self.post("/api/marks/add", {"path": path, "t": 8.5, "note": "frontal"})
        self.restart()
        data = self.get_json("/api/videos")
        video = next(
            v for g in data["groups"] for v in g["videos"] if v["path"] == path
        )
        self.assertEqual(video["marks"][0]["t"], 8.5)
        self.assertEqual(video["marks"][0]["note"], "frontal")

    # -- Auslieferung der Videos ------------------------------------------

    def test_vollstaendige_auslieferung(self):
        with self.get("/media/rollski/finish-live/a.mp4") as response:
            body = response.read()
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers["Accept-Ranges"], "bytes")
            self.assertEqual(len(body), 2048)

    def test_range_request_liefert_teilinhalt(self):
        with self.get(
            "/media/rollski/finish-live/a.mp4", {"Range": "bytes=100-199"}
        ) as response:
            body = response.read()
        self.assertEqual(response.status, 206)
        self.assertEqual(response.headers["Content-Range"], "bytes 100-199/2048")
        self.assertEqual(response.headers["Content-Length"], "100")
        self.assertEqual(len(body), 100)
        self.assertEqual(body, self.big.read_bytes()[100:200])

    def test_offenes_range_bis_dateiende(self):
        with self.get(
            "/media/rollski/finish-live/a.mp4", {"Range": "bytes=2000-"}
        ) as response:
            body = response.read()
        self.assertEqual(response.status, 206)
        self.assertEqual(response.headers["Content-Range"], "bytes 2000-2047/2048")
        self.assertEqual(len(body), 48)

    def test_suffix_range_liefert_letzte_bytes(self):
        with self.get(
            "/media/rollski/finish-live/a.mp4", {"Range": "bytes=-10"}
        ) as response:
            body = response.read()
        self.assertEqual(response.status, 206)
        self.assertEqual(response.headers["Content-Range"], "bytes 2038-2047/2048")
        self.assertEqual(body, self.big.read_bytes()[-10:])

    def test_ungueltiges_range_wird_abgelehnt(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/media/rollski/finish-live/a.mp4", {"Range": "bytes=9000-9100"})
        self.assertEqual(ctx.exception.code, 416)

    def test_head_liefert_groesse_ohne_inhalt(self):
        request = urllib.request.Request(
            self.url("/media/rollski/finish-live/a.mp4"), method="HEAD"
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            self.assertEqual(response.headers["Content-Length"], "2048")
            self.assertEqual(response.headers["Accept-Ranges"], "bytes")
            self.assertEqual(response.read(), b"")

    def test_pfad_ausbruch_wird_verhindert(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/media/../../etc/passwd")
        self.assertEqual(ctx.exception.code, 404)

    # -- Oberfläche --------------------------------------------------------

    def test_startseite_und_statische_dateien(self):
        with self.get("/") as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"Videosichtung", response.read())
        for name in ("app.js", "common.js", "race-vision.css"):
            with self.get(f"/static/{name}") as response:
                self.assertEqual(response.status, 200)



class TestQuellenvorschlag(unittest.TestCase):
    """Ein falscher Vorschlag ist schlimmer als gar keiner.

    Der Vorschlag wandert in der Oberflaeche in das Quellenfeld und wird mit
    dem ersten Urteil gespeichert. Was hier danebengeht, steht danach als
    Tatsache in der Ground Truth -- genau so sind dort
    ``debug/rollski-1200s.mp4`` und ``debug/dicht-fps10.mp4`` gelandet.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "debug").mkdir()
        (self.root / "rollski" / "finish-live").mkdir(parents=True)
        self.addCleanup(self.tmp.cleanup)

    def _video(self, rel, *siblings):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
        for suffix in siblings:
            Path(str(path.with_suffix("")) + suffix).write_text("")
        return rel

    def _library(self):
        return server.Library(self.root)

    def test_aeltere_debugvideos_ohne_tracks_datei_gelten_trotzdem_als_ausgabe(self):
        """Der eigentliche Fehler: M1-Laeufe haben nur '.jsonl' geschrieben."""
        self._video("debug/rollski-1200s.mp4", ".jsonl")
        echt = self._video("rollski/finish-live/2026-09-13_08-38-04.mp4")
        lauf = self._video("debug/m2-B-rollski-sport.mp4", ".tracks.jsonl", ".jsonl")
        self.assertEqual(self._library().guess_source(lauf), echt)

    def test_bei_gleichstand_wird_nicht_geraten(self):
        self._video("rollski/finish-live/a-rollski.mp4")
        self._video("rollski/finish-live/b-rollski.mp4")
        lauf = self._video("debug/m2-B-rollski-sport.mp4", ".tracks.jsonl")
        self.assertEqual(self._library().guess_source(lauf), "")

    def test_ohne_treffer_kein_vorschlag(self):
        self._video("rollski/finish-live/irgendwas.mp4")
        lauf = self._video("debug/m2-B-sayda-dicht.mp4", ".tracks.jsonl")
        self.assertEqual(self._library().guess_source(lauf), "")

    def test_eindeutiger_treffer_wird_weiterhin_vorgeschlagen(self):
        echt = self._video("rollski/finish-live/2026-09-13_08-38-04.mp4")
        self._video("crosslauf/finish-live/2026-09-19_09-31-03.mp4")
        lauf = self._video("debug/m2-B-rollski-sport.mp4", ".tracks.jsonl")
        self.assertEqual(self._library().guess_source(lauf), echt)

class TestAnnotationSets(unittest.TestCase):
    """Named annotation sets next to the original BIB dataset list."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.reviews = root / "review" / "reviews.json"
        set_dir = self.reviews.parent / "annotation_sets" / "demo"
        (set_dir / "crops" / "s" / "track-0001").mkdir(parents=True)
        (set_dir / "crops" / "s" / "track-0001" / "t1.jpg").write_bytes(b"\xff\xd8bild")
        (root / "geheim.jpg").write_bytes(b"x")
        self.set_dir = set_dir
        (set_dir / "worklist.json").write_text(json.dumps({
            "name": "demo", "schema": {"require_owner": True, "require_readability": True},
            "image_root": str(set_dir / "crops"),
            "images": [{"scene": "s", "crop": "track-0001/t1.jpg", "track_id": 1, "timestamp": 1.0,
                        "person_in_crop": [0, 0, 5, 5]}]}))
        self.httpd = server.build_server(root, self.reviews, "127.0.0.1", 0)
        self.httpd.RequestHandlerClass.library._ffprobe = None
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)
        self.tmp.cleanup()

    def request(self, path: str, payload: dict | None = None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as res:
                return res.status, res.read()
        except urllib.error.HTTPError as err:
            return err.code, err.read()

    def test_set_is_listed_and_served(self):
        status, body = self.request("/api/annotation/worklist?set=demo")
        data = json.loads(body)
        self.assertEqual(status, 200)
        self.assertTrue(data["schema"]["require_owner"])
        self.assertEqual(data["image_prefix"], "/media-annotation/demo/")
        self.assertEqual(data["progress"]["incomplete"], 0)
        self.assertEqual(data["set_progress"]["demo"]["total"], 1)
        self.assertEqual(data["set_progress"]["demo"]["open"], 1)
        status, body = self.request("/media-annotation/demo/s/track-0001/t1.jpg")
        self.assertEqual((status, body), (200, b"\xff\xd8bild"))
        status, _ = self.request("/media-annotation/demo/../../../geheim.jpg")
        self.assertIn(status, (403, 404))

    def test_pair_without_decision_is_reported_incomplete(self):
        # A stored flag from an older rule is recomputed in the worklist response.
        (self.set_dir / "worklist.json").write_text(json.dumps({
            "name": "demo", "schema": {"require_owner": True, "require_readability": True},
            "image_root": str(self.set_dir / "crops"),
            "images": [{"scene": "s", "crop": "track-0001/t1.jpg", "track_id": 1, "timestamp": 0.0,
                        "person_in_crop": None}]}))
        (self.set_dir / "ground_truth.json").write_text(json.dumps({"version": 1, "images": {
            "s/track-0001/t1.jpg": {"scene": "s", "track_id": 1, "timestamp": 0.0, "frame": None,
                                    "state": "no_bib_visible", "boxes": [], "note": "", "complete": True}}}))
        self.httpd.RequestHandlerClass.annotation_sets["demo"] = (
            server.annotation.Worklist(self.set_dir / "worklist.json"),
            server.annotation.BibBoxStore(self.set_dir / "ground_truth.json"))
        _, body = self.request("/api/annotation/worklist?set=demo")
        data = json.loads(body)
        self.assertFalse(data["images"][0]["annotation"]["complete"])
        self.assertEqual(data["progress"]["incomplete"], 1)
        _, body = self.request("/api/annotation/box", {
            "set": "demo", "key": "s/track-0001/t1.jpg", "scene": "s", "track_id": 1, "timestamp": 0.0,
            "state": "no_bib_visible", "boxes": [], "note": "gleich"})
        self.assertTrue(json.loads(body)["entry"]["complete"])

    def test_owner_is_validated_and_stored_in_the_set(self):
        status, body = self.request("/api/annotation/box", {
            "set": "demo", "key": "s/track-0001/t1.jpg", "scene": "s", "track_id": 1, "timestamp": 1.0,
            "state": "boxes", "boxes": [{"x1": 0, "y1": 0, "x2": 3, "y2": 3, "target_track": True}]})
        self.assertEqual(status, 200)
        self.assertFalse(json.loads(body)["entry"]["complete"])
        self.assertTrue((self.set_dir / "ground_truth.json").is_file())
        self.assertFalse((self.reviews.parent / "bib_box_ground_truth.json").exists())
        status, _ = self.request("/api/annotation/box", {
            "set": "demo", "key": "s/track-0001/t1.jpg", "scene": "s", "track_id": 1, "timestamp": 1.0,
            "state": "boxes", "boxes": [{"x1": 0, "y1": 0, "x2": 3, "y2": 3, "target_track": "ja"}]})
        self.assertEqual(status, 400)

    def test_unknown_set_and_default_list(self):
        status, _ = self.request("/api/annotation/worklist?set=gibtsnicht")
        self.assertEqual(status, 404)
        status, body = self.request("/api/annotation/worklist")
        self.assertEqual(status, 200)
        self.assertFalse(json.loads(body)["available"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
