"""Live Pipeline v1 (docs/LIVE.md): config, events, state, flow, stream handoff, API, service run.

No models, no ffmpeg: detector, extractor and source are small fakes; the
tracker, BibFlow, scheduler, attribution and aggregation are the real ones.
"""

import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

import numpy as np

from .bib_evidence import BibAttempt, BibEvidence, Producer, TextHypothesis
from .bib_flow import BibFlow
from .bib_track import Aggregation, ExactAggregation
from .context import FrameContext, SourceContext
from .detection import Detection
from .live_api import ApiError, LiveApi
from .live_config import ConfigError, api_status_url, load, monitoring_url, parse, redact
from .live_state import EventLog, LiveState
from .moments import CapturePolicy, MomentStore
from .monitor import TrackLabel, label_text, render
from .observation import Observation
from .scene import Line, Scene
from .scheduler import Scheduler, promise
from .stream import LatestFrame, frames_from
from .video import Frame, VideoInfo

ROOT = Path(__file__).resolve().parent.parent
PRODUCER = Producer("fake_reader", "1")


def frame_context(t: float, run: str = "r1") -> FrameContext:
    return FrameContext(SourceContext("cam", run), t, 0, None, 1280, 720, "source_pts")


def observation(track: int, t: float, box, state: str = "confirmed") -> Observation:
    return Observation(t, track, "person", 0.9, tuple(box), 0, state, frame_context(t))


def reading_attempt(job, text: str = "128", score: float = 0.9) -> BibAttempt:
    """Evidence in the torso of the job's person box."""
    x1, y1, x2, y2 = job.moment.person_bbox
    cx, cy = (x1 + x2) / 2, y1 + (y2 - y1) * 0.4
    region = (cx - 10, cy - 8, cx + 10, cy + 8)
    return BibAttempt(job.moment.frame, job.moment.track_id, job.moment.person_bbox, job.moment.crop_bbox,
                      PRODUCER, (BibEvidence(region, None, "text", (TextHypothesis(text, score),)),))


class TestConfig(unittest.TestCase):
    def test_shipped_template_is_valid(self):
        config = load(ROOT / "config" / "race-vision.yml")
        self.assertEqual(config.api.port, 8780)
        self.assertEqual(config.bib.extractor, "doctr")
        # Monitoring is one switch: the template's visible defaults resolve to a target on the source's server.
        self.assertEqual((config.monitoring.publish_url, config.monitoring.fps, config.monitoring.width),
                         ("auto", 10, 960))
        self.assertEqual(monitoring_url(config), "rtsp://127.0.0.1:8554/finish-racevision")
        text = (ROOT / "config" / "race-vision.yml").read_text().replace("enabled: false", "enabled: true", 1)
        self.assertIn("monitoring:\n  enabled: true", text)
        path = Path(tempfile.mkdtemp()) / "race-vision.yml"
        path.write_text(text)
        self.assertTrue(load(path).monitoring.enabled)

    def test_monitoring_url_is_derived_from_the_source_or_explicit(self):
        def target(source, **monitoring):
            return monitoring_url(parse({"source": {"id": "cam", "url": source},
                                         "monitoring": {"enabled": True, **monitoring}}))

        self.assertEqual(target("rtsp://127.0.0.1:8554/finish-live"), "rtsp://127.0.0.1:8554/finish-racevision")
        self.assertEqual(target("rtsp://127.0.0.1:8554/start-live"), "rtsp://127.0.0.1:8554/start-racevision")
        self.assertEqual(target("rtsp://10.0.0.2:8554/cam"), "rtsp://10.0.0.2:8554/cam-racevision")
        self.assertEqual(target("rtsp://10.0.0.2:8554/live"), "rtsp://10.0.0.2:8554/live-racevision")
        self.assertEqual(target("rtsp://u:pw@10.0.0.2:8554/a/finish-live/?x=1"),
                         "rtsp://u:pw@10.0.0.2:8554/a/finish-racevision")         # same server and user
        self.assertEqual(target("rtsp://10.0.0.2:8554/finish-live", publish_url=""),
                         "rtsp://10.0.0.2:8554/finish-racevision")                 # 0.1.0 files: "" = auto
        self.assertEqual(target("rtsp://10.0.0.2:8554/finish-live", publish_url="rtsp://10.0.0.30:8554/mon"),
                         "rtsp://10.0.0.30:8554/mon")                               # explicit override

    def test_unknown_keys_and_missing_values_are_errors(self):
        base = {"source": {"id": "cam", "url": "rtsp://10.0.0.2:8554/cam"}}
        self.assertEqual(parse(base).source.id, "cam")
        for broken, message in (
                ({**base, "sourc": {}}, "unknown section"),
                ({"source": {"id": "cam", "url": "rtsp://h/x", "ulr": "x"}}, "unknown key"),
                ({"source": {"id": "cam"}}, "source.url"),
                ({**base, "monitoring": {"enabled": True, "publish_url": "rtsp://10.0.0.2:8554/cam/"}},
                 "source stream itself"),
                ({"source": {"id": "cam", "url": "rtsp://10.0.0.2:8554/"}, "monitoring": {"enabled": True}},
                 "auto needs a path"),
                ({**base, "monitoring": {"enabled": True, "publish_url": "http://h/x"}}, "publish_url"),
                ({**base, "api": {"port": "80"}}, "integer"),
                ({"source": {"id": "cam", "url": "http://h/x"}}, "rtsp"),
                ({**base, "scene": {"near_zone": "z"}}, "scene.file")):
            with self.subTest(message=message), self.assertRaisesRegex(ConfigError, message):
                parse(broken)

    def test_local_api_check_uses_the_bound_address(self):
        base = {"source": {"id": "cam", "url": "rtsp://10.0.0.2:8554/cam"}}
        self.assertEqual(api_status_url(parse(base)), "http://127.0.0.1:8780/api/v1/status")
        self.assertEqual(api_status_url(parse({**base, "api": {"listen": "10.77.0.108", "port": 9000}})),
                         "http://10.77.0.108:9000/api/v1/status")
        self.assertEqual(api_status_url(parse({**base, "api": {"enabled": False}})), "")

    def test_passwords_are_redacted(self):
        self.assertEqual(redact("rtsp://cam:secret@10.0.0.2:8554/x"), "rtsp://cam:***@10.0.0.2:8554/x")
        self.assertEqual(redact("rtsp://10.0.0.2/x"), "rtsp://10.0.0.2/x")


class TestEventLog(unittest.TestCase):
    def test_cursor_continues_resets_and_reports_gaps(self):
        events = EventLog(epoch="e1", maxlen=3)
        for _ in range(2):
            events.emit("run_started")
        first = events.since(None)
        self.assertEqual([e["sequence"] for e in first["events"]], [1, 2])
        self.assertEqual(first["next"], "e1:2")
        events.emit("run_ended")
        self.assertEqual([e["sequence"] for e in events.since(first["next"])["events"]], [3])
        self.assertEqual(events.since("e1:3")["events"], [])
        self.assertTrue(events.since("other:2")["reset"])            # service restarted
        events.emit("run_started")                                    # sequence 1 falls out (maxlen 3)
        answer = events.since("e1:0")
        self.assertTrue(answer["gap"])
        self.assertEqual(answer["events"][0]["sequence"], 2)
        limited = events.since("e1:1", limit=1)
        self.assertTrue(limited["more"])
        self.assertEqual(limited["next"], "e1:2")


class TestLiveState(unittest.TestCase):
    def setUp(self):
        scene = Scene("s", (), (Line("finish", (0, 500), (1280, 500)),))
        self.state = LiveState("cam", Aggregation(), scene, EventLog(epoch="e"))
        self.state.start_run("r1", 1280, 720, 25.0)

    def types(self):
        return [e["type"] for e in self.state.events.since(None)["events"]]

    def test_experimental_exact_rule_can_share_flow_and_published_state(self):
        state = LiveState("cam", ExactAggregation(), None, EventLog(epoch="e"))
        state.start_run("r1", 1280, 720, 25.0)
        flow = BibFlow(CapturePolicy(), MomentStore(), Scheduler(), aggregation=state.aggregation)
        for index, text in enumerate(("2121", "212", "212", "212")):
            t = 20.0 + index
            box = (100, 200, 200, 480)
            state.observe("r1", t, [observation(7, t, box)], edge=t)
            flow.capture(t, [(7, box, frame_context(t))])
            job = flow.scheduler.next(t + .1)
            self.assertIsNotNone(job)
            state.bib_applied("r1", flow.apply(job, reading_attempt(job, text=text), t + .2), t + .2)
            if index < 3:
                self.assertNotIn(7, flow.plausible)
                self.assertNotIn("bib_plausible", [e["type"] for e in state.events.since(None)["events"]])
        declarations = [e for e in state.events.since(None)["events"] if e["type"] == "bib_plausible"]
        self.assertEqual([e["bib"] for e in declarations], ["212"])
        self.assertIn(7, flow.plausible)
        self.assertEqual(state.track_detail(7)["bib"]["leader"], "212")

    def test_late_binding_after_track_end_keeps_both_time_axes(self):
        state = self.state
        state.observe("r1", 10.0, [observation(7, 10.0, (100, 200, 200, 480))], edge=10.2)
        state.observe("r1", 10.5, [observation(7, 10.5, (100, 240, 200, 520))], edge=10.7)   # crosses y=500
        state.observe("r1", 11.5, [observation(7, 11.5, (100, 260, 200, 540))], edge=11.6)

        class Summary:
            track_id, state, assessment, role = 7, "confirmed", None, "unknown"
        state.track_ended("r1", Summary(), edge=12.0)

        policy_flow = BibFlow(CapturePolicy(), MomentStore(), Scheduler(), aggregation=state.aggregation)
        policy_flow.capture(10.0, [(7, (100, 200, 200, 480), frame_context(10.0))])
        policy_flow.capture(10.5, [(7, (100, 300, 200, 580), frame_context(10.5))])
        for known in (15.0, 16.0):                                     # readings known after the track ended
            job = policy_flow.scheduler.next(known)
            state.bib_applied("r1", policy_flow.apply(job, reading_attempt(job), known), known)

        self.assertEqual(self.types(), ["run_started", "track_started", "line_crossed", "track_ended",
                                        "bib_reading", "bib_candidates_changed", "bib_reading",
                                        "bib_candidates_changed", "bib_plausible"])
        plausible = self.state.events.since(None)["events"][-1]
        self.assertEqual((plausible["bib"], plausible["known_at"], plausible["media_time"]), ("128", 16.0, 10.5))
        self.assertLess(plausible["media_time"], plausible["known_at"])
        crossing = next(e for e in self.state.events.since(None)["events"] if e["type"] == "line_crossed")
        self.assertEqual((crossing["line"], crossing["known_at"]), ("finish", 10.7))
        # Time machine: at media time 10.2 the number was not known at 15.5, but at 16.0; at 11.2 the
        # track was present without a reading of its own -- the number is projected by track identity.
        self.assertEqual(state.lookup(10.2, 15.5)["tracks"][0]["status"], "unresolved")
        inside = state.lookup(10.2, 16.0)["tracks"][0]
        self.assertEqual((inside["leader"], inside["status"], inside["projected"]), ("128", "plausible", False))
        self.assertTrue(state.lookup(11.2, 16.0)["tracks"][0]["projected"])
        detail = state.track_detail(7)
        self.assertEqual([t["status"] for t in detail["bib_timeline"]], ["unresolved", "plausible"])
        self.assertFalse(detail["active"])

    def test_prune_forgets_old_ended_tracks_only(self):
        self.state.observe("r1", 1.0, [observation(1, 1.0, (0, 0, 50, 150)), observation(2, 1.0, (60, 0, 110, 150))],
                           edge=1.0)

        class Summary:
            track_id, state, assessment, role = 1, "confirmed", None, "unknown"
        self.state.track_ended("r1", Summary(), edge=2.0)
        self.state.tracks[("r1", 1)].ended_wall = time.time() - 10_000
        (key, detail), = self.state.prune()
        self.assertEqual((key, detail["track_id"], detail["active"]), (("r1", 1), 1, False))
        self.assertEqual(list(self.state.tracks), [("r1", 2)])


class TestBibFlow(unittest.TestCase):
    def test_forget_releases_capture_and_expired_attribution_history(self):
        from .bib_attribution import TorsoAttributor

        flow = BibFlow(CapturePolicy(), MomentStore(), Scheduler(),
                       attributor=TorsoAttributor(history_s=10.0))
        for track in (1, 2):
            flow.capture(0.0, [(track, (100, 100, 200, 400), frame_context(0.0))])
            job = flow.scheduler.next(0.1)
            flow.apply(job, reading_attempt(job), 0.2)
        flow.forget(1, now=20.0)
        self.assertNotIn(1, flow.policy._last)
        self.assertIn(2, flow.policy._last)
        self.assertNotIn(1, flow.readings)
        self.assertIn(2, flow.readings)
        self.assertEqual(flow.attributor._seen, {})

    def flow(self):
        return BibFlow(CapturePolicy(near_height=100), MomentStore(), Scheduler())

    def test_plausible_cancels_follow_up_but_not_base_work(self):
        flow = self.flow()
        box = (100, 100, 200, 400)
        flow.capture(0.0, [(3, box, frame_context(0.0))])                   # base
        flow.capture(0.1, [(3, box, frame_context(0.1))])                   # reserve (near, too soon)
        first = flow.scheduler.next(0.2)
        applied = flow.apply(first, reading_attempt(first), 0.2)
        self.assertEqual(applied.follow_up_jobs, 1)                         # the reserve moment around it
        flow.capture(0.7, [(3, (100, 200, 200, 500), frame_context(0.7))])  # moved: another base moment
        follow = flow.scheduler.next(0.8)
        self.assertEqual(follow.kind, "base")                               # base before follow-up
        applied = flow.apply(follow, reading_attempt(follow), 0.9)
        self.assertEqual(applied.became_plausible, [3])
        self.assertEqual(flow.scheduler.outcomes["cancelled"], 1)          # the waiting follow-up
        flow.capture(1.4, [(3, (100, 300, 200, 600), frame_context(1.4))])  # base continues after plausible
        self.assertEqual(flow.scheduler.next(1.5).kind, "base")

    def test_live_moments_keep_their_crop(self):
        flow = self.flow()
        image = np.full((720, 1280, 3), 200, np.uint8)
        moment, = flow.capture(5.0, [(1, (100, 100, 200, 400), frame_context(5.0))], image, captured_at=5.4)
        self.assertEqual(moment.captured_at, 5.4)
        query = BibFlow.query(flow.scheduler.next(6.0))
        x1, y1, x2, y2 = moment.crop_bbox
        self.assertEqual(query.pixels.shape, (y2 - y1, x2 - x1, 3))
        self.assertLess(abs(int(query.pixels.mean()) - 200), 3)

    def test_telemetry_with_waiting_jobs(self):
        from .live import LiveService

        with tempfile.TemporaryDirectory() as tmp:
            config = parse({"source": {"id": "cam", "url": "rtsp://127.0.0.1:8554/cam"},
                            "storage": {"dir": tmp}, "api": {"enabled": False}})
            service = LiveService(config, detector=FakeDetector(), tracker_factory=lambda: None, extractor=None)
            service.flow = self.flow()
            service.flow.capture(5.0, [(1, (100, 100, 200, 400), frame_context(5.0)),
                                       (2, (300, 100, 400, 400), frame_context(5.0))])
            row = service.telemetry_row()
            self.assertEqual(row["jobs"]["pending"], {"base": 2, "follow_up": 0})

    def test_moments_record_size_and_cut_off_for_the_scheduler(self):
        flow = self.flow()
        inside, at_border = flow.capture(5.0, [(1, (100, 100, 200, 400), frame_context(5.0)),
                                               (2, (1100, 300, 1280, 720), frame_context(5.0))])
        self.assertEqual(inside.quality, {"height_px": 300.0, "cut_off": False})
        self.assertEqual(at_border.quality, {"height_px": 420.0, "cut_off": True})
        self.assertLess(promise(at_border), at_border.quality["height_px"])       # cut off: less promising


class TestStreamHandoff(unittest.TestCase):
    def test_newest_frame_wins_and_replacements_are_counted(self):
        slot = LatestFrame()
        for i in range(5):
            slot.put(Frame(i, i * 0.04, np.zeros((4, 4, 3), np.uint8)), wall=float(i))
        self.assertEqual((slot.received, slot.replaced, slot.edge), (5, 4, 0.16))
        self.assertEqual(slot.take(0.1).frame.index, 4)
        slot.close("end of stream")
        self.assertIsNone(slot.take(0.1))

    def test_rate_limit_and_end(self):
        slot = LatestFrame()
        stop = threading.Event()

        def feed():
            for i in range(20):
                slot.put(Frame(i, i * 0.05, np.zeros((4, 4, 3), np.uint8)), wall=0.0)
                time.sleep(0.01)
            slot.close("end of stream")

        threading.Thread(target=feed).start()
        frames = list(frames_from(slot, max_rate_hz=5.0, stop=stop))
        self.assertTrue(all(b.timestamp - a.timestamp >= 0.2 - 1e-9 for a, b in zip(frames, frames[1:])))
        self.assertEqual([f.index for f in frames], list(range(len(frames))))


class TestMonitor(unittest.TestCase):
    def test_labels_and_picture(self):
        self.assertEqual(label_text(TrackLabel(908, (0, 0, 1, 1), "confirmed", "128", "plausible")), "T908  BIB: 128 ✓")
        self.assertEqual(label_text(TrackLabel(860, (0, 0, 1, 1), "confirmed", "057", "unresolved")), "T860  BIB: 057 ?")
        self.assertEqual(label_text(TrackLabel(12, (0, 0, 1, 1), "provisional")), "T12 (vorl.)  BIB: —")
        picture = render(np.zeros((720, 1280, 3), np.uint8),
                         [TrackLabel(1, (100, 100, 300, 600), "confirmed", "7", "plausible", [(150, 200, 200, 240)])],
                         "cam t=1.0", 961)
        self.assertEqual(picture.shape[1], 961)
        self.assertEqual(picture.shape[0] % 2, 0)


class TestApi(unittest.TestCase):
    def test_bib_view_excludes_tracks_without_numbers_and_filters_status(self):
        state = LiveState("cam", Aggregation(), None, EventLog(epoch="e"))
        state.start_run("r1", 1280, 720, 25.0)
        state.observe("r1", 1.0, [observation(i, 1.0, (0, 0, 50, 150)) for i in (1, 2, 3)], edge=1.1)
        for i, status in ((2, "unresolved"), (3, "plausible")):
            state.tracks[("r1", i)].bib = {"leader": str(i), "status": status}
        api = LiveApi(state, lambda: {})
        self.assertEqual([r["track_id"] for r in api.handle("/api/v1/bibs", {})["tracks"]], [3])
        self.assertEqual([r["track_id"] for r in api.handle("/api/v1/bibs", {"bib": ["read"]})["tracks"]], [2, 3])
        self.assertEqual(len(api.handle("/api/v1/tracks", {})["tracks"]), 3)
        with self.assertRaises(ApiError):
            api.handle("/api/v1/bibs", {"bib": ["absent"]})

    def test_routes_and_errors(self):
        state = LiveState("cam", Aggregation(), None, EventLog(epoch="e"))
        state.start_run("r1", 1280, 720, 25.0)
        state.observe("r1", 1.0, [observation(4, 1.0, (0, 0, 50, 150))], edge=1.1)
        api = LiveApi(state, lambda: {"source": {"id": "cam"}})
        self.assertEqual(api.handle("/api/v1/status", {})["api_version"], "1")
        self.assertEqual(api.handle("/api/v1/sources", {})["sources"][0]["id"], "cam")
        self.assertEqual([t["track_id"] for t in api.handle("/api/v1/tracks", {"state": ["active"]})["tracks"]], [4])
        self.assertEqual(api.handle("/api/v1/tracks/4", {})["track_id"], 4)
        self.assertEqual(len(api.handle("/api/v1/events", {"since": ["e:1"]})["events"]), 1)
        self.assertEqual(api.handle("/api/v1/lookup", {"media_time": ["1.0"]})["tracks"][0]["track_id"], 4)
        for path, query, status in (("/api/v1/tracks/99", {}, 404), ("/api/v1/tracks/x", {}, 400),
                                    ("/api/v1/lookup", {}, 400), ("/api/v2/status", {}, 404),
                                    ("/api/v1/tracks", {"state": ["gone"]}, 400)):
            with self.subTest(path=path), self.assertRaises(ApiError) as caught:
                api.handle(path, query)
            self.assertEqual(caught.exception.status, status)


class FakeDetector:
    """One person walking towards the camera."""

    def detect_batch(self, images):
        return [[Detection(np.array(self.box, np.float32), 0.95)] for _ in images]

    box = (600, 200, 680, 420)


class FakeReader:
    producer = PRODUCER

    def __init__(self):
        self.calls = 0

    def extract(self, queries):
        self.calls += 1
        out = []
        for q in queries:
            x1, y1, x2, y2 = q.person_bbox
            cx, cy = (x1 + x2) / 2, y1 + (y2 - y1) * 0.4
            region = (cx - 10, cy - 8, cx + 10, cy + 8)
            out.append(BibAttempt(q.frame, q.track_id, q.person_bbox, q.crop_bbox, PRODUCER,
                                  (BibEvidence(region, None, "text", (TextHypothesis("321", 0.95),)),)))
        return out


class FakeSource:
    """Puts synthetic frames into the slot like the RTSP reader thread does."""

    def __init__(self, detector, frames=40, dt=0.1):
        self.detector, self.frames, self.dt = detector, frames, dt

    def start(self, info):
        context = SourceContext("cam", "run-test")
        slot = LatestFrame()

        def pump():
            for i in range(self.frames):
                y = 200 + i * 6                                   # moving: new base moments
                self.detector.box = (600, y, 680, y + 220 + i * 2)
                slot.put(Frame(i, 100.0 + i * self.dt, np.zeros((info.height, info.width, 3), np.uint8),
                               context=context, timestamp_origin="source_pts"), time.time())
                time.sleep(0.03)
            slot.close("end of stream")

        thread = threading.Thread(target=pump, daemon=True)
        thread.start()
        return context, slot, thread


class TestLiveService(unittest.TestCase):
    def test_ticker_recovers_after_exception(self):
        from unittest.mock import Mock
        from .live import LiveService

        config = parse({"source": {"id": "cam", "url": "rtsp://127.0.0.1:8554/cam"},
                        "api": {"enabled": False}})
        service = LiveService(config, detector=FakeDetector(), tracker_factory=lambda: None)
        service.run_id = "r1"
        service.stop = Mock()
        service.stop.wait.side_effect = [False, False, True]
        row = {"live_edge": 1, "analysis": {"fps": 2}, "source": {"fps_received": 25},
               "tracks": {"active": 0, "unresolved": 0}}
        service.telemetry_row = Mock(side_effect=[RuntimeError("test failure"), row])
        with self.assertLogs("racevision.live", level="ERROR") as captured:
            service._ticker()
        self.assertIn("telemetry tick failed", captured.output[0])
        self.assertEqual(list(service.state.telemetry), [row])
        self.assertTrue(service.state.lock.acquire(blocking=False))
        service.state.lock.release()

    def test_one_run_end_to_end_without_models(self):
        from .live import LiveService
        from .tracking import ByteTrackConfig, ByteTracker

        with tempfile.TemporaryDirectory() as tmp:
            config = parse({"source": {"id": "cam", "url": "rtsp://127.0.0.1:8554/cam"},
                            "storage": {"dir": tmp}, "api": {"enabled": False}})
            detector, reader = FakeDetector(), FakeReader()
            service = LiveService(config, detector=detector,
                                  tracker_factory=lambda: ByteTracker(ByteTrackConfig(low_thresh=0.25)),
                                  extractor=reader, source=FakeSource(detector))
            reason = service.run_once(VideoInfo("fake", 1280, 720, 10.0, 0.0))
            self.assertEqual(reason, "end of stream")
            events = service.state.events.since(None)["events"]
            types = [e["type"] for e in events]
            for expected in ("run_started", "track_started", "bib_reading", "bib_plausible", "track_ended",
                             "run_ended"):
                self.assertIn(expected, types)
            self.assertEqual(types[0], "run_started")
            self.assertEqual(types[-1], "run_ended")
            self.assertEqual([e["sequence"] for e in events], list(range(1, len(events) + 1)))
            plausible = next(e for e in events if e["type"] == "bib_plausible")
            self.assertEqual(plausible["bib"], "321")
            self.assertGreaterEqual(plausible["known_at"], plausible["media_time"])
            run_dir = Path(tmp) / "runs" / "run-test"
            written = {p.name: p.read_text().splitlines() for p in run_dir.iterdir()}
            self.assertEqual(len(written["events.jsonl"]), len(events))
            jobs = [line for line in written["jobs.jsonl"]]
            self.assertTrue(jobs)                                     # every job ends with an outcome
            self.assertTrue(all('"outcome": ' in line and '"outcome": null' not in line for line in jobs))
            self.assertTrue(written["tracks.jsonl"])
            final = [json.loads(line) for line in written["tracks_final.jsonl"]]
            self.assertEqual(final[0]["bib"]["leader"], "321")              # final state, after late evidence
            row = service.telemetry_row()
            self.assertIn("deadline_margin_s", row["jobs"])
            self.assertGreaterEqual(row["jobs"]["age_at_start_s"], 0.0)      # age of evaluated moments at their turn
            # Live scheduling: most promising first, bounded per track, nothing older than the slowest consumer.
            scheduler = service.flow.scheduler
            self.assertEqual((scheduler.order, scheduler.per_track, scheduler.stale_after), ("promise", 2, 60.0))

    def test_no_consumer_delay_keeps_the_scheduler_default(self):
        from .live import LiveService

        with tempfile.TemporaryDirectory() as tmp:
            config = parse({"source": {"id": "cam", "url": "rtsp://127.0.0.1:8554/cam"},
                            "telemetry": {"consumer_delays_s": []}, "storage": {"dir": tmp}, "api": {"enabled": False}})
            detector = FakeDetector()
            service = LiveService(config, detector=detector, tracker_factory=lambda: None,
                                  extractor=FakeReader(), source=FakeSource(detector))
            from .tracking import ByteTrackConfig, ByteTracker

            service.tracker_factory = lambda: ByteTracker(ByteTrackConfig(low_thresh=0.25))
            self.assertEqual(service.run_once(VideoInfo("fake", 1280, 720, 10.0, 0.0)), "end of stream")
            self.assertEqual(service.flow.scheduler.stale_after, Scheduler().stale_after)

    def test_status_shows_the_resolved_monitoring_url(self):
        from .live import LiveService

        for monitoring, url, derived in (
                ({"enabled": True}, "rtsp://u:***@127.0.0.1:8554/finish-racevision", True),
                ({"enabled": True, "publish_url": "rtsp://10.0.0.30:8554/mon"}, "rtsp://10.0.0.30:8554/mon", False),
                ({}, None, True)):
            config = parse({"source": {"id": "cam", "url": "rtsp://u:pw@127.0.0.1:8554/finish-live"},
                            "monitoring": monitoring, "api": {"enabled": False}})
            status = LiveService(config, detector=FakeDetector(), tracker_factory=lambda: None,
                                 extractor=None, source=None).status()["monitoring"]
            self.assertEqual((status["publish_url"], status["publish_url_derived"]), (url, derived))


class TestSourceRetryLogging(unittest.TestCase):
    def serve_script(self, probes, run_reasons=()):
        from unittest.mock import Mock, patch
        from .live import LiveService
        from .video import VideoError

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        config = parse({"source": {"id": "cam", "url": "rtsp://user:secret@localhost/cam"},
                        "storage": {"dir": tmp.name}, "api": {"enabled": False},
                        "bib": {"extractor": "none"}, "monitoring": {"enabled": False}})
        service = LiveService(config, detector=FakeDetector(), tracker_factory=lambda: None)
        clock = [0.0]
        waits, states = [], []
        remaining = iter(probes)

        def probe():
            result = next(remaining, None)
            if result is None:
                service.stop.set()
                raise VideoError("final failure")
            if isinstance(result, str):
                raise VideoError(result)
            return result

        def wait(delay):
            if not service.stop.is_set():
                waits.append(delay)
                states.append(dict(service.state.source_status))
                clock[0] += delay

        service.source.probe = Mock(side_effect=probe)
        reasons = iter(run_reasons)

        def run_once(info):
            reason = next(reasons)
            if reason == "stopped":
                service.stop.set()
            return reason

        service.run_once = Mock(side_effect=run_once)
        with patch("racevision.live.threading.Thread"), \
             patch("racevision.live.time.monotonic", side_effect=lambda: clock[0]), \
             patch.object(service.stop, "wait", side_effect=wait), \
             self.assertLogs("racevision.live", level="DEBUG") as logs:
            self.assertEqual(service.serve(), 0)
        self.assertNotIn("secret", "\n".join(logs.output))
        return waits, states, logs.records

    def test_long_outage_throttles_warnings_and_keeps_retries_and_status_current(self):
        failures = [f"failure {i}" for i in range(28)]
        waits, states, records = self.serve_script(failures)
        self.assertEqual(waits, [1, 2, 4, 8, 16] + [30] * 23)
        for state, error in zip(states, failures):
            self.assertFalse(state["connected"])
            self.assertEqual(state["state"], "unreachable")
            self.assertEqual(state["error"], error)
        warnings = [r.getMessage() for r in records if r.levelname == "WARNING"]
        self.assertEqual(len(warnings), 7)  # Five early warnings, two reminders.
        self.assertEqual(sum("source still unavailable" in m for m in warnings), 2)
        self.assertTrue(any(r.levelname == "DEBUG" for r in records))

    def test_connection_and_loss_reset_outage_logging(self):
        waits, _, records = self.serve_script(
            ["missing"] * 16 + [object()] + ["missing again"] * 6 + [object()],
            ["end of stream", "decoder: connection closed"])
        self.assertEqual(waits, [1, 2, 4, 8, 16] + [30] * 11 + [1] +
                         [1, 2, 4, 8, 16, 30] + [1])
        messages = [r.getMessage() for r in records]
        self.assertEqual(sum(m.startswith("source connected ") for m in messages), 2)
        self.assertEqual(sum(m.startswith("source lost ") for m in messages), 2)
        self.assertEqual(sum("missing again" in m and r.levelname == "WARNING"
                             for m, r in zip(messages, records)), 5)

    def test_shutdown_does_not_report_source_loss(self):
        _, _, records = self.serve_script([object()], ["stopped"])
        self.assertEqual(sum(r.getMessage().startswith("source connected ") for r in records), 1)
        self.assertFalse(any(r.getMessage().startswith("source lost ") for r in records))

    def test_analysis_failure_is_not_reported_as_source_loss(self):
        _, _, records = self.serve_script([object()], ["analysis error: ValueError: bad frame"])
        self.assertFalse(any(r.getMessage().startswith("source lost ") for r in records))

    def test_probe_errors_mask_credentials_in_logs_and_source_status(self):
        _, states, records = self.serve_script(["cannot read rtsp://user:secret@localhost/cam"])
        self.assertNotIn("secret", str(states))
        self.assertNotIn("secret", str([r.getMessage() for r in records]))


if __name__ == "__main__":
    unittest.main()
