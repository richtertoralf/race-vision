#!/usr/bin/env python3
"""Tests fuer den Holdout-Review (Schichten, Auswahl, Urteile, Auswertung, Server).

Aufruf:
    python3 review/test_holdout_review.py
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

import holdout_review as hr  # noqa: E402
import server  # noqa: E402


def track(**kw) -> dict:
    base = {"state": "confirmed", "role": "athlete", "bib_eligible": True}
    base.update(kw)
    return base


def obs(t: float, h: float, conf: float = 0.9) -> dict:
    return {"timestamp": t, "bbox": [0.0, 0.0, 10.0, h], "confidence": conf}


class TestSchichten(unittest.TestCase):
    def test_faktorisiert_nach_geometrie_lifecycle_und_rolle(self):
        self.assertEqual(hr.assign_stratum(track(), True), "reference")
        self.assertEqual(hr.assign_stratum(track(role="unknown"), True), "role_blocked")
        self.assertEqual(hr.assign_stratum(track(state="provisional", role="unknown"), True),
                         "lifecycle_blocked")
        # Ohne geeignetes Bild zaehlt weder Rolle noch Lifecycle.
        self.assertEqual(hr.assign_stratum(track(role="unknown"), False), "geometry_blocked")
        self.assertEqual(hr.assign_stratum(track(state="provisional"), False), "provisional_other")


class TestBildauswahl(unittest.TestCase):
    def test_zeitlich_verteilt_und_groesstes_bild_dabei(self):
        observations = [obs(t / 10, 200 + (50 if t == 37 else 0)) for t in range(100)]
        chosen = hr.spread(observations, 4)
        times = [o["timestamp"] for o in chosen]
        self.assertEqual(times, sorted(times))
        self.assertIn(3.7, times)
        self.assertIn(0.0, times)
        self.assertIn(9.9, times)
        self.assertLessEqual(len(chosen), 5)

    def test_mindestabstand(self):
        observations = [obs(0.0, 200), obs(0.1, 210), obs(0.2, 200)]
        self.assertEqual([o["timestamp"] for o in hr.spread(observations, 4, min_spacing=0.3)], [0.1])

    def test_leiter_je_band_ein_bild(self):
        observations = [obs(1.0, 105), obs(2.0, 110, conf=0.95), obs(3.0, 130), obs(4.0, 170), obs(5.0, 250)]
        ladder = hr.ladder_frames(observations, 1000)
        self.assertEqual([(band, o["timestamp"]) for band, o in ladder],
                         [("10-12", 2.0), ("12-15", 3.0), ("15-18", 4.0)])

    def test_stichprobe_reproduzierbar(self):
        population = {"a": [{"scene": "s", "track_id": i} for i in range(50)],
                      "b": [{"scene": "s", "track_id": i} for i in range(3)]}
        first = hr.draw_sample(population, {"a": 10, "b": 10}, seed=7)
        again = hr.draw_sample(population, {"a": 10, "b": 10}, seed=7)
        other = hr.draw_sample(population, {"a": 10, "b": 10}, seed=8)
        self.assertEqual(first, again)
        self.assertNotEqual(first["a"], other["a"])
        self.assertEqual(len(first["a"]), 10)
        self.assertEqual(len(first["b"]), 3)


class TestUrteile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "judgements.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_validierung(self):
        with self.assertRaises(ValueError):
            hr.validate_answers({"person": "official"}, [])
        with self.assertRaises(ValueError):
            hr.validate_answers({"farbe": "rot"}, [])
        with self.assertRaises(ValueError):
            hr.validate_answers({"person": "athlete", "bib": "readable", "ladder": {"x": "readable"}}, ["y"])

    def test_abhaengige_antworten_fallen_weg(self):
        cleaned = hr.validate_answers(
            {"person": "not_athlete", "bib": "readable", "not_visible_reason": "view",
             "ladder": {"y": "readable"}}, ["y"])
        self.assertEqual(cleaned, {"person": "not_athlete", "bib": "readable"})

    def test_vollstaendigkeit_mit_leiter(self):
        base = {"person": "athlete", "bib": "visible"}
        self.assertTrue(hr.is_complete(base, []))
        self.assertFalse(hr.is_complete(base, ["a", "b"]))
        self.assertFalse(hr.is_complete({**base, "ladder": {"a": "readable"}}, ["a", "b"]))
        self.assertTrue(hr.is_complete({**base, "ladder": {"a": "readable", "b": "not_visible"}}, ["a", "b"]))
        # Ohne sichtbare BIB wird die Leiter nicht gefragt.
        self.assertTrue(hr.is_complete({"person": "athlete", "bib": "not_visible"}, ["a"]))
        self.assertFalse(hr.is_complete({"person": "athlete"}, []))
        # Bei Nicht-Athleten und Boxfehlern ist die BIB-Frage nicht erforderlich.
        self.assertTrue(hr.is_complete({"person": "not_athlete"}, ["a"]))
        self.assertTrue(hr.is_complete({"person": "box_error"}, []))
        self.assertFalse(hr.is_complete({"person": "unclear"}, []))
        self.assertFalse(hr.is_complete({"bib": "unclear"}, []))

    def test_speichern_ueberlebt_neustart_und_zuruecksetzen(self):
        store = hr.JudgementStore(self.path, "r1")
        entry = store.save("x/track-0001", {"person": "athlete", "bib": "not_visible"}, [], note="n")
        self.assertTrue(entry["complete"])
        again = hr.JudgementStore(self.path, "r1")
        self.assertEqual(again.snapshot()["x/track-0001"]["note"], "n")
        again.clear("x/track-0001")
        self.assertEqual(hr.JudgementStore(self.path, "r1").snapshot(), {})

    def test_fremde_urteilsdatei_wird_abgelehnt(self):
        hr.JudgementStore(self.path, "r1").save("a", {"person": "athlete"}, [])
        with self.assertRaises(SystemExit):
            hr.JudgementStore(self.path, "r2")


def frame(fid: str, px: float, band: str | None = None) -> dict:
    out = {"id": fid, "file": f"frames/s/track-0001/{fid}.jpg", "timestamp": 1.0, "bbox": [0, 0, 10, px],
           "height_px": px, "height_ratio": px / 1080, "confidence": 0.9,
           "crop_bbox": [0, 0, 20, px + 10], "person_in_crop": [0, 0, 10, px]}
    if band:
        out["band"] = band
    return out


def manifest() -> dict:
    items = [
        {"item_id": "s/track-0001", "order": 1, "source": "q", "scene": "s", "segment": "a",
         "segment_kind": "active", "video": "v.mp4", "width": 1920, "height": 1080, "track_id": 1,
         "stratum": "reference", "role": "athlete", "state": "confirmed", "role_score": 0.9,
         "bib_reason": "geeignet", "bib_eligible": True, "frames": [frame("t1", 300)],
         "ladder": [frame("l1", 120, "10-12"), frame("l2", 150, "12-15")]},
        {"item_id": "s/track-0002", "order": 0, "source": "q", "scene": "s", "segment": "a",
         "segment_kind": "negative", "video": "v.mp4", "width": 1920, "height": 1080, "track_id": 2,
         "stratum": "role_blocked", "role": "unknown", "state": "confirmed", "role_score": 0.1,
         "bib_reason": "Rolle", "bib_eligible": False, "frames": [frame("t1", 300)], "ladder": []},
    ]
    return {"version": 2, "review_id": "test_review", "run_dir": "x", "items": items,
            "population": {"q": {"reference": 10, "role_blocked": 1}},
            "sample_sizes": {"q": {"reference": 1, "role_blocked": 1}}}


class TestAuswertung(unittest.TestCase):
    def test_wilson(self):
        lo, hi = hr.wilson(0, 10)
        self.assertEqual(lo, 0.0)
        self.assertAlmostEqual(hi, 0.2775, places=3)
        self.assertIsNone(hr.wilson(0, 0))

    def test_nur_vollstaendige_urteile_hochrechnung_und_leiter(self):
        judgements = {
            "s/track-0001": {"complete": True, "answers": {
                "person": "athlete", "bib": "readable", "ladder": {"l1": "not_visible", "l2": "readable"}}},
            "s/track-0002": {"complete": True, "answers": {"person": "athlete", "bib": "not_visible",
                                                           "not_visible_reason": "view"}},
        }
        report = hr.build_report(manifest(), judgements)
        rows = {r["stratum"]: r for r in report["strata"] if r["source"] == "q"}
        self.assertAlmostEqual(rows["reference"]["relevant_tracks_est"]["est"], 10.0)
        self.assertFalse(rows["reference"]["census"])
        self.assertTrue(rows["role_blocked"]["census"])
        self.assertEqual(rows["role_blocked"]["not_visible_reasons"], {"view": 1})
        ladder = {r["px_bin"]: r for r in report["ladder_by_px"]}
        self.assertEqual(ladder["100-130 px"]["readable"]["k"], 0)
        self.assertEqual(ladder["130-160 px"]["readable"]["k"], 1)
        self.assertEqual(report["status"]["ladder_answered_frames"], 2)
        # Das gespeicherte Flag zaehlt nicht; eine fehlende Leiter verwirft
        # das Personen-/BIB-Urteil nicht, ein fehlendes BIB-Urteil schon.
        judgements["s/track-0001"]["complete"] = False
        del judgements["s/track-0001"]["answers"]["ladder"]
        report = hr.build_report(manifest(), judgements)
        self.assertEqual(report["ladder_by_px"], [])
        self.assertEqual(report["status"]["gate_evaluable"], 2)
        self.assertEqual(report["status"]["ladder_answered_frames"], 0)
        del judgements["s/track-0001"]["answers"]["bib"]
        report = hr.build_report(manifest(), judgements)
        self.assertEqual(report["status"]["not_evaluable"], ["s/track-0001"])
        self.assertIn("Vollerhebung", hr.render_markdown(report))


class TestVerify(unittest.TestCase):
    def test_meldet_jede_abweichung(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            review = root / "rev"
            run = root / "run"
            (review / "frames/s/track-0001").mkdir(parents=True)
            run.mkdir()
            image = review / "frames/s/track-0001/t1.jpg"
            image.write_bytes(b"bild")
            (run / "config.json").write_text("{}")
            m = manifest()
            for item in m["items"]:
                for f in item["frames"] + item["ladder"]:
                    f["file"] = "frames/s/track-0001/t1.jpg"
                    f["sha256"] = hashlib.sha256(b"bild").hexdigest()
            m["run_dir"] = "run"
            m["provenance_sha256"] = {"config.json": hashlib.sha256(b"{}").hexdigest()}
            m["video_sha256"] = {}
            (review / "manifest.json").write_text(json.dumps(m))
            self.assertEqual(hr.verify(review, root), [])
            image.write_bytes(b"anders")
            (run / "config.json").unlink()
            (review / "judgements.json").write_text(json.dumps(
                {"review_id": "test_review", "items": {"fremd/track-0009": {}}}))
            problems = hr.verify(review, root)
            self.assertTrue(any(p.startswith("Bild weicht ab") for p in problems))
            self.assertIn("Laufdatei fehlt: run/config.json", problems)
            self.assertIn("Urteil ohne Track im Manifest: fremd/track-0009", problems)


class TestServer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.reviews = root / "review" / "reviews.json"
        self.reviews.parent.mkdir()
        self.dir = root / "holdout"
        (self.dir / "frames" / "s" / "track-0001").mkdir(parents=True)
        (self.dir / "frames" / "s" / "track-0001" / "t1.jpg").write_bytes(b"\xff\xd8jpeg")
        (self.dir / "manifest.json").write_text(json.dumps(manifest()), encoding="utf-8")
        (root / "geheim.jpg").write_bytes(b"x")
        self.httpd = server.build_server(root, self.reviews, "127.0.0.1", 0, holdout=self.dir)
        self.httpd.RequestHandlerClass.library._ffprobe = None
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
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

    def test_liste_ist_verblindet_und_sortiert(self):
        status, body = self.request("/api/holdout-review")
        data = json.loads(body)
        self.assertEqual(status, 200)
        self.assertTrue(data["available"])
        self.assertEqual([i["item_id"] for i in data["items"]], ["s/track-0002", "s/track-0001"])
        for item in data["items"]:
            for field in hr.BLINDED_FIELDS:
                self.assertNotIn(field, item)

    def test_urteil_speichern_und_ablehnen(self):
        status, body = self.request("/api/holdout-review/judge", {
            "item_id": "s/track-0002", "answers": {"person": "not_athlete", "bib": "not_visible"}})
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)["judgement"]["complete"])
        stored = json.loads((self.dir / "judgements.json").read_text(encoding="utf-8"))
        self.assertEqual(stored["review_id"], "test_review")
        status, _ = self.request("/api/holdout-review/judge", {
            "item_id": "s/track-0002", "answers": {"person": "official"}})
        self.assertEqual(status, 400)
        status, _ = self.request("/api/holdout-review/judge", {"item_id": "fehlt", "answers": {}})
        self.assertEqual(status, 404)
        status, body = self.request("/api/holdout-review/clear", {"item_id": "s/track-0002"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["progress"]["started"], 0)

    def test_bilder_nur_aus_dem_stichprobenverzeichnis(self):
        status, body = self.request("/media-holdout-review/frames/s/track-0001/t1.jpg")
        self.assertEqual((status, body), (200, b"\xff\xd8jpeg"))
        status, _ = self.request("/media-holdout-review/../geheim.jpg")
        self.assertIn(status, (403, 404))
        status, _ = self.request("/media-holdout-review/manifest.json")
        self.assertEqual(status, 404)

    def test_seite_wird_ausgeliefert(self):
        status, body = self.request("/holdout-review")
        self.assertEqual(status, 200)
        # One judgement page for /annotate and /holdout-review; judge.js loads the mode script.
        self.assertIn(b"/static/judge.js", body)
        status, script = self.request("/static/judge.js")
        self.assertEqual(status, 200)
        self.assertIn(b"/static/holdout_review.js", script)


class TestServerOhneStichprobe(unittest.TestCase):
    def test_meldet_fehlende_stichprobe_ohne_datei_anzulegen(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reviews = root / "review" / "reviews.json"
            reviews.parent.mkdir()
            httpd = server.build_server(root, reviews, "127.0.0.1", 0, holdout=root / "nichts")
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                port = httpd.server_address[1]
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/holdout-review") as res:
                    self.assertFalse(json.loads(res.read())["available"])
                self.assertFalse((root / "nichts").exists())
            finally:
                httpd.shutdown()
                httpd.server_close()
                thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
