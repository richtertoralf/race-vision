"""Tests der zweiten Entwicklungsstufe.

    python3 -m racevision.test_m2

Geprueft wird, was in M2 dazugekommen ist:

* die Zeitbasis -- Lebensdauer in Sekunden, wechselnde Abstaende,
* die Detection Cadence,
* die Duplikatunterdrueckung, **einschliesslich** des Falls, der auf keinen Fall
  eintreten darf: zwei echte Personen zu einer zusammenziehen,
* die Track-Zusammenfassung,
* die Rollenbewertung und die Faelle, in denen sie ``unknown`` liefern muss.

Wie in M1 kommen die Tests ohne die realen Videos und ohne ein Modell aus.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest

import numpy as np


class _Box:
    """Minimale Erkennung, wie sie die Duplikatpruefung erwartet."""

    def __init__(self, x1, y1, x2, y2, confidence=0.9):
        self.bbox = np.array([x1, y1, x2, y2], dtype=np.float32)
        self.confidence = float(confidence)
        self.cls = "person"

    def __repr__(self):  # pragma: no cover - nur zur Fehlersuche
        return f"_Box({[round(float(v)) for v in self.bbox]}, {self.confidence:.2f})"


def _tracker(**kwargs):
    from .tracking import ByteTrackConfig, ByteTracker

    return ByteTracker(ByteTrackConfig(**kwargs))


# ---------------------------------------------------------------------------
# 1. Zeitbasierte Track-Lebensdauer
# ---------------------------------------------------------------------------


class TestZeitbasierteLebensdauer(unittest.TestCase):
    def _lauf(self, cadence: float, buffer_seconds: float, luecke_sekunden: float):
        """Ein Track verschwindet fuer eine feste *Zeit* und kommt wieder."""
        tracker = _tracker(track_buffer_seconds=buffer_seconds)
        dt = 1.0 / cadence
        timestamp = 0.0
        letzte = []
        for _ in range(int(round(2.0 * cadence))):
            tracks = tracker.update(
                np.array([[100, 200, 160, 400]], dtype=np.float32),
                np.array([0.9], dtype=np.float32),
                timestamp,
            )
            timestamp += dt
        timestamp += luecke_sekunden
        for i in range(int(round(1.0 * cadence))):
            tracks = tracker.update(
                np.array([[100, 200, 160, 400]], dtype=np.float32),
                np.array([0.9], dtype=np.float32),
                timestamp,
            )
            timestamp += dt
            letzte = sorted(t.track_id for t in tracks)
        return letzte

    def test_luecke_unter_der_lebensdauer_haelt_die_kennung(self):
        self.assertEqual(self._lauf(cadence=10, buffer_seconds=1.5, luecke_sekunden=1.0), [1])

    def test_luecke_ueber_der_lebensdauer_gibt_eine_neue_kennung(self):
        self.assertEqual(self._lauf(cadence=10, buffer_seconds=1.5, luecke_sekunden=2.5), [2])

    def test_lebensdauer_haengt_nicht_an_der_analysefrequenz(self):
        """Derselbe Zeitabstand muss bei jeder Cadence gleich ausgehen.

        Genau das war in M1 nicht so: 30 Bilder Puffer waren bei 23 fps 1,3 s
        und bei 2,5 fps 12 s.
        """
        for cadence in (2.5, 5.0, 10.0, 23.15):
            with self.subTest(cadence=cadence):
                self.assertEqual(
                    self._lauf(cadence=cadence, buffer_seconds=1.5, luecke_sekunden=1.0),
                    [1],
                    "kurze Luecke haette ueberbrueckt werden muessen",
                )
                self.assertEqual(
                    self._lauf(cadence=cadence, buffer_seconds=1.5, luecke_sekunden=3.0),
                    [2],
                    "lange Luecke haette den Track beenden muessen",
                )


# ---------------------------------------------------------------------------
# 2. Unterschiedliche delta_t im Kalman-Filter
# ---------------------------------------------------------------------------


class TestKalmanZeitschritt(unittest.TestCase):
    def test_geschwindigkeit_ist_pixel_je_sekunde(self):
        """Zwei Messungen im Abstand 0,5 s bei 100 px Weg sind 200 px/s."""
        from .tracking.kalman import KalmanFilter

        kf = KalmanFilter()
        mean, cov = kf.initiate(np.array([100.0, 300.0, 0.4, 200.0]))
        for step in range(1, 12):
            mean, cov = kf.predict(mean, cov, 0.5)
            mean, cov = kf.update(
                mean, cov, np.array([100.0 + 100.0 * step, 300.0, 0.4, 200.0])
            )
        self.assertAlmostEqual(mean[4], 200.0, delta=20.0)

    def test_grosser_zeitschritt_sagt_weiter_voraus(self):
        from .tracking.kalman import KalmanFilter

        kf = KalmanFilter()
        mean, cov = kf.initiate(np.array([100.0, 300.0, 0.4, 200.0]))
        mean[4] = 300.0  # 300 px/s nach rechts
        kurz, _ = kf.predict(mean.copy(), cov.copy(), 0.1)
        lang, _ = kf.predict(mean.copy(), cov.copy(), 0.4)
        self.assertAlmostEqual(kurz[0], 130.0, delta=1.0)
        self.assertAlmostEqual(lang[0], 220.0, delta=1.0)

    def test_laengere_pause_macht_unsicherer(self):
        from .tracking.kalman import KalmanFilter

        kf = KalmanFilter()
        mean, cov = kf.initiate(np.array([100.0, 300.0, 0.4, 200.0]))
        _, cov_kurz = kf.predict(mean.copy(), cov.copy(), 0.1)
        _, cov_lang = kf.predict(mean.copy(), cov.copy(), 1.0)
        self.assertGreater(cov_lang[0, 0], cov_kurz[0, 0])

    def test_zeitschritt_wird_begrenzt(self):
        """Nach einer sehr langen Pause darf die Kovarianz nicht explodieren."""
        from .tracking.kalman import MAX_STEP_SECONDS, KalmanFilter

        kf = KalmanFilter()
        mean, cov = kf.initiate(np.array([100.0, 300.0, 0.4, 200.0]))
        _, grenze = kf.predict(mean.copy(), cov.copy(), MAX_STEP_SECONDS)
        _, darueber = kf.predict(mean.copy(), cov.copy(), 60.0)
        self.assertAlmostEqual(grenze[0, 0], darueber[0, 0], places=6)


# ---------------------------------------------------------------------------
# 3. Variable Detection-Abstaende
# ---------------------------------------------------------------------------


class TestCadence(unittest.TestCase):
    def test_gleichmaessige_quelle(self):
        from .video import Cadence

        clock = Cadence(10.0)
        stamps = [i / 30 for i in range(31)]   # eine Sekunde bei 30 fps
        gewaehlt = [t for t in stamps if clock.accept(t)]
        self.assertEqual(len(gewaehlt), 11)
        self.assertAlmostEqual(gewaehlt[-1], 1.0, places=6)

    def test_quelle_wechselt_die_bildrate(self):
        """15 fps, dann 30 fps -- die Auswertefrequenz bleibt dieselbe."""
        from .video import Cadence

        stamps = [i / 15 for i in range(15)]
        stamps += [stamps[-1] + (i + 1) / 30 for i in range(30)]
        clock = Cadence(5.0)
        gewaehlt = [t for t in stamps if clock.accept(t)]
        abstaende = [b - a for a, b in zip(gewaehlt, gewaehlt[1:])]
        self.assertTrue(abstaende)
        # Genauer als ein Quellbildabstand geht es nicht; im Mittel muss die
        # Frequenz aber stimmen und darf nicht mit der Quelle mitwandern.
        for abstand in abstaende:
            self.assertGreaterEqual(abstand, 0.2 - 1 / 15 - 1e-9)
            self.assertLessEqual(abstand, 0.2 + 1 / 15 + 1e-9)
        mittel = sum(abstaende) / len(abstaende)
        self.assertAlmostEqual(mittel, 0.2, delta=0.02)

    def test_nach_einer_luecke_wird_nichts_nachgeholt(self):
        from .video import Cadence

        clock = Cadence(10.0)
        stamps = [0.0, 0.1, 0.2] + [2.0, 2.01, 2.02, 2.03, 2.04, 2.05]
        gewaehlt = [t for t in stamps if clock.accept(t)]
        self.assertEqual(gewaehlt, [0.0, 0.1, 0.2, 2.0])

    def test_null_bedeutet_jedes_bild(self):
        from .video import Cadence

        clock = Cadence(0)
        stamps = [0.0, 0.01, 0.02, 0.03]
        self.assertEqual([t for t in stamps if clock.accept(t)], stamps)

    def test_tracker_vertraegt_schwankende_abstaende(self):
        """Ein gleichfoermiger Weg, ungleichmaessig abgetastet."""
        tracker = _tracker()
        timestamps = [0.0]
        for delta in [0.067, 0.134, 0.1, 0.033, 0.2, 0.067, 0.1, 0.15, 0.033] * 4:
            timestamps.append(timestamps[-1] + delta)

        kennungen = set()
        for timestamp in timestamps:
            x = 100 + 240 * timestamp
            tracks = tracker.update(
                np.array([[x, 200, x + 60, 400]], dtype=np.float32),
                np.array([0.9], dtype=np.float32),
                timestamp,
            )
            kennungen.update(t.track_id for t in tracks)
        self.assertEqual(kennungen, {1})

    def test_rueckwaerts_laufende_zeit_faellt_auf(self):
        tracker = _tracker()
        boxes = np.array([[100, 200, 160, 400]], dtype=np.float32)
        scores = np.array([0.9], dtype=np.float32)
        tracker.update(boxes, scores, 5.0)
        with self.assertRaises(ValueError):
            tracker.update(boxes, scores, 4.0)


# ---------------------------------------------------------------------------
# 4. Duplikatunterdrueckung
# ---------------------------------------------------------------------------


class TestDuplikate(unittest.TestCase):
    def _suppress(self, boxes, **kwargs):
        from .dedup import DedupConfig, suppress_duplicates

        return suppress_duplicates(boxes, DedupConfig(**kwargs))

    def test_oberkoerperbox_in_ganzkoerperbox_faellt_weg(self):
        """Der bekannte Fall: eine Person, zwei Boxen, daraus zwei Tracks."""
        ganz = _Box(816, 254, 868, 458, 0.70)
        oben = _Box(817, 254, 867, 372, 0.39)
        kept, decisions = self._suppress([ganz, oben])
        self.assertEqual(len(kept), 1)
        self.assertIs(kept[0], ganz)
        self.assertEqual(decisions[0].reason, "containment")

    def test_nahezu_identische_box_faellt_weg(self):
        gross = _Box(100, 100, 160, 300, 0.80)
        fast = _Box(102, 103, 158, 297, 0.60)
        kept, decisions = self._suppress([gross, fast])
        self.assertEqual(len(kept), 1)
        self.assertIs(kept[0], gross)
        self.assertEqual(decisions[0].reason, "iou")

    def test_bei_deckungsgleichen_boxen_gewinnt_die_confidence(self):
        gross = _Box(100, 100, 160, 300, 0.40)
        fast = _Box(102, 103, 158, 297, 0.85)
        kept, _ = self._suppress([gross, fast])
        self.assertEqual(len(kept), 1)
        self.assertIs(kept[0], fast)

    def test_zwei_dicht_nebeneinander_laufende_bleiben_getrennt(self):
        """Zwei Sportler Schulter an Schulter -- das darf nie verschmelzen."""
        links = _Box(400, 200, 470, 440, 0.88)
        rechts = _Box(455, 205, 525, 445, 0.85)
        kept, decisions = self._suppress([links, rechts])
        self.assertEqual(len(kept), 2)
        self.assertEqual(decisions, [])

    def test_zwei_hintereinander_laufende_bleiben_getrennt(self):
        """Der Hintermann ist halb verdeckt, ragt aber oben und unten heraus."""
        vorne = _Box(400, 200, 470, 440, 0.90)
        hinten = _Box(430, 190, 495, 430, 0.70)
        kept, _ = self._suppress([vorne, hinten])
        self.assertEqual(len(kept), 2)

    def test_ferne_person_in_der_box_einer_nahen_bleibt_erhalten(self):
        """Vollstaendig enthalten -- aber viel zu schmal fuer eine Teilbox."""
        nah = _Box(300, 100, 500, 700, 0.90)
        fern = _Box(380, 300, 405, 370, 0.55)
        kept, decisions = self._suppress([nah, fern])
        self.assertEqual(len(kept), 2, f"faelschlich unterdrueckt: {decisions}")

    def test_seitlich_versetzte_teilbox_bleibt_erhalten(self):
        nah = _Box(300, 100, 500, 700, 0.90)
        seitlich = _Box(310, 120, 480, 660, 0.60)
        kept, _ = self._suppress([nah, seitlich], max_center_offset=0.01)
        self.assertEqual(len(kept), 2)

    def test_abschalten_laesst_alles_durch(self):
        kept, decisions = self._suppress(
            [_Box(816, 254, 868, 458, 0.7), _Box(817, 254, 867, 372, 0.4)],
            enabled=False,
        )
        self.assertEqual(len(kept), 2)
        self.assertEqual(decisions, [])

    def test_einzelne_erkennung_bleibt_unberuehrt(self):
        kept, decisions = self._suppress([_Box(0, 0, 10, 30)])
        self.assertEqual(len(kept), 1)
        self.assertEqual(decisions, [])

    def test_reihenfolge_bleibt_erhalten(self):
        a = _Box(0, 0, 40, 120, 0.9)
        b = _Box(500, 0, 540, 120, 0.8)
        c = _Box(1000, 0, 1040, 120, 0.7)
        kept, _ = self._suppress([a, b, c])
        self.assertEqual(kept, [a, b, c])

    def test_entscheidung_ist_nachvollziehbar(self):
        _, decisions = self._suppress(
            [_Box(816, 254, 868, 458, 0.70), _Box(817, 254, 867, 372, 0.39)]
        )
        decision = decisions[0]
        self.assertGreater(decision.containment, 0.9)
        self.assertGreater(decision.width_ratio, 0.9)
        self.assertLess(decision.iou, 0.8)
        self.assertIn("containment", decision.describe())

    def test_doppelspur_entsteht_ohne_unterdrueckung_und_mit_ihr_nicht(self):
        """Der Fall aus M1, als Ablauf nachgestellt.

        Eine stehende Person liefert ueber Sekunden zwei Boxen. Ohne
        Unterdrueckung vergibt der Tracker zwei Kennungen, mit ihr eine.
        """
        from .dedup import DedupConfig, suppress_duplicates

        def lauf(dedup_enabled: bool) -> set[int]:
            tracker = _tracker()
            kennungen = set()
            config = DedupConfig(enabled=dedup_enabled)
            for step in range(70):
                timestamp = step * 0.1
                detections = [
                    _Box(800, 250, 860, 460, 0.75),   # Ganzkoerper
                    _Box(801, 251, 859, 372, 0.65),   # Oberkoerper
                ]
                kept, _ = suppress_duplicates(detections, config, timestamp)
                boxes = np.array([d.bbox for d in kept], dtype=np.float32)
                scores = np.array([d.confidence for d in kept], dtype=np.float32)
                for track in tracker.update(boxes, scores, timestamp):
                    kennungen.add(track.track_id)
            return kennungen

        self.assertEqual(len(lauf(dedup_enabled=False)), 2)
        self.assertEqual(len(lauf(dedup_enabled=True)), 1)


# ---------------------------------------------------------------------------
# 5. Track Summary
# ---------------------------------------------------------------------------


def _record(track_id=1, steps=30, dt=0.1, x0=100.0, dx=0.0, h0=100.0, dh=0.0):
    from .summary import TrackRecord

    record = TrackRecord(track_id=track_id)
    for i in range(steps):
        x = x0 + dx * i
        h = h0 + dh * i
        w = h * 0.4
        record.add(i * dt, (x - w / 2, 360 - h / 2, x + w / 2, 360 + h / 2), 0.9)
    return record


class TestZusammenfassung(unittest.TestCase):
    def test_pflichtfelder_sind_vorhanden(self):
        from .summary import TrackSummary, motion_features

        record = _record(steps=30, dt=0.1, dx=10.0)
        features = motion_features(record, 1280, 720)
        row = TrackSummary(track_id=7, cls="person", features=features).to_dict()

        for key in (
            "track_id", "class", "first_seen", "last_seen", "duration",
            "number_of_detections", "bbox_start", "bbox_end",
            "min_bbox_size", "max_bbox_size", "distance_travelled_in_image",
            "average_motion", "max_motion", "role", "role_candidates",
        ):
            self.assertIn(key, row)
        self.assertEqual(row["class"], "person")
        self.assertEqual(row["number_of_detections"], 30)
        self.assertAlmostEqual(row["duration"], 2.9, places=3)

    def test_weg_und_tempo_stimmen(self):
        from .summary import motion_features

        # 30 Schritte a 0,1 s, je 10 px nach rechts -> 290 px in 2,9 s.
        features = motion_features(_record(steps=30, dt=0.1, dx=10.0), 1280, 720)
        self.assertAlmostEqual(features["distance_travelled_in_image"], 290.0, places=3)
        self.assertAlmostEqual(features["average_motion"], 100.0, places=2)
        self.assertAlmostEqual(features["max_motion"], 100.0, places=2)
        self.assertAlmostEqual(features["straightness"], 1.0, places=5)
        # 10 px je Schritt bei 100 px Boxhoehe = 0,1 Koerperhoehen je 0,1 s.
        self.assertAlmostEqual(features["average_speed_bh"], 1.0, places=3)

    def test_stehende_person_hat_keinen_weg(self):
        from .summary import motion_features

        features = motion_features(_record(steps=40, dt=0.25), 1280, 720)
        self.assertAlmostEqual(features["distance_travelled_in_image"], 0.0, places=5)
        self.assertEqual(features["moving_fraction"], 0.0)
        self.assertAlmostEqual(features["height_growth"], 1.0, places=5)
        self.assertAlmostEqual(features["duration"], 9.75, places=3)

    def test_annaeherung_zeigt_sich_im_wachstum(self):
        from .summary import motion_features

        features = motion_features(_record(steps=40, dt=0.1, h0=40.0, dh=10.0), 1280, 720)
        self.assertAlmostEqual(features["height_start"], 40.0, places=3)
        self.assertAlmostEqual(features["height_end"], 430.0, places=3)
        self.assertGreater(features["height_growth"], 10.0)

    def test_luecke_wird_gemeldet(self):
        from .summary import TrackRecord, motion_features

        record = TrackRecord(track_id=1)
        for t in (0.0, 0.1, 0.2, 1.4, 1.5):
            record.add(t, (100, 200, 160, 400), 0.9)
        features = motion_features(record, 1280, 720)
        self.assertAlmostEqual(features["max_gap"], 1.2, places=6)

    def test_bildrand_wird_erkannt(self):
        from .summary import TrackRecord, motion_features

        record = TrackRecord(track_id=1)
        record.add(0.0, (600, 300, 660, 500), 0.9)
        record.add(1.0, (1220, 300, 1280, 500), 0.9)
        features = motion_features(record, 1280, 720)
        self.assertFalse(features["enters_frame"])
        self.assertTrue(features["leaves_frame"])

    def test_leerer_track_stuerzt_nicht_ab(self):
        from .summary import TrackRecord, motion_features

        features = motion_features(TrackRecord(track_id=1), 1280, 720)
        self.assertEqual(features["number_of_detections"], 0)

    def test_jsonl_ist_lesbar(self):
        from .summary import SummaryWriter, TrackSummary, motion_features

        summary = TrackSummary(
            track_id=3, cls="person",
            features=motion_features(_record(steps=20, dt=0.1, dx=8.0), 1280, 720),
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "t.jsonl")
            with SummaryWriter(path) as writer:
                writer.write(summary)
            with open(path, encoding="utf-8") as handle:
                rows = [json.loads(line) for line in handle if line.strip()]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["track_id"], 3)
        self.assertEqual(rows[0]["class"], "person")


# ---------------------------------------------------------------------------
# 6. und 7. Rollenaggregation, und wann 'unknown' herauskommen muss
# ---------------------------------------------------------------------------


def _features(**overrides) -> dict:
    base = {
        "number_of_detections": 40,
        "duration": 8.0,
        "average_speed_bh": 0.05,
        "peak_speed_bh": 0.08,
        "moving_fraction": 0.0,
        "straightness": 0.2,
        "height_growth": 1.05,
        "path_body_heights": 0.2,
        "leaves_frame": False,
        "enters_frame": False,
    }
    base.update(overrides)
    return base


def _sportler() -> dict:
    return _features(
        number_of_detections=60, duration=6.0, average_speed_bh=1.1,
        peak_speed_bh=2.2, moving_fraction=0.95, straightness=0.95,
        height_growth=8.0, path_body_heights=6.5, leaves_frame=True,
    )


class TestRollenbewertung(unittest.TestCase):
    def test_bewegungsmerkmale_erkennen_einen_sportler(self):
        from .roles import motion_evidence

        evidence = motion_evidence(_sportler())
        self.assertGreater(evidence.athlete, 0.7)
        self.assertGreater(evidence.strength, 0.4)

    def test_bewegungsmerkmale_erkennen_eine_stehende_person(self):
        from .roles import motion_evidence

        evidence = motion_evidence(_features(duration=45.0))
        self.assertGreater(evidence.bystander, 0.7)

    def test_sportler_wird_ohne_bildmodell_erkannt(self):
        from .roles import assess

        result = assess(_sportler())
        self.assertEqual(result.role, "athlete")
        self.assertGreater(result.score, 0.5)

    def test_stehende_person_bleibt_ohne_bildmodell_unknown(self):
        """Bewegung trennt Kampfrichter und Zuschauer nicht -- also unknown."""
        from .roles import assess

        result = assess(_features(duration=45.0))
        self.assertEqual(result.role, "unknown")
        self.assertAlmostEqual(
            result.candidates["official"], result.candidates["spectator"], places=6
        )

    def test_bildmodell_trennt_kampfrichter_und_zuschauer(self):
        from .roles import VisualEvidence, assess

        stehend = _features(duration=45.0)
        visual = VisualEvidence(
            scores={"athlete": 0.05, "official": 0.80, "spectator": 0.15},
            raw={"athlete": 0.01, "official": 0.20, "spectator": 0.04},
            crops=4, strength=0.85,
        )
        result = assess(stehend, visual=visual)
        self.assertEqual(result.role, "official")
        self.assertGreater(result.candidates["official"], result.candidates["spectator"])

    def test_kandidaten_summieren_sich_auf_eins(self):
        from .roles import ALL_ROLES, assess

        result = assess(_sportler())
        self.assertAlmostEqual(sum(result.candidates.values()), 1.0, places=6)
        self.assertEqual(set(result.candidates), set(ALL_ROLES))

    def test_kurzer_track_bleibt_unknown(self):
        from .roles import assess

        result = assess(_features(number_of_detections=3, duration=0.3))
        self.assertEqual(result.role, "unknown")

    def test_widerspruechliche_evidenz_bleibt_unknown(self):
        """Bewegung sagt Sportler, das Bild sagt Zuschauer."""
        from .roles import VisualEvidence, assess

        visual = VisualEvidence(
            scores={"athlete": 0.05, "official": 0.10, "spectator": 0.85},
            raw={"athlete": 0.01, "official": 0.02, "spectator": 0.22},
            crops=4, strength=0.9,
        )
        result = assess(_sportler(), visual=visual)
        self.assertEqual(result.role, "unknown")

    def test_schwache_bildevidenz_aendert_wenig(self):
        from .roles import VisualEvidence, assess

        ohne = assess(_sportler())
        mit = assess(
            _sportler(),
            visual=VisualEvidence(
                scores={"athlete": 0.34, "official": 0.33, "spectator": 0.33},
                raw={"athlete": 0.002, "official": 0.002, "spectator": 0.002},
                crops=1, strength=0.0,
            ),
        )
        self.assertEqual(mit.role, ohne.role)
        self.assertAlmostEqual(mit.score, ohne.score, delta=0.25)

    def test_unklare_bewegung_ohne_bild_bleibt_unknown(self):
        from .roles import assess

        result = assess(
            _features(
                duration=3.0, average_speed_bh=0.3, moving_fraction=0.4,
                straightness=0.5, height_growth=1.3, path_body_heights=0.9,
            )
        )
        self.assertEqual(result.role, "unknown")

    def test_rolle_ist_immer_eine_der_vier(self):
        from .roles import ALL_ROLES, assess

        for features in (_sportler(), _features(), _features(duration=60.0)):
            self.assertIn(assess(features).role, ALL_ROLES)


class TestCropAuswahl(unittest.TestCase):
    def test_crops_werden_zeitlich_verteilt(self):
        from .visual import CropCandidate, select_crops

        candidates = [
            CropCandidate(timestamp=i * 0.5, image=np.zeros((4, 4, 3), np.uint8),
                          box_height=100, sharpness=1.0, quality=float(i % 3))
            for i in range(12)
        ]
        chosen = select_crops(candidates, 4)
        self.assertEqual(len(chosen), 4)
        self.assertEqual(chosen, sorted(chosen, key=lambda c: c.timestamp))
        spanne = chosen[-1].timestamp - chosen[0].timestamp
        self.assertGreater(spanne, 2.0)

    def test_gedraengte_kandidaten_fuellen_auf(self):
        """Liegen die Kandidaten in Nestern, bleiben Zeitfenster leer."""
        from .visual import CropCandidate, select_crops

        candidates = [
            CropCandidate(timestamp=t, image=np.zeros((4, 4, 3), np.uint8),
                          box_height=100, sharpness=1.0, quality=float(i))
            for i, t in enumerate([0.0, 0.1, 0.2, 5.0, 5.1, 5.2])
        ]
        chosen = select_crops(candidates, 4)
        self.assertEqual(len(chosen), 4)
        self.assertEqual(chosen, sorted(chosen, key=lambda c: c.timestamp))
        self.assertEqual(len({id(c) for c in chosen}), 4)

    def test_gleiche_zeitstempel_stuerzen_nicht_ab(self):
        from .visual import CropCandidate, select_crops

        candidates = [
            CropCandidate(timestamp=1.0, image=np.zeros((4, 4, 3), np.uint8),
                          box_height=100, sharpness=1.0, quality=float(i))
            for i in range(6)
        ]
        self.assertEqual(len(select_crops(candidates, 4)), 4)

    def test_wenige_kandidaten_kommen_alle_durch(self):
        from .visual import CropCandidate, select_crops

        candidates = [
            CropCandidate(timestamp=float(i), image=np.zeros((4, 4, 3), np.uint8),
                          box_height=100, sharpness=1.0, quality=1.0)
            for i in range(2)
        ]
        self.assertEqual(len(select_crops(candidates, 4)), 2)

    def test_ohne_kandidaten_kommt_nichts(self):
        from .visual import select_crops

        self.assertEqual(select_crops([], 4), [])

    def test_kleine_boxen_werden_nicht_vorgemerkt(self):
        from .summary import TrackRecord
        from .visual import CropConfig, consider_crop

        record = TrackRecord(track_id=1)
        image = np.zeros((720, 1280, 3), dtype=np.uint8)
        self.assertFalse(
            consider_crop(record, image, (100, 100, 120, 140), 0.0, CropConfig())
        )
        self.assertEqual(record.crops, [])

    def test_ausschnitt_ist_quadratisch(self):
        from .visual import CropConfig, extract_crop

        image = np.random.randint(0, 255, (720, 1280, 3), dtype=np.uint8)
        crop = extract_crop(image, (600, 200, 660, 500), CropConfig())
        self.assertEqual(crop.shape, (224, 224, 3))

    def test_scharfes_bild_hat_hoehere_kennzahl(self):
        from .visual import sharpness

        glatt = np.full((200, 200, 3), 128, dtype=np.uint8)
        rauschen = np.random.default_rng(3).integers(
            0, 255, (200, 200, 3), dtype=np.uint8
        )
        self.assertGreater(sharpness(rauschen), sharpness(glatt))
        self.assertEqual(sharpness(glatt), 0.0)


class TestDebugbild(unittest.TestCase):
    def test_rolle_wird_eingezeichnet(self):
        from .draw import draw_tracks, role_label
        from .observation import Observation

        self.assertEqual(role_label("athlete", 0.82), "athlete 82 %")
        self.assertEqual(role_label("unknown", 0.4), "unknown")

        image = np.zeros((720, 1280, 3), dtype=np.uint8)
        observations = [Observation(0.0, 5, "person", 0.96, (600.0, 200.0, 660.0, 500.0), 0)]
        ohne = draw_tracks(image, observations, timestamp=0.0, frame_index=0)
        mit = draw_tracks(
            image, observations, timestamp=0.0, frame_index=0,
            roles={5: ("athlete", 0.82)},
        )
        self.assertEqual(mit.shape, image.shape)
        self.assertGreater(int(mit.sum()), int(ohne.sum()))


    def test_schilder_dicht_beieinander_ueberdecken_sich_nicht(self):
        """Im Pulk sollen beide Schilder lesbar bleiben."""
        from .draw import _free_slot, _overlaps

        placed = []
        for _ in range(4):
            top = _free_slot(300.0, 500.0, 40.0, 100.0, 180.0, 720, placed)
            rect = (100.0, top, 280.0, top + 40.0)
            for other in placed:
                self.assertFalse(_overlaps(rect, other), f"{rect} verdeckt {other}")
            placed.append(rect)

    def test_schild_bleibt_im_bild(self):
        from .draw import _free_slot

        oben = _free_slot(2.0, 60.0, 40.0, 0.0, 180.0, 720, [])
        unten = _free_slot(700.0, 719.0, 40.0, 0.0, 180.0, 720, [])
        self.assertGreaterEqual(oben, 0.0)
        self.assertLessEqual(unten + 40.0, 720.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
