"""Regressionen an den Grenzen zwischen Offline-Ablauf und Berechnung.

Die Referenz wurde vor dem Refactoring auf ce8f0b4 erzeugt. Hashes sichern
auch die nicht eigens projizierten JSON-Felder; Zeitpunkte bleiben lesbar.
Keine Modelle, kein Video und keine produktiven Ausgabedateien erforderlich.
"""

import hashlib
import json
from pathlib import Path
import unittest

import numpy as np

from .bib import select_candidates
from .bib_offline import OfflineBibConfig as BibConfig, profile_track
from .pipeline import TrackingPipeline
from .test_m21 import _StubClassifier, _StubDetector
from .tracking import ByteTracker
from .video import Frame
from .visual import CropConfig


# These new metadata fields are tested in test_context. This projection is
# only a regression comparison against the frozen pre-change algorithm output;
# production serialization has exactly one representation.
CONTEXT_FIELDS = {
    "frame_context", "source_context", "tracking_first_seen",
    "first_frame_context", "last_frame_context", "crop_bbox", "crop_timestamp",
    "crop_timestamp_origin", "geometry_score", "quality_score", "sharp_quality",
}


def baseline_values(value):
    if isinstance(value, dict):
        return {k: baseline_values(v) for k, v in value.items() if k not in CONTEXT_FIELDS}
    if isinstance(value, list):
        return [baseline_values(v) for v in value]
    return value


def digest(value):
    return hashlib.sha256(json.dumps(baseline_values(value), sort_keys=True).encode()).hexdigest()


def observations():
    # Original-PTS ausserhalb eines bei null beginnenden Debugvideos;
    # fruehe provisional-Bilder gehoeren weiterhin zum spaeter bestaetigten Track.
    return [dict(timestamp=100.013 + i * .137, frame=i,
                 bbox=[400., 100., 400. + (60 + i * 8) / 2.5, 160. + i * 8],
                 confidence=.9, state='provisional' if i < 4 else 'confirmed')
            for i in range(60)]


def m3_baseline():
    result = {}
    cases = [
        ('production', 'athlete', None, BibConfig()),
        ('unknown', 'unknown', None, BibConfig()),
        ('reference', 'unknown', 'athlete', BibConfig(evaluation=True)),
        ('excluded', 'athlete', 'not_athlete', BibConfig(evaluation=True)),
        ('reference_only', 'athlete', 'athlete', BibConfig(production=False, evaluation=True)),
        ('ladder', 'athlete', None, BibConfig(ladder=True)),
    ]
    for name, role, human, cfg in cases:
        p = profile_track(7, observations(),
                          dict(state='confirmed', role=role, role_score=.9),
                          1280, 720, cfg, human_role=human)
        shortlist = [c.timestamp for c in p.candidates]
        before = digest(p.to_dict())
        for c in p.candidates:
            c.sharpness = float((c.frame % 7 + 1) * 20)
        p.candidates = select_candidates(p.candidates, cfg)
        result[name] = dict(profile_sha256=before, selected_sha256=digest(p.to_dict()),
                            production_selected=p.production_selected,
                            bib_eligible=p.bib_eligible, reason=p.reason,
                            shortlist=shortlist, selected=[c.timestamp for c in p.candidates])
    return result


def pipeline_case():
    detections = [[([200 + i * 3, 100, 280 + i * 3, 350], .9)] for i in range(20)]
    detections += [[] for _ in range(20)]
    detections += [[([900, 100, 980, 350], .7)] for _ in range(2)]
    classifier = _StubClassifier()
    pipeline = TrackingPipeline(_StubDetector(detections), ByteTracker(),
                                width=1280, height=720, classifier=classifier,
                                crop_config=CropConfig(min_spacing=0.0))
    image = np.indices((720, 1280)).sum(axis=0).astype(np.uint8)
    image = np.repeat(image[:, :, None], 3, axis=2)
    frames = [Frame(i, 50.017 + i * .137, image) for i in range(len(detections))]
    return pipeline, classifier, frames


def pipeline_baseline():
    pipeline, classifier, frames = pipeline_case()
    rows = [o.to_dict() for _, obs in pipeline.run(frames) for o in obs]
    return dict(observations_sha256=digest(rows),
                summaries=[baseline_values(s.to_dict()) for s in pipeline.sorted_summaries()],
                classifier_calls=classifier.calls, classifier_crops=classifier.crops,
                skipped_visual=pipeline.skipped_visual,
                records_left=len(pipeline.records))


def pixel_baseline():
    import tempfile
    from unittest.mock import patch
    from PIL import Image
    from .m3a import CropWriter, harvest_crops
    from .video import VideoInfo

    cfg = BibConfig()
    profiles = [profile_track(i, observations(), dict(state='confirmed', role='athlete'),
                              1280, 720, cfg) for i in (7, 8)]
    missing = profile_track(9, [dict(o, timestamp=o['timestamp'] + 100) for o in observations()],
                            dict(state='confirmed', role='athlete'), 1280, 720, cfg)
    profiles.append(missing)
    # Zwei Tracks im selben Frame, zwei fehlende Zeitpunkte und ein ganz
    # fehlender Track. Die Bildzeiten liegen innerhalb der bisherigen 2 ms.
    image = np.indices((720, 1280)).sum(axis=0).astype(np.uint8)
    image = np.repeat(image[:, :, None], 3, axis=2)
    frames = [Frame(c.frame, c.timestamp + .0004, image)
              for c in profiles[0].candidates[1:-1]]
    with tempfile.TemporaryDirectory() as directory:
        writer = CropWriter(directory, 'png')
        with patch('racevision.m3a.probe_video', return_value=VideoInfo('unused', 1280, 720, 10, 300)), \
             patch('racevision.m3a.FrameReader', return_value=frames):
            stats = harvest_crops('unused', profiles, cfg, writer, quiet=True)
        images = {}
        for path in sorted(Path(directory).rglob('*.png')):
            with Image.open(path) as picture:
                pixels = np.asarray(picture)
                images[str(path.relative_to(directory))] = dict(
                    shape=list(pixels.shape), sha256=hashlib.sha256(pixels.tobytes()).hexdigest())
    return dict(profiles_sha256=digest([p.to_dict() for p in profiles]),
                images=images, written=writer.written,
                stats={k:v for k,v in stats.items() if k != 'seconds'})


class TestBaseline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.expected = json.loads((Path(__file__).parent / 'fixtures' / 'contracts.json').read_text())

    def test_m3_offline_baseline(self):
        self.assertEqual(m3_baseline(), self.expected['m3'])

    def test_pixels_and_offline_files(self):
        self.assertEqual(pixel_baseline(), self.expected['pixels'])

    def test_pipeline_offline_baseline(self):
        self.assertEqual(pipeline_baseline(), self.expected['pipeline'])


class TestActiveTrackInput(unittest.TestCase):
    def test_m3_accepts_observations_while_tracking_continues(self):
        from .bib import profile_observations

        pipeline, classifier, frames = pipeline_case()
        run = pipeline.run(frames)
        rows = [o for _ in range(10) for o in next(run)[1]]
        self.assertFalse(pipeline.summaries)
        self.assertEqual(classifier.calls, 0)
        record = pipeline.records[1]
        # Bereits unterstuetzte Policy: alle Rollen betrachten.
        profile = profile_observations(1, rows, 1280, 720, BibConfig(roles=()),
                                       state=record.state)
        self.assertTrue(profile.bib_eligible)
        self.assertEqual(profile.first_seen, rows[0].timestamp)
        self.assertTrue(all(c.timestamp in [o.timestamp for o in rows]
                            for c in profile.candidates))
        self.assertIs(pipeline.records[1], record)
        self.assertFalse(pipeline.summaries)
        self.assertEqual(classifier.calls, 0)
        self.assertEqual(next(run)[1][0].track_id, 1)
        list(run)
        self.assertEqual(pipeline.summaries[1].detections, 20)


class TestReusableComputation(unittest.TestCase):
    def test_assessment_does_not_close_or_consume_record(self):
        from .pipeline import assess_record

        pipeline, classifier, frames = pipeline_case()
        run = pipeline.run(frames)
        for _ in range(12):
            next(run)
        record = pipeline.records[1]
        times, boxes, crops = list(record.times), list(record.boxes), list(record.crops)
        features, assessment = assess_record(record, 1280, 720, classifier=classifier)
        self.assertEqual(features['last_seen'], frames[11].timestamp)
        self.assertIsNotNone(assessment.visual)
        self.assertEqual(classifier.calls, 1)
        self.assertEqual(record.times, times)
        self.assertEqual(record.boxes, boxes)
        self.assertEqual(record.crops, crops)
        self.assertIs(pipeline.records[1], record)
        self.assertFalse(pipeline.summaries)
        self.assertEqual(next(run)[1][0].track_id, 1)
        list(run)
        self.assertEqual(pipeline.summaries[1].detections, 20)
        self.assertEqual(record.crops, [])  # Nur finalize gibt sie frei.
        self.assertEqual(classifier.calls, 2)

    def test_classifier_needs_no_telemetry_counter(self):
        from .pipeline import assess_record
        from .summary import TrackRecord
        from .visual import consider_crop
        from .roles import VisualEvidence

        class Classifier:
            def classify(self, crops):
                return VisualEvidence(crops=len(crops))

        record = TrackRecord(1, state='confirmed')
        record.add(42.123, (20, 20, 120, 250), .9)
        consider_crop(record, np.zeros((300, 200, 3), dtype=np.uint8),
                      record.boxes[0], record.times[0])
        _, assessment = assess_record(record, 200, 300, classifier=Classifier())
        self.assertIsNotNone(assessment.visual)
        self.assertEqual(len(record.crops), 1)

    def test_candidate_pixels_and_reduction_without_video_or_files(self):
        from .bib import BibConfig as CoreConfig, profile_observations
        from .bib_pixels import collect_candidate_crops, reduce_available_candidates
        from .observation import Observation

        cfg = CoreConfig()
        rows = [Observation(track_id=7, cls='person', **o) for o in observations()]
        p = profile_observations(7, rows, 1280, 720, cfg, state='confirmed', role='athlete')
        frames = [Frame(c.frame, c.timestamp, np.full((720, 1280, 3), c.frame, dtype=np.uint8))
                  for c in p.candidates]
        ready = []
        def consume(profile, crops):
            selected = reduce_available_candidates(profile, crops, cfg)
            ready.extend(selected)
            for c in selected:
                x1, y1, x2, y2 = c.crop_bbox
                self.assertEqual(crops[c.timestamp].shape, (y2-y1, x2-x1, 3))
                self.assertTrue(np.all(crops[c.timestamp] == c.frame))
                self.assertIsNone(c.crop_path)
        stats = collect_candidate_crops(iter(frames), [p], cfg, consume)
        self.assertEqual(stats['missing'], 0)
        self.assertEqual(len(ready), cfg.candidates_per_track)
        self.assertEqual([c.timestamp for c in ready], sorted(c.timestamp for c in ready))
        self.assertNotIn('human_role', p.to_dict())
        self.assertNotIn('selection_source', p.to_dict())

    def test_evaluation_does_not_change_production_result(self):
        from .bib import BibConfig as CoreConfig, profile_observations
        from .observation import Observation

        rows = [Observation(track_id=7, cls='person', **o) for o in observations()]
        def production():
            return profile_observations(7, rows, 1280, 720, CoreConfig(),
                                        state='confirmed', role='athlete').to_dict()
        expected = production()
        for human in ('athlete', 'not_athlete', 'unclear'):
            report = profile_track(7, observations(), dict(state='confirmed', role='athlete'),
                                   1280, 720, BibConfig(evaluation=True), human_role=human)
            self.assertTrue(report.production_selected)
            self.assertEqual(production(), expected)
        self.assertTrue(expected['bib_eligible'])


if __name__ == '__main__':
    unittest.main()
