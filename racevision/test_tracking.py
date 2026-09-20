"""Tests fuer Tracking, Zuordnung und Beobachtungsausgabe.

    python3 -m racevision.test_tracking

Die Tests brauchen weder die realen Videos noch das Modell. Geprueft wird die
Logik, die in diesem Repository selbst geschrieben ist -- vor allem die Frage,
die in dieser Entwicklungsstufe zaehlt: bleibt eine Track-Kennung stabil?
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest

import numpy as np


class TestIoU(unittest.TestCase):
    def test_identische_boxen(self):
        from .tracking.matching import ious

        box = np.array([[10, 10, 50, 50]], dtype=np.float32)
        self.assertAlmostEqual(float(ious(box, box)[0, 0]), 1.0, places=5)

    def test_getrennte_boxen(self):
        from .tracking.matching import ious

        a = np.array([[0, 0, 10, 10]], dtype=np.float32)
        b = np.array([[100, 100, 110, 110]], dtype=np.float32)
        self.assertEqual(float(ious(a, b)[0, 0]), 0.0)

    def test_halbe_ueberlappung(self):
        from .tracking.matching import ious

        a = np.array([[0, 0, 10, 10]], dtype=np.float32)
        b = np.array([[5, 0, 15, 10]], dtype=np.float32)
        # Schnitt 50, Vereinigung 150
        self.assertAlmostEqual(float(ious(a, b)[0, 0]), 50 / 150, places=5)

    def test_leere_eingabe(self):
        from .tracking.matching import ious

        empty = np.zeros((0, 4), dtype=np.float32)
        box = np.array([[0, 0, 10, 10]], dtype=np.float32)
        self.assertEqual(ious(empty, box).shape, (0, 1))
        self.assertEqual(ious(box, empty).shape, (1, 0))


class TestZuordnung(unittest.TestCase):
    def test_teure_paare_werden_verworfen(self):
        from .tracking.matching import linear_assignment

        cost = np.array([[0.1, 0.9], [0.9, 0.95]], dtype=np.float32)
        matches, u_a, u_b = linear_assignment(cost, threshold=0.5)
        self.assertEqual([tuple(m) for m in matches], [(0, 0)])
        self.assertEqual(u_a, (1,))
        self.assertEqual(u_b, (1,))

    def test_leere_matrix(self):
        from .tracking.matching import linear_assignment

        matches, u_a, u_b = linear_assignment(np.zeros((0, 3)), threshold=0.5)
        self.assertEqual(len(matches), 0)
        self.assertEqual(u_a, ())
        self.assertEqual(u_b, (0, 1, 2))


def _walk(tracker, boxes_per_frame, score=0.9, dt=1 / 30):
    """Laesst eine Folge von Beobachtungen durch den Tracker laufen.

    ``dt`` ist der Abstand zweier Beobachtungen in Sekunden. Seit M2 gibt es
    keinen impliziten Bildtakt mehr -- der Tracker bekommt echte Zeitstempel.
    """
    ids_per_frame = []
    for index, boxes in enumerate(boxes_per_frame):
        boxes = np.asarray(boxes, dtype=np.float32).reshape(-1, 4)
        scores = np.full(len(boxes), score, dtype=np.float32)
        tracks = tracker.update(boxes, scores, index * dt)
        ids_per_frame.append(sorted(t.track_id for t in tracks))
    return ids_per_frame


class TestTracker(unittest.TestCase):
    def _tracker(self, **kwargs):
        from .tracking import ByteTrackConfig, ByteTracker

        return ByteTracker(ByteTrackConfig(**kwargs))

    def test_gleichmaessige_bewegung_haelt_die_kennung(self):
        tracker = self._tracker()
        frames = [[[100 + 5 * i, 200, 160 + 5 * i, 400]] for i in range(40)]
        ids = _walk(tracker, frames)
        # Ab dem zweiten Bild ist der Track bestaetigt und behaelt seine Kennung.
        stable = [i for i in ids if i]
        self.assertGreaterEqual(len(stable), 38)
        self.assertEqual({tuple(i) for i in stable}, {(1,)})

    def test_annaeherung_an_die_kamera(self):
        """Die Box waechst um ein Vielfaches -- die Kennung darf nicht wechseln."""
        tracker = self._tracker()
        frames = []
        for i in range(60):
            height = 40 + 6 * i          # 40 px bis 394 px
            width = height * 0.4
            cx, cy = 640, 360 + i * 2
            frames.append([[cx - width / 2, cy - height / 2,
                            cx + width / 2, cy + height / 2]])
        ids = _walk(tracker, frames)
        seen = {tid for frame in ids for tid in frame}
        self.assertEqual(seen, {1}, f"Kennung gewechselt: {seen}")

    def test_kurze_verdeckung_wird_ueberbrueckt(self):
        """Fehlt die Erkennung fuer ein paar Bilder, lebt der Track weiter."""
        # 30 Bilder bei 30 fps waren in M1 genau eine Sekunde.
        tracker = self._tracker(track_buffer_seconds=1.0)
        frames = []
        for i in range(50):
            if 20 <= i < 26:       # sechs Bilder ohne jede Erkennung
                frames.append([])
                continue
            x = 100 + 4 * i
            frames.append([[x, 200, x + 60, 400]])
        ids = _walk(tracker, frames)
        seen = {tid for frame in ids for tid in frame}
        self.assertEqual(seen, {1}, f"Kennung nach Verdeckung gewechselt: {seen}")
        self.assertEqual(ids[-1], [1])

    def test_schwache_erkennung_haelt_den_track(self):
        """Bricht die Confidence ein, greift die zweite Zuordnungsstufe."""
        from .tracking import ByteTrackConfig, ByteTracker

        tracker = ByteTracker(ByteTrackConfig(track_thresh=0.5, low_thresh=0.1))
        for i in range(40):
            x = 100 + 4 * i
            box = np.array([[x, 200, x + 60, 400]], dtype=np.float32)
            # Bilder 15 bis 24 liegen unter track_thresh.
            score = 0.25 if 15 <= i < 25 else 0.9
            tracks = tracker.update(box, np.array([score], dtype=np.float32), i / 30)
            if i > 1:
                self.assertEqual(
                    [t.track_id for t in tracks], [1],
                    f"Bild {i}: Track verloren oder neu vergeben",
                )

    def test_schwache_erkennung_eroeffnet_keinen_track(self):
        tracker = self._tracker(track_thresh=0.5, new_track_thresh=0.6)
        frames = [[[100, 200, 160, 400]] for _ in range(10)]
        ids = _walk(tracker, frames, score=0.3)
        self.assertEqual({tid for frame in ids for tid in frame}, set())

    def test_zwei_personen_kreuzen_sich(self):
        """Zwei Laeufer tauschen die Seiten -- die Kennungen duerfen mitgehen."""
        tracker = self._tracker()
        frames = []
        for i in range(60):
            left = 200 + 8 * i
            right = 680 - 8 * i
            frames.append([
                [left, 200, left + 60, 420],
                [right, 210, right + 60, 430],
            ])
        ids = _walk(tracker, frames)
        seen = {tid for frame in ids for tid in frame}
        self.assertEqual(seen, {1, 2}, f"unerwartete Kennungen: {seen}")
        self.assertEqual(ids[-1], [1, 2])

    def test_verlorener_track_wird_irgendwann_aufgegeben(self):
        tracker = self._tracker(track_buffer_seconds=10 / 30)
        frames = [[[100, 200, 160, 400]] for _ in range(10)]
        frames += [[] for _ in range(20)]
        frames += [[[900, 200, 960, 400]] for _ in range(10)]
        ids = _walk(tracker, frames)
        # Die Person taucht weit entfernt und lange danach wieder auf: das ist
        # bewusst ein neuer Track, keine Wiedererkennung.
        self.assertEqual(ids[-1], [2])

    def test_min_box_area_filtert_die_ausgabe(self):
        tracker = self._tracker(min_box_area=10000)
        frames = [[[100, 200, 130, 260]] for _ in range(10)]  # 30x60 = 1800
        ids = _walk(tracker, frames)
        self.assertEqual({tid for frame in ids for tid in frame}, set())

    def test_kennung_bleibt_bei_ungleichen_zeitabstaenden(self):
        """Derselbe Weg, einmal gleichmaessig und einmal mit Jitter getaktet."""
        import random

        boxes = [[[100 + 5 * i, 200, 160 + 5 * i, 400]] for i in range(40)]
        gleichmaessig = _walk(self._tracker(), boxes, dt=0.1)

        tracker = self._tracker()
        random.seed(7)
        timestamp = 0.0
        ids = []
        for frame in boxes:
            array = np.asarray(frame, dtype=np.float32).reshape(-1, 4)
            scores = np.full(len(array), 0.9, dtype=np.float32)
            ids.append(sorted(t.track_id for t in tracker.update(array, scores, timestamp)))
            timestamp += random.uniform(0.04, 0.22)

        self.assertEqual(
            {tid for frame in ids for tid in frame},
            {tid for frame in gleichmaessig for tid in frame},
        )

    def test_leeres_bild_stuerzt_nicht_ab(self):
        tracker = self._tracker()
        ids = _walk(tracker, [[], [], []])
        self.assertEqual(ids, [[], [], []])


class TestBeobachtung(unittest.TestCase):
    def test_json_zeile_enthaelt_die_pflichtfelder(self):
        from .observation import Observation, ObservationWriter

        obs = Observation(
            timestamp=62.6712,
            track_id=17,
            cls="person",
            confidence=0.94237,
            bbox=(10.04, 20.06, 110.1, 320.9),
            frame=42,
            state="confirmed",
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "o.jsonl")
            with ObservationWriter(path) as writer:
                writer.write(obs)
                writer.write(obs)
            with open(path, encoding="utf-8") as handle:
                lines = handle.read().strip().split("\n")

        self.assertEqual(len(lines), 2)
        row = json.loads(lines[0])
        self.assertEqual(
            set(row),
            {"timestamp", "track_id", "class", "confidence", "bbox", "frame", "state"},
        )
        self.assertEqual(row["timestamp"], 62.671)
        self.assertEqual(row["track_id"], 17)
        self.assertEqual(row["class"], "person")
        self.assertEqual(row["confidence"], 0.9424)
        self.assertEqual(row["bbox"], [10.0, 20.1, 110.1, 320.9])
        self.assertEqual(row["state"], "confirmed")


class TestZeichnen(unittest.TestCase):
    def test_farben_sind_stabil_und_unterschiedlich(self):
        from .draw import track_color

        self.assertEqual(track_color(7), track_color(7))
        self.assertNotEqual(track_color(7), track_color(8))

    def test_ueberschrift_am_bildrand_bleibt_im_bild(self):
        from .draw import draw_tracks
        from .observation import Observation

        image = np.zeros((720, 1280, 3), dtype=np.uint8)
        obs = [
            Observation(0.0, 1, "person", 0.9, (0.0, 0.0, 60.0, 200.0), 0),
            Observation(0.0, 2, "person", 0.9, (1220.0, 700.0, 1280.0, 720.0), 0),
        ]
        out = draw_tracks(image, obs, timestamp=0.0, frame_index=0)
        self.assertEqual(out.shape, image.shape)
        self.assertGreater(int(out.sum()), 0)


class TestVideoHilfsfunktionen(unittest.TestCase):
    def test_bildrate_wird_aus_einem_bruch_gelesen(self):
        from .video import _parse_rate

        self.assertAlmostEqual(_parse_rate("30000/1001"), 29.97, places=2)
        self.assertEqual(_parse_rate("25"), 25.0)
        self.assertEqual(_parse_rate("0/0"), 0.0)
        self.assertEqual(_parse_rate(None), 0.0)
        self.assertEqual(_parse_rate(""), 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
