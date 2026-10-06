#!/usr/bin/env python3
"""Tests fuer die BIB-Box-Annotation: Arbeitslisten-Auswahl und Persistenz.

    python3 review/test_annotation.py
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import annotation as ann  # noqa: E402
import annotation_worklist as wl  # noqa: E402


def _entry(scene, track_id, t, sport="crosslauf", size_bin="30-50%", pool="m3a_candidate"):
    return {
        "scene": scene, "track_id": track_id, "timestamp": t, "frame": int(t * 10),
        "crop": f"track-{track_id:04d}/t{t:09.3f}.jpg", "crop_pool": pool,
        "size_bin": size_bin, "video": f"/videos/{sport}.mp4",
        "source_id": None, "run_id": None, "crop_bbox": [0, 0, 10, 10],
        "crop_size": [10, 10], "sport": sport,
    }


class TestSelectWorklist(unittest.TestCase):
    def test_max_pro_track_wird_eingehalten(self):
        pool = [_entry("s1", 1, t) for t in (1.0, 2.0, 3.0, 4.0)]
        chosen = wl.select_worklist(pool, target_size=10, max_per_track=2, seed=1)
        self.assertEqual(len(chosen), 2)

    def test_reproduzierbar_bei_gleichem_seed(self):
        pool = [_entry("s1", i, float(i)) for i in range(20)]
        a = wl.select_worklist(pool, target_size=8, max_per_track=2, seed=42)
        b = wl.select_worklist(pool, target_size=8, max_per_track=2, seed=42)
        self.assertEqual(a, b)

    def test_sportarten_werden_ausgeglichen_gefuellt(self):
        """Der eigentliche Zweck: eine grosse Sportart darf nicht dominieren."""
        pool = (
            [_entry("gross", i, float(i), sport="a") for i in range(100)]
            + [_entry("klein", i, float(i), sport="b") for i in range(5)]
        )
        chosen = wl.select_worklist(pool, target_size=20, max_per_track=1, seed=1)
        von_a = sum(1 for e in chosen if e["sport"] == "a")
        von_b = sum(1 for e in chosen if e["sport"] == "b")
        # b hat nur 5 Bilder -- mehr kann es nicht beisteuern, aber alle 5
        # muessen genutzt werden, nicht nur ein Bruchteil.
        self.assertEqual(von_b, 5)
        self.assertEqual(von_a, 15)

    def test_szenen_derselben_sportart_werden_nicht_von_einer_grossen_dominiert(self):
        pool = (
            [_entry("gross", i, float(i)) for i in range(100)]
            + [_entry("klein", i, float(i)) for i in range(10)]
        )
        chosen = wl.select_worklist(pool, target_size=20, max_per_track=1, seed=1)
        von_gross = sum(1 for e in chosen if e["scene"] == "gross")
        von_klein = sum(1 for e in chosen if e["scene"] == "klein")
        # Ohne Szenen-Rotation waere "gross" fast allein hier -- der Test
        # haette das frueher nicht abgefangen.
        self.assertGreaterEqual(von_klein, 8)
        self.assertLessEqual(von_gross, 15)

    def test_dedup_ueber_szene_track_zeitpunkt(self):
        pool = [_entry("s1", 1, 5.0), _entry("s1", 1, 5.0)]
        chosen = wl.select_worklist(pool, target_size=10, max_per_track=5, seed=1)
        self.assertEqual(len(chosen), 1)


class TestBibBoxStore(unittest.TestCase):
    def _store(self) -> ann.BibBoxStore:
        tmp = Path(tempfile.mkdtemp()) / "bib_box_ground_truth.json"
        return ann.BibBoxStore(tmp)

    def test_box_wird_gespeichert_und_gerundet(self):
        store = self._store()
        entry = store.save(
            "s/c.jpg", "s", 47, 127.3481, 1234, "boxes",
            [{"x1": 10.04, "y1": 20.06, "x2": 30.0, "y2": 40.0, "target_track": True}],
        )
        self.assertEqual(entry["state"], "boxes")
        self.assertAlmostEqual(entry["boxes"][0]["x1"], 10.0)
        self.assertAlmostEqual(entry["timestamp"], 127.348)

    def test_kein_bib_sichtbar_ohne_boxen(self):
        store = self._store()
        entry = store.save("s/c.jpg", "s", 1, 1.0, None, "no_bib_visible", [])
        self.assertEqual(entry["boxes"], [])
        self.assertEqual(entry["state"], "no_bib_visible")

    def test_boxes_ohne_mindestens_eine_box_wird_abgelehnt(self):
        store = self._store()
        with self.assertRaises(ValueError):
            store.save("s/c.jpg", "s", 1, 1.0, None, "boxes", [])

    def test_no_bib_visible_mit_boxen_wird_abgelehnt(self):
        store = self._store()
        with self.assertRaises(ValueError):
            store.save(
                "s/c.jpg", "s", 1, 1.0, None, "no_bib_visible",
                [{"x1": 0, "y1": 0, "x2": 1, "y2": 1}],
            )

    def test_leere_flaeche_wird_abgelehnt(self):
        store = self._store()
        with self.assertRaises(ValueError):
            store.save(
                "s/c.jpg", "s", 1, 1.0, None, "boxes",
                [{"x1": 10, "y1": 10, "x2": 10, "y2": 20}],
            )

    def test_unbekannter_zustand_wird_abgelehnt(self):
        store = self._store()
        with self.assertRaises(ValueError):
            store.save("s/c.jpg", "s", 1, 1.0, None, "unsicher", [])

    def test_mehrere_boxen_mit_target_track_flag(self):
        store = self._store()
        entry = store.save(
            "s/c.jpg", "s", 1, 1.0, None, "boxes",
            [
                {"x1": 0, "y1": 0, "x2": 10, "y2": 10, "target_track": True},
                {"x1": 20, "y1": 20, "x2": 30, "y2": 30, "target_track": False},
            ],
        )
        self.assertEqual(len(entry["boxes"]), 2)
        self.assertTrue(entry["boxes"][0]["target_track"])
        self.assertFalse(entry["boxes"][1]["target_track"])

    def test_zweite_speicherung_ersetzt_die_erste(self):
        store = self._store()
        store.save("s/c.jpg", "s", 1, 1.0, None, "unclear", [])
        entry = store.save(
            "s/c.jpg", "s", 1, 1.0, None, "boxes",
            [{"x1": 0, "y1": 0, "x2": 5, "y2": 5}],
        )
        self.assertEqual(entry["state"], "boxes")
        self.assertEqual(len(store.snapshot()), 1)

    def test_persistiert_ueber_neustart(self):
        tmp = Path(tempfile.mkdtemp()) / "bib_box_ground_truth.json"
        store = ann.BibBoxStore(tmp)
        store.save("s/c.jpg", "s", 1, 1.0, None, "unclear", [])
        reloaded = ann.BibBoxStore(tmp)
        self.assertEqual(reloaded.entry("s/c.jpg")["state"], "unclear")

    def test_clear_macht_ein_bild_wieder_unannotiert(self):
        store = self._store()
        store.save("s/c.jpg", "s", 1, 1.0, None, "unclear", [])
        store.clear("s/c.jpg")
        self.assertIsNone(store.entry("s/c.jpg"))

    def test_fehlendes_bild_ist_nicht_annotiert_nicht_falsch(self):
        store = self._store()
        self.assertIsNone(store.entry("nie/gesehen.jpg"))


class TestProgress(unittest.TestCase):
    def test_zaehlt_offene_und_bearbeitete_bilder(self):
        worklist = ann.Worklist(Path("/dev/null"))
        worklist._data = {"images": [
            {"scene": "s", "crop": "a.jpg"},
            {"scene": "s", "crop": "b.jpg"},
            {"scene": "s", "crop": "c.jpg"},
        ]}
        store = ann.BibBoxStore(Path(tempfile.mkdtemp()) / "gt.json")
        store.save(ann.image_key("s", "a.jpg"), "s", 1, 1.0, None, "boxes",
                    [{"x1": 0, "y1": 0, "x2": 1, "y2": 1}])
        store.save(ann.image_key("s", "b.jpg"), "s", 2, 2.0, None, "no_bib_visible", [])
        result = ann.progress(worklist, store)
        self.assertEqual(result, {"total": 3, "open": 1, "boxes": 1, "no_bib_visible": 1, "unclear": 0})


class TestOwnerSchema(unittest.TestCase):
    """Annotation sets whose schema requires box owner and target readability."""

    SCHEMA = {"require_owner": True, "require_readability": True}

    def _store(self) -> ann.BibBoxStore:
        return ann.BibBoxStore(Path(tempfile.mkdtemp()) / "ground_truth.json")

    def _save(self, store, boxes, state="boxes", **kw):
        return store.save("s/c.jpg", "s", 1, 1.0, None, state, boxes, schema=self.SCHEMA, **kw)

    def test_open_owner_makes_image_incomplete(self):
        entry = self._save(self._store(), [{"x1": 0, "y1": 0, "x2": 5, "y2": 5, "target_track": None}])
        self.assertFalse(entry["complete"])

    def test_target_box_needs_readability(self):
        store = self._store()
        box = {"x1": 0, "y1": 0, "x2": 5, "y2": 5, "target_track": True}
        self.assertFalse(self._save(store, [box])["complete"])
        self.assertTrue(self._save(store, [{**box, "readable": False}])["complete"])
        other = {"x1": 0, "y1": 0, "x2": 5, "y2": 5, "target_track": False}
        self.assertTrue(self._save(store, [other])["complete"])

    def test_invalid_values_are_rejected(self):
        store = self._store()
        with self.assertRaises(ValueError):
            self._save(store, [{"x1": 0, "y1": 0, "x2": 5, "y2": 5, "target_track": "ja"}])
        with self.assertRaises(ValueError):
            self._save(store, [{"x1": 0, "y1": 0, "x2": 5, "y2": 5, "target_track": False, "readable": True}])

    def test_readable_target_needs_number_when_required(self):
        store = self._store()
        schema = {**self.SCHEMA, "require_number": True}
        box = {"x1": 0, "y1": 0, "x2": 5, "y2": 5, "target_track": True, "readable": True}
        save = lambda b: store.save("s/c.jpg", "s", 1, 1.0, None, "boxes", [b], schema=schema)
        self.assertFalse(save(box)["complete"])
        self.assertTrue(save({**box, "number": "81/87"})["complete"])
        self.assertEqual(save({**box, "number": " 507 "})["boxes"][0]["number"], "507")
        for partial in ("?49", "4?9", "49?", "?7/17", "0?1"):
            result = save({**box, "number": partial})
            self.assertEqual(result["boxes"][0]["number"], partial)
            self.assertTrue(result["complete"])
        self.assertTrue(save({**box, "readable": False})["complete"])  # unreadable needs no number
        for bad in ("8a", "", "81//87", "???", "?49/???", "123456", "*49"):
            with self.assertRaises(ValueError):
                save({**box, "number": bad})
        with self.assertRaises(ValueError):
            save({**box, "readable": False, "number": "12"})

    def test_no_bib_visible_is_complete_and_box_error_is_kept(self):
        entry = self._save(self._store(), [], state="no_bib_visible", box_error=True)
        self.assertTrue(entry["complete"])
        self.assertTrue(entry["box_error"])

    def test_legacy_store_without_schema_is_unchanged(self):
        store = self._store()
        entry = store.save("s/c.jpg", "s", 1, 1.0, None, "boxes",
                           [{"x1": 0, "y1": 0, "x2": 5, "y2": 5}])
        self.assertNotIn("complete", entry)
        self.assertIsNone(entry["boxes"][0]["target_track"])

    def test_progress_counts_incomplete_only_with_schema(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "worklist.json").write_text(json.dumps({
            "schema": self.SCHEMA, "images": [{"scene": "s", "crop": "c.jpg"}, {"scene": "s", "crop": "d.jpg"}]}))
        worklist = ann.Worklist(tmp / "worklist.json")
        store = ann.BibBoxStore(tmp / "ground_truth.json")
        store.save("s/c.jpg", "s", 1, 1.0, None, "boxes",
                   [{"x1": 0, "y1": 0, "x2": 5, "y2": 5}], schema=worklist.schema)
        self.assertEqual(ann.progress(worklist, store)["incomplete"], 1)
        self.assertEqual(worklist.schema, {**self.SCHEMA, "require_number": False})

    def test_pair_image_needs_a_decision(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "worklist.json").write_text(json.dumps({"schema": self.SCHEMA, "images": [
            {"scene": "s", "crop": "pair.jpg", "person_in_crop": None},
            {"scene": "s", "crop": "frame.jpg", "person_in_crop": [0, 0, 5, 5]}]}))
        worklist = ann.Worklist(tmp / "worklist.json")
        store = ann.BibBoxStore(tmp / "ground_truth.json")
        self.assertTrue(ann.is_pair(worklist.image("s/pair.jpg"), worklist.schema))
        self.assertFalse(ann.is_pair(worklist.image("s/frame.jpg"), worklist.schema))
        box = {"x1": 0, "y1": 0, "x2": 5, "y2": 5, "target_track": True, "readable": False}
        save = lambda note, state="boxes", boxes=(box,): store.save(
            "s/pair.jpg", "s", 1, 0.0, None, state, list(boxes), note=note, schema=worklist.schema, pair=True)
        self.assertFalse(save("")["complete"])  # complete boxes are not enough
        self.assertEqual(ann.progress(worklist, store)["incomplete"], 1)
        self.assertTrue(save("verschieden - Notiz")["complete"])
        self.assertTrue(save("unklar", "no_bib_visible", ())["complete"])
        self.assertFalse(save("", "no_bib_visible", ())["complete"])
        self.assertTrue(save("personen sind die selben", "no_bib_visible", ())["complete"])
        self.assertEqual(ann.progress(worklist, store)["incomplete"], 0)

    def test_frames_and_sets_without_owner_schema_are_no_pairs(self):
        self.assertFalse(ann.is_pair({"person_in_crop": None}, {}))
        self.assertFalse(ann.is_pair({"person_in_crop": [0, 0, 5, 5]}, self.SCHEMA))


if __name__ == "__main__":
    unittest.main()
