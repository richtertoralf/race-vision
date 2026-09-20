"""Tests des Track-Lebenszyklus (M2.1).

    python3 -m racevision.test_m21

Geprueft wird die Unterscheidung zwischen einer Spur, die der Tracker fuehrt,
und einer Beobachtung, auf die man etwas bauen darf:

* ein neuer Track beginnt immer vorlaeufig,
* genug Evidenz bestaetigt ihn -- ueber Dauer **oder** ueber Sicherheit,
* schwache und instabile Spuren bleiben vorlaeufig,
* bestaetigt bleibt bestaetigt,
* die Zusammenfassung verliert keinen Track, sie kennzeichnet ihn nur,
* das Bildmodell laeuft nicht fuer unbestaetigte Kurzspuren.

Wie in M1 und M2 ohne die realen Videos und ohne ein Modell.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest

import numpy as np


def _tracker(**kwargs):
    from .tracking import ByteTrackConfig, ByteTracker

    return ByteTracker(ByteTrackConfig(**kwargs))


def _lauf(tracker, schritte, dt=0.1):
    """Laesst (Boxen, Scores) durch den Tracker laufen und gibt die Tracks zurueck.

    ``schritte`` ist eine Liste von Listen ``(box, score)``; eine leere Liste
    bedeutet ein Zeitpunkt ohne Erkennung.
    """
    letzte = []
    for index, schritt in enumerate(schritte):
        boxes = np.array([b for b, _ in schritt], dtype=np.float32).reshape(-1, 4)
        scores = np.array([s for _, s in schritt], dtype=np.float32)
        letzte = tracker.update(boxes, scores, index * dt)
    return letzte


def _gerade(count, score=0.9, start=100.0, schritt=4.0):
    """Eine Person, die gleichmaessig nach rechts laeuft."""
    return [
        [([start + schritt * i, 200, start + schritt * i + 60, 400], score)]
        for i in range(count)
    ]


# ---------------------------------------------------------------------------
# Zustaende und Uebergaenge
# ---------------------------------------------------------------------------


class TestZustaende(unittest.TestCase):
    def test_neuer_track_beginnt_vorlaeufig(self):
        from .tracking import Lifecycle

        tracker = _tracker()
        tracks = _lauf(tracker, _gerade(1))
        alle = tracker.tracked
        self.assertTrue(alle)
        self.assertIs(alle[0].lifecycle, Lifecycle.PROVISIONAL)
        self.assertFalse(alle[0].is_confirmed)
        self.assertIsNone(alle[0].confirmed_at)

    def test_einzelne_erkennung_bleibt_vorlaeufig(self):
        tracker = _tracker()
        _lauf(tracker, _gerade(1))
        self.assertFalse(any(t.is_confirmed for t in tracker.tracked))

    def test_zwei_erkennungen_bleiben_vorlaeufig(self):
        """Zwei Punkte sind eine Linie, keine Kontinuitaet."""
        tracker = _tracker()
        _lauf(tracker, _gerade(2))
        self.assertFalse(any(t.is_confirmed for t in tracker.tracked))

    def test_genug_evidenz_bestaetigt(self):
        from .tracking import Lifecycle

        tracker = _tracker()
        _lauf(tracker, _gerade(20))
        track = tracker.tracked[0]
        self.assertIs(track.lifecycle, Lifecycle.CONFIRMED)
        self.assertIsNotNone(track.confirmed_at)
        self.assertIn(track.confirmed_by, ("duration", "confidence"))

    def test_bestaetigung_faellt_nicht_zurueck(self):
        """Nach der Bestaetigung brechen die Erkennungen ein -- egal."""
        tracker = _tracker()
        schritte = _gerade(20, score=0.95)
        schritte += _gerade(15, score=0.30, start=180.0)
        _lauf(tracker, schritte)
        alle = tracker.tracked + tracker.lost
        self.assertTrue(alle)
        self.assertTrue(alle[0].is_confirmed)

    def test_verdeckung_nimmt_die_bestaetigung_nicht(self):
        tracker = _tracker(track_buffer_seconds=1.5)
        schritte = _gerade(20)
        schritte += [[] for _ in range(8)]          # 0,8 s ohne Erkennung
        schritte += _gerade(10, start=180.0)
        _lauf(tracker, schritte)
        track = tracker.tracked[0]
        self.assertEqual(track.track_id, 1)
        self.assertTrue(track.is_confirmed)


class TestSchwacheSpuren(unittest.TestCase):
    def test_schwache_erkennungen_bleiben_vorlaeufig(self):
        """Vier Erkennungen mit 0,35 -- lange genug, aber nicht ueberzeugend."""
        from .tracking import ByteTrackConfig, ByteTracker

        tracker = ByteTracker(
            ByteTrackConfig(track_thresh=0.3, new_track_thresh=0.3, low_thresh=0.1)
        )
        _lauf(tracker, _gerade(20, score=0.35))
        alle = tracker.tracked + tracker.lost
        self.assertTrue(alle)
        self.assertFalse(
            any(t.is_confirmed for t in alle),
            "schwache Dauerspur haette nicht bestaetigt werden duerfen",
        )

    def test_zerrissene_spur_bleibt_vorlaeufig(self):
        """Erkennung nur in jedem dritten Zeitpunkt: Kontinuitaet zu gering."""
        tracker = _tracker(track_buffer_seconds=1.5)
        schritte = []
        for i in range(24):
            if i % 3 == 0:
                x = 100 + 4 * i
                schritte.append([([x, 200, x + 60, 400], 0.7)])
            else:
                schritte.append([])
        _lauf(tracker, schritte)
        alle = tracker.tracked + tracker.lost
        self.assertTrue(alle)
        self.assertLess(alle[0].evidence.continuity, 0.6)
        self.assertFalse(alle[0].is_confirmed)

    def test_geisterspur_aus_vier_schwachen_erkennungen(self):
        from .tracking import ByteTrackConfig, ByteTracker

        tracker = ByteTracker(
            ByteTrackConfig(track_thresh=0.3, new_track_thresh=0.3, low_thresh=0.1)
        )
        _lauf(tracker, _gerade(4, score=0.4))
        alle = tracker.tracked + tracker.lost
        self.assertFalse(any(t.is_confirmed for t in alle))


class TestKurzeAberSichereSpur(unittest.TestCase):
    def test_kurz_und_sehr_sicher_wird_bestaetigt(self):
        """Ein Sportler, der nur eine Drittelsekunde im Bild ist."""
        tracker = _tracker()
        _lauf(tracker, _gerade(4, score=0.93), dt=0.1)
        track = (tracker.tracked + tracker.lost)[0]
        self.assertTrue(track.is_confirmed, "kurzer, eindeutiger Track verloren")
        self.assertEqual(track.confirmed_by, "confidence")
        self.assertLess(track.duration, 0.5)

    def test_kurz_und_mittelmaessig_wird_nicht_bestaetigt(self):
        tracker = _tracker()
        _lauf(tracker, _gerade(4, score=0.65), dt=0.1)
        track = (tracker.tracked + tracker.lost)[0]
        self.assertFalse(track.is_confirmed)

    def test_lang_und_mittelmaessig_wird_bestaetigt(self):
        """Der Normalfall: nicht spektakulaer sicher, aber ausdauernd."""
        tracker = _tracker()
        _lauf(tracker, _gerade(20, score=0.65), dt=0.1)
        track = (tracker.tracked + tracker.lost)[0]
        self.assertTrue(track.is_confirmed)
        self.assertEqual(track.confirmed_by, "duration")


class TestRegel(unittest.TestCase):
    def _evidenz(self, **kwargs):
        from .tracking import ConfirmationEvidence

        evidence = ConfirmationEvidence()
        for key, value in kwargs.items():
            setattr(evidence, key, value)
        return evidence

    def test_grundbedingung_anzahl(self):
        from .tracking import confirmation_reason

        evidence = self._evidenz(
            detections=2, strong=2, confidence_sum=1.9, opportunities=2, duration=5.0
        )
        self.assertIsNone(confirmation_reason(evidence))

    def test_grundbedingung_kontinuitaet(self):
        from .tracking import confirmation_reason

        evidence = self._evidenz(
            detections=5, strong=5, confidence_sum=4.75, opportunities=20, duration=5.0
        )
        self.assertIsNone(confirmation_reason(evidence))

    def test_beide_wege_liefern_eine_begruendung(self):
        from .tracking import confirmation_reason

        lang = self._evidenz(
            detections=10, strong=0, confidence_sum=6.0, opportunities=10, duration=2.0
        )
        kurz = self._evidenz(
            detections=3, strong=3, confidence_sum=2.8, opportunities=3, duration=0.2
        )
        self.assertEqual(confirmation_reason(lang), "duration")
        self.assertEqual(confirmation_reason(kurz), "confidence")

    def test_schwellen_sind_einstellbar(self):
        from .tracking import ConfirmationConfig, confirmation_reason

        evidence = self._evidenz(
            detections=3, strong=0, confidence_sum=1.8, opportunities=3, duration=0.3
        )
        self.assertIsNone(confirmation_reason(evidence))
        streng_weniger = ConfirmationConfig(min_duration=0.2, min_confidence=0.5)
        self.assertEqual(confirmation_reason(evidence, streng_weniger), "duration")


# ---------------------------------------------------------------------------
# Zeitbasis bleibt erhalten
# ---------------------------------------------------------------------------


class TestZeitbasis(unittest.TestCase):
    def test_bestaetigung_bei_schwankenden_abstaenden(self):
        """Derselbe Weg, ungleichmaessig abgetastet -- gleiches Ergebnis."""
        tracker = _tracker()
        timestamps = [0.0]
        for delta in [0.067, 0.134, 0.1, 0.033, 0.2, 0.067, 0.1, 0.15, 0.033] * 3:
            timestamps.append(timestamps[-1] + delta)

        for timestamp in timestamps:
            x = 100 + 240 * timestamp
            tracker.update(
                np.array([[x, 200, x + 60, 400]], dtype=np.float32),
                np.array([0.7], dtype=np.float32),
                timestamp,
            )
        track = tracker.tracked[0]
        self.assertTrue(track.is_confirmed)
        self.assertEqual(track.confirmed_by, "duration")
        # Bestaetigt wurde ueber die *Zeit*, nicht ueber eine Bildzahl.
        self.assertGreaterEqual(track.confirmed_at, 0.8)

    def test_bestaetigungszeitpunkt_haengt_nicht_an_der_cadence(self):
        """Bei 5 Hz und bei 20 Hz muss dieselbe Sekunde herauskommen."""
        zeiten = []
        for cadence in (5.0, 10.0, 20.0):
            tracker = _tracker()
            dt = 1.0 / cadence
            for i in range(int(4 * cadence)):
                x = 100 + 40 * i * dt
                tracker.update(
                    np.array([[x, 200, x + 60, 400]], dtype=np.float32),
                    np.array([0.7], dtype=np.float32),
                    i * dt,
                )
            zeiten.append(tracker.tracked[0].confirmed_at)
        for zeit in zeiten:
            self.assertAlmostEqual(zeit, zeiten[0], delta=0.25)


# ---------------------------------------------------------------------------
# Zusammenfassung und Pipeline
# ---------------------------------------------------------------------------


class _StubDetector:
    """Liefert vorgegebene Erkennungen statt RT-DETR."""

    def __init__(self, per_frame):
        self.per_frame = per_frame
        self.index = 0

    def detect_batch(self, images):
        from .detection import Detection

        out = []
        for _ in images:
            frame = self.per_frame[min(self.index, len(self.per_frame) - 1)]
            self.index += 1
            out.append([
                Detection(bbox=np.array(box, dtype=np.float32), confidence=score)
                for box, score in frame
            ])
        return out


class _StubClassifier:
    """Zaehlt, wie oft das Bildmodell tatsaechlich gefragt wurde."""

    def __init__(self):
        self.calls = 0
        self.crops = 0
        self.seconds = 0.0

    def classify(self, crops):
        from .roles import VisualEvidence

        self.calls += 1
        self.crops += len(crops)
        return VisualEvidence(
            scores={"athlete": 0.8, "official": 0.1, "spectator": 0.1},
            raw={"athlete": 0.2, "official": 0.02, "spectator": 0.02},
            crops=len(crops), strength=0.9,
        )


def _frames(per_frame, dt=0.1, width=1280, height=720):
    from .video import Frame

    image = np.zeros((height, width, 3), dtype=np.uint8)
    return [
        Frame(index=i, timestamp=i * dt, image=image, source_index=i, dt=dt)
        for i in range(len(per_frame))
    ]


class TestZusammenfassungLifecycle(unittest.TestCase):
    def test_summary_enthaelt_den_zustand(self):
        from .summary import TrackSummary, motion_features
        from .summary import TrackRecord

        record = TrackRecord(track_id=5, state="confirmed", confirmed_at=1.2,
                             confirmed_by="duration")
        for i in range(12):
            record.add(i * 0.1, (100 + i, 200, 160 + i, 400), 0.8)
        row = TrackSummary(
            track_id=5, cls="person",
            features=motion_features(record, 1280, 720),
            state=record.state, confirmed_at=record.confirmed_at,
            confirmed_by=record.confirmed_by,
            evidence={"detections": 12},
        ).to_dict()

        self.assertEqual(row["state"], "confirmed")
        self.assertEqual(row["confirmed_at"], 1.2)
        self.assertEqual(row["confirmed_by"], "duration")
        self.assertEqual(row["confirmation_evidence"], {"detections": 12})

    def test_vorlaeufiger_track_bleibt_in_der_ausgabe(self):
        """Kein Track wird geloescht -- er wird nur gekennzeichnet."""
        from .summary import SummaryWriter, TrackRecord, TrackSummary, motion_features

        record = TrackRecord(track_id=9)
        for i in range(3):
            record.add(i * 0.1, (100, 200, 130, 260), 0.4)
        summary = TrackSummary(
            track_id=9, cls="person",
            features=motion_features(record, 1280, 720),
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "t.jsonl")
            with SummaryWriter(path) as writer:
                writer.write(summary)
            with open(path, encoding="utf-8") as handle:
                rows = [json.loads(l) for l in handle if l.strip()]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["state"], "provisional")
        self.assertIsNone(rows[0]["confirmed_at"])
        self.assertEqual(rows[0]["number_of_detections"], 3)


class TestPipelineLifecycle(unittest.TestCase):
    def _pipeline(self, per_frame, classifier=None):
        from .pipeline import TrackingPipeline
        from .tracking import ByteTrackConfig, ByteTracker
        from .visual import CropConfig

        pipeline = TrackingPipeline(
            _StubDetector(per_frame),
            ByteTracker(ByteTrackConfig()),
            width=1280, height=720,
            classifier=classifier,
            crop_config=CropConfig(min_height=20, min_width=10, min_spacing=0.0),
        )
        list(pipeline.run(_frames(per_frame)))
        return pipeline

    def test_bestaetigter_track_wird_visuell_bewertet(self):
        classifier = _StubClassifier()
        per_frame = [[([400, 200, 460, 400], 0.9)] for _ in range(20)]
        pipeline = self._pipeline(per_frame, classifier)

        summary = pipeline.summaries[1]
        self.assertEqual(summary.state, "confirmed")
        self.assertGreaterEqual(classifier.calls, 1)
        self.assertIsNotNone(summary.assessment.visual)

    def test_kurzspur_bekommt_keine_bildbewertung(self):
        """Der eigentliche Punkt: SigLIP laeuft nicht fuer Geisterspuren."""
        classifier = _StubClassifier()
        # Vier getrennte, je zweimal erkannte Spuren an verschiedenen Stellen.
        per_frame = []
        for runde in range(4):
            x = 200 + 250 * runde
            per_frame += [[([x, 200, x + 60, 400], 0.9)] for _ in range(2)]
            per_frame += [[] for _ in range(25)]
        pipeline = self._pipeline(per_frame, classifier)

        self.assertTrue(pipeline.summaries)
        self.assertTrue(all(not s.is_confirmed for s in pipeline.summaries.values()))
        self.assertEqual(classifier.calls, 0, "Bildmodell haette nicht laufen duerfen")
        self.assertEqual(pipeline.skipped_visual, len(pipeline.summaries))

    def test_vorlaeufige_tracks_bleiben_in_den_zusammenfassungen(self):
        classifier = _StubClassifier()
        per_frame = [[([400, 200, 460, 400], 0.9)] for _ in range(20)]
        per_frame += [[] for _ in range(25)]
        per_frame += [[([900, 200, 930, 260], 0.9)] for _ in range(2)]
        per_frame += [[] for _ in range(25)]
        pipeline = self._pipeline(per_frame, classifier)

        zustaende = {s.track_id: s.state for s in pipeline.sorted_summaries()}
        self.assertIn("provisional", zustaende.values())
        self.assertIn("confirmed", zustaende.values())
        self.assertEqual(len(pipeline.confirmed_summaries()), 1)
        # Nichts verloren: beide Tracks sind da.
        self.assertEqual(len(pipeline.summaries), len(zustaende))

    def test_beobachtungen_tragen_den_zustand_des_augenblicks(self):
        per_frame = [[([400, 200, 460, 400], 0.9)] for _ in range(20)]
        pipeline = self._pipeline(per_frame)
        zustaende = [
            obs.state for frame in pipeline.timeline for obs in frame
        ]
        self.assertIn("provisional", zustaende)
        self.assertIn("confirmed", zustaende)
        # Einmal bestaetigt, nie wieder vorlaeufig.
        erste_bestaetigung = zustaende.index("confirmed")
        self.assertTrue(all(z == "confirmed" for z in zustaende[erste_bestaetigung:]))


class TestDebugbildLifecycle(unittest.TestCase):
    def test_vorlaeufiger_track_bekommt_ein_p(self):
        from .draw import draw_tracks
        from .observation import Observation

        image = np.zeros((720, 1280, 3), dtype=np.uint8)
        obs = [Observation(0.0, 17, "person", 0.9, (600.0, 200.0, 660.0, 500.0), 0)]
        bestaetigt = draw_tracks(image, obs, states={17: True})
        vorlaeufig = draw_tracks(image, obs, states={17: False})
        self.assertEqual(bestaetigt.shape, image.shape)
        # 'P 17' ist schmaler als 'ID 17', das Schild also kleiner.
        self.assertLess(int(vorlaeufig.sum()), int(bestaetigt.sum()))

    def test_ohne_angabe_bleibt_es_bei_id(self):
        from .draw import draw_tracks
        from .observation import Observation

        image = np.zeros((720, 1280, 3), dtype=np.uint8)
        obs = [Observation(0.0, 17, "person", 0.9, (600.0, 200.0, 660.0, 500.0), 0)]
        ohne = draw_tracks(image, obs)
        mit = draw_tracks(image, obs, states={17: True})
        self.assertEqual(int(ohne.sum()), int(mit.sum()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
