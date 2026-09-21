"""Source/result boundaries; no models, network or recognition implementation."""

from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from .bib import BibConfig, profile_observations
from .bib_offline import OfflineBibConfig, profile_track
from .bib_pixels import candidate_times, collect_candidate_crops
from .cli import build_parser, run as run_cli
from .context import FrameContext, SourceContext
from .m3a import load_observations, load_summaries, write_tracks
from .observation import ObservationWriter
from .pipeline import TrackingPipeline
from .summary import SummaryWriter
from .test_m21 import _StubDetector
from .tracking import ByteTracker
from .video import Frame, FrameReader, VideoInfo


def make_run(context, offset=0.0):
    # Track born AFTER the first frame; one missing detection then reactivation.
    box = ([80, 20, 180, 280], .923456)
    detections = [[], [box], [box], [], [box], [box]]
    pipeline = TrackingPipeline(_StubDetector(detections), ByteTracker(),
                                width=320, height=300, context=context)
    image = np.indices((300, 320)).sum(axis=0).astype(np.uint8)
    image = np.repeat(image[:, :, None], 3, axis=2)
    frames = [Frame(i, offset + .012345 + i * .1, image, source_index=i * 3,
                    context=context, timestamp_origin="source_pts")
              for i in range(len(detections))]
    return pipeline, frames


class TestSourceBoundaries(unittest.TestCase):
    def test_interleaved_sources_keep_local_ids_times_and_history(self):
        contexts = [SourceContext("Course01", "run-a"), SourceContext("Course02", "run-b")]
        cases = [make_run(contexts[0], 100), make_run(contexts[1], 800)]
        runs = [p.run(f) for p, f in cases]
        rows = [[], []]
        for _ in range(6):
            for i, run in enumerate(runs):
                rows[i].extend(next(run)[1])
        for i, (pipeline, frames) in enumerate(cases):
            record = pipeline.records[1]
            self.assertEqual(record.tracking_first_seen, frames[1].timestamp)
            self.assertEqual(record.times[0], frames[2].timestamp)
            self.assertEqual(record.first_frame_context, rows[i][0].frame_context)
            self.assertEqual(record.last_frame_context.source, contexts[i])
            self.assertEqual({o.track_id for o in rows[i]}, {1})
            self.assertEqual(len(rows[i]), 3)
            list(runs[i])
            summary = pipeline.summaries[1]
            self.assertEqual(summary.tracking_first_seen, frames[1].timestamp)
            self.assertEqual(summary.first_seen, frames[2].timestamp)
            self.assertEqual(summary.last_seen, frames[-1].timestamp)
            self.assertEqual(summary.last_frame_context.source, contexts[i])
            self.assertEqual(summary.to_dict()["tracking_first_seen"],
                             frames[1].timestamp)
        # Each interleaved source must have the same functional result alone.
        for i, (pipeline, _) in enumerate(cases):
            isolated, frames = make_run(contexts[i], 100 if i == 0 else 800)
            list(isolated.run(frames))
            self.assertEqual(pipeline.summaries[1].to_dict(), isolated.summaries[1].to_dict())

    def test_wrong_source_or_run_rejected_before_batch_advances(self):
        for other in (SourceContext("B", "1"), SourceContext("A", "2")):
            p, frames = make_run(SourceContext("A", "1"))
            frames[1] = replace(frames[1], context=other)
            with self.assertRaisesRegex(ValueError, "source/run"):
                list(p.run(frames, batch_size=2))
            self.assertEqual(p.tracker.frame_id, 0)
            self.assertEqual(p.records, {})

    def test_dimension_change_rejected_before_batch_advances(self):
        p, frames = make_run(SourceContext("A", "1"))
        frames[1] = replace(frames[1], image=frames[1].image[:100])
        with self.assertRaisesRegex(ValueError, "dimensions"):
            list(p.run(frames, batch_size=2))
        self.assertEqual(p.tracker.frame_id, 0)

    def test_one_frame_reference_shared_without_consumer_gating(self):
        ctx = SourceContext("A", "1")
        image = np.zeros((300, 320, 3), dtype=np.uint8)
        detector = _StubDetector([[([10, 20, 80, 200], .912345),
                                   ([180, 20, 280, 280], .834567)]])
        p = TrackingPipeline(detector, ByteTracker(), width=320, height=300, context=ctx)
        frame, rows = next(p.run([Frame(0, 70.123456, image, source_index=25)]))
        self.assertEqual(len(rows), 2)
        self.assertIs(rows[0].frame_context, rows[1].frame_context)
        self.assertEqual(rows[0].state, "provisional")
        self.assertEqual(rows[0].frame_context.source, ctx)
        self.assertEqual(rows[0].frame_context.source_index, 25)
        self.assertEqual(rows[0].frame_context.timestamp, frame.timestamp)
        self.assertAlmostEqual(rows[0].confidence, .912345, places=6)
        self.assertEqual(rows[0].to_dict()["timestamp"], 70.123)
        self.assertEqual(rows[0].to_dict()["frame_context"]["timestamp"], frame.timestamp)

    def test_source_can_be_bound_from_first_frame_but_not_mid_run(self):
        ctx = SourceContext("A", "1")
        p, frames = make_run(None)
        frames = [replace(f, context=ctx) for f in frames]
        list(p.run(frames))
        self.assertEqual(p.context, ctx)
        p, frames = make_run(None)
        frames[1] = replace(frames[1], context=ctx)
        with self.assertRaisesRegex(ValueError, "unidentified"):
            list(p.run(frames))


class TestMetadataRoundTrip(unittest.TestCase):
    def test_cli_assigns_fresh_run_ids_and_preserves_explicit_identity(self):
        contexts = []
        with tempfile.TemporaryDirectory() as directory:
            obs_path = str(Path(directory) / "observations.jsonl")
            sum_path = str(Path(directory) / "summaries.jsonl")
            for extra in ([], [], ["--source-id", "Course01", "--run-id", "explicit"]):
                args = build_parser().parse_args([
                    "--input", "input.mp4", "--quiet", "--roles", "motion",
                    "--observations", obs_path, "--summaries", sum_path, *extra])
                stub, frames = make_run(None)
                with patch("racevision.cli.probe_video", return_value=VideoInfo("input.mp4", 320, 300, 10, 1)), \
                     patch("racevision.cli.PersonDetector", return_value=stub.detector), \
                     patch("racevision.cli.FrameReader", return_value=frames) as reader, \
                     patch("racevision.cli.report"):
                    self.assertEqual(run_cli(args), 0)
                context = reader.call_args.kwargs["context"]
                contexts.append(context)
                rows = [json.loads(line) for line in Path(obs_path).read_text().splitlines()]
                summary = json.loads(Path(sum_path).read_text())
                self.assertTrue(all(r["frame_context"]["source"] == context.to_dict() for r in rows))
                self.assertEqual(summary["first_frame_context"]["source"], context.to_dict())
                self.assertEqual(summary["tracking_first_seen"], frames[1].timestamp)
                self.assertEqual(summary["first_seen"], round(frames[2].timestamp, 3))
        self.assertEqual(contexts[0].source_id, str(Path("input.mp4").resolve()))
        self.assertNotEqual(contexts[0].run_id, contexts[1].run_id)
        self.assertEqual(contexts[2], SourceContext("Course01", "explicit"))

    def test_active_profile_retains_context_before_summary(self):
        p, frames = make_run(SourceContext("A", "1"))
        run = p.run(frames)
        rows = [o for _ in range(3) for o in next(run)[1]]
        self.assertFalse(p.summaries)
        profile = profile_observations(1, rows, 320, 300,
                                       BibConfig(roles=(), confirmed_only=False),
                                       state=p.records[1].state,
                                       tracking_first_seen=p.records[1].tracking_first_seen)
        self.assertTrue(profile.candidates)
        self.assertIs(profile.candidates[0].frame_context, rows[0].frame_context)
        self.assertEqual(profile.tracking_first_seen, frames[1].timestamp)
        self.assertEqual(profile.first_seen, frames[2].timestamp)
        self.assertFalse(p.summaries)
        list(run)

    def test_files_m3_and_crops_preserve_reference_and_score_meaning(self):
        ctx = SourceContext("Course01", "run-1")
        p, frames = make_run(ctx, 100)
        observations = [o for _, rows in p.run(frames) for o in rows]
        summary = p.summaries[1]
        with tempfile.TemporaryDirectory() as directory:
            obs_path = str(Path(directory) / "observations.jsonl")
            sum_path = str(Path(directory) / "summaries.jsonl")
            with ObservationWriter(obs_path) as writer:
                for observation in observations:
                    writer.write(observation)
            with SummaryWriter(sum_path) as writer:
                writer.write(summary)
            rows = load_observations(obs_path)[1]
            sums = load_summaries(sum_path)
            # Force only the existing selection policy; no BIB result is created.
            profile = profile_track(1, rows, sums[1], 320, 300,
                                    config=OfflineBibConfig(roles=(), confirmed_only=False))
            self.assertEqual(profile.source_context, ctx)
            self.assertEqual(profile.tracking_first_seen, frames[1].timestamp)
            candidate = profile.candidates[0]
            ref = candidate.frame_context
            self.assertEqual(ref, observations[0].frame_context)
            self.assertEqual(candidate.frame, observations[0].frame)
            self.assertEqual(candidate.confidence, rows[0]["confidence"])
            # Replay counters may differ after seeking. Preserve requested
            # reference and record the ACTUAL matched source time separately.
            replay = [replace(frames[c.frame], index=0, source_index=0,
                              timestamp=c.timestamp + .0004) for c in profile.candidates]
            crops = []
            stats = collect_candidate_crops(replay, [profile], BibConfig(),
                                            lambda _, pixels: crops.append(pixels))
            self.assertEqual(stats["missing"], 0)
            self.assertIs(candidate.frame_context, ref)
            self.assertEqual(candidate.crop_timestamp, candidate.timestamp + .0004)
            x1, y1, x2, y2 = candidate.crop_bbox
            self.assertEqual(crops[0][candidate.timestamp].shape, (y2-y1, x2-x1, 3))
            output = str(Path(directory) / "m3.jsonl")
            write_tracks([profile], output, {})
            saved = json.loads(Path(output).read_text().splitlines()[1])
            self.assertEqual(saved["source_context"], ctx.to_dict())
            self.assertEqual(saved["candidates"][0]["crop_bbox"], list(candidate.crop_bbox))
            for field in ("geometry_score", "quality_score", "sharp_quality"):
                self.assertEqual(saved["candidates"][0][field], getattr(candidate, field))
            self.assertEqual(FrameContext.from_dict(saved["candidates"][0]["frame_context"]), ref)
            self.assertEqual(saved, profile.to_dict())

    def test_mixed_sources_rejected_in_profiles_pixel_batches_and_files(self):
        cases = [make_run(SourceContext("A", "1")), make_run(SourceContext("A", "2"))]
        rows = [[o for _, obs in p.run(frames) for o in obs] for p, frames in cases]
        cfg = BibConfig(roles=(), confirmed_only=False)
        with self.assertRaisesRegex(ValueError, "source/run"):
            profile_observations(1, rows[0] + rows[1], 320, 300, cfg, state="confirmed")
        profiles = [profile_observations(1, r, 320, 300, cfg, state="confirmed") for r in rows]
        with self.assertRaisesRegex(ValueError, "source/run"):
            candidate_times(profiles)
        with self.assertRaisesRegex(ValueError, "source"):
            collect_candidate_crops(cases[1][1], [profiles[0]], cfg, lambda *_: None)
        with self.assertRaisesRegex(ValueError, "source/run"):
            profile_track(1, [o.to_dict() for o in rows[0]],
                          cases[1][0].summaries[1].to_dict(), 320, 300)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mixed.jsonl"
            path.write_text("\n".join(json.dumps(o.to_dict())
                                       for r in rows for o in r))
            with self.assertRaisesRegex(ValueError, "sources/runs"):
                load_observations(str(path))
            path.write_text("\n".join(json.dumps(p.summaries[1].to_dict())
                                       for p, _ in cases))
            with self.assertRaisesRegex(ValueError, "sources/runs"):
                load_summaries(str(path))


class TestFrameTimeProvenance(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required")
    def test_real_decoder_cadence_and_seek_keep_source_time(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "frames.mp4")
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi",
                            "-i", "testsrc2=size=64x64:rate=10", "-t", "0.5",
                            "-c:v", "libx264", "-threads", "1", path],
                           check=True, capture_output=True)
            info = VideoInfo(path, 64, 64, 10, .5)
            ctx = SourceContext("test", "run")
            frames = list(FrameReader(info, cadence=5, context=ctx))
            self.assertEqual([f.index for f in frames], [0, 1, 2])
            self.assertEqual([f.source_index for f in frames], [0, 2, 4])
            self.assertEqual([f.timestamp for f in frames], [0, .2, .4])
            self.assertTrue(all(f.timestamp_origin == "source_pts" for f in frames))
            seek = list(FrameReader(info, start=.2, context=ctx))
            self.assertEqual(seek[0].timestamp, .2)
            self.assertEqual(seek[0].source_index, 0)
            self.assertEqual(seek[0].reference().source, ctx)

    def test_reader_marks_fallback_and_keeps_decoded_index(self):
        ctx = SourceContext("A", "1")
        proc = SimpleNamespace(stdout=BytesIO(bytes(2*2*3*3)),
                               stderr=BytesIO(b"pts_time:0\npts_time:++\npts_time:0.25\n"),
                               poll=lambda: 0, returncode=0)
        with patch("racevision.video._require"), patch("racevision.video.subprocess.Popen", return_value=proc):
            frames = list(FrameReader(VideoInfo("unused", 2, 2, 10, 1), context=ctx))
        self.assertEqual([f.timestamp for f in frames], [0, .1, .25])
        self.assertEqual([f.timestamp_origin for f in frames], ["source_pts", "estimated", "source_pts"])
        self.assertEqual([f.source_index for f in frames], [0, 1, 2])
        self.assertEqual(frames[1].reference().source, ctx)
        self.assertEqual(frames[1].reference().to_dict()["timestamp_origin"], "estimated")

    def test_nonfinite_time_is_not_an_exact_frame_reference(self):
        for value in (float("nan"), float("inf")):
            with self.assertRaisesRegex(ValueError, "finite"):
                Frame(0, value, np.zeros((2, 2, 3))).reference()


if __name__ == "__main__":
    unittest.main()
