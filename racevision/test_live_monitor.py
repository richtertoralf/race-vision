"""The browser view reuses the live API and the existing monitor renderer."""

import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from io import BytesIO
from pathlib import Path
from dataclasses import replace
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

from .live import LiveService
from .live_api import LiveApi, serve
from .live_config import parse as _parse

# Tests must never touch the installed data directory: every parsed
# configuration without an explicit storage.dir gets a temporary one.
_STORAGE = tempfile.TemporaryDirectory(prefix="race-vision-test-")


def parse(data, *args, **kwargs):
    data = dict(data)
    data.setdefault("storage", {"dir": _STORAGE.name})
    return _parse(data, *args, **kwargs)
from .live_state import TrackView
from .monitor import MonitorPublisher, STATUS_COLORS, TRACK_COLORS, TrackLabel, render
from .video import VideoError

ROOT = Path(__file__).resolve().parent.parent


class TestEffectiveMonitorStatus(unittest.TestCase):
    def test_authentication_query_values_are_masked_in_runtime_urls(self):
        config = parse({"source": {"id": "cam", "url": "rtsp://camera/live?token=private-token&x=2"}})
        output = LiveService(config).status()
        self.assertEqual(output["source"]["url"], "rtsp://camera/live?token=***&x=2")
        self.assertNotIn("private-token", json.dumps(output))

    def test_api_reports_active_configuration_and_scoped_bib_counts(self):
        config = parse({"source": {"id": "cam", "url": "rtsp://user:secret@camera/live"}}, "/etc/example.yml")
        service = LiveService(config, detector=object(), extractor=object())
        service.state.current_run = "r1"
        for run_id in ("r1", "old-run"):
            view = TrackView(run_id, 1, 0, 1, 0, "confirmed", (0, 0, 10, 10))
            view.readings = [object(), object()]
            view.bib = {"status": "plausible"}
            service.state.tracks[(run_id, 1)] = view
        output = service.status()
        self.assertEqual(output["configuration"]["path"], "/etc/example.yml")
        self.assertEqual(output["configuration"]["api"]["port"], 8780)
        self.assertEqual(output["pipeline"]["reader"], "object")
        self.assertEqual(output["bib_counts"]["readings"], 2)
        self.assertEqual(output["bib_counts"]["plausible_tracks"], 1)
        self.assertNotIn("secret", json.dumps(output))

    def test_selected_profile_overrides_yaml_source_and_masks_password(self):
        config = parse({"source": {"id": "finish", "url": "rtsp://wrong-server/finish-live"},
                        "profile": "course01", "profiles": {"course01": {
                            "source_url": "rtsp://camera:private-password@video.local:8554/course-live"}}})
        service = LiveService(config)
        status = service.status()
        self.assertEqual(status["profile"], "course01")
        source = status["source"]
        self.assertEqual((source["server"], source["port"], source["stream"], source["rtsp_transport"]),
                         ("video.local", 8554, "course-live", "tcp"))
        self.assertEqual(source["url"], "rtsp://camera:***@video.local:8554/course-live")
        self.assertNotIn("private-password", json.dumps(status))
        self.assertNotIn("wrong-server", json.dumps(status))
        self.assertIsNone(source["last_connected_at"])

    def test_ipv6_credentials_default_port_and_last_successful_connection(self):
        config = parse({"source": {"id": "course", "url": "rtsp://user:secret@[::1]/course-live",
                                   "rtsp_transport": "udp"}})
        service = LiveService(config)
        self.assertEqual(service.status()["source"]["url"], "rtsp://user:***@[::1]/course-live")
        self.assertEqual(service.status()["source"]["port"], 554)
        with patch("racevision.live_state.time.time", return_value=100):
            service.state.start_run("r1", 320, 180, 10)
        connected_at = service.status()["source"]["last_connected_at"]
        service.state.end_run("r1", "connection closed")
        self.assertEqual(service.status()["source"]["last_connected_at"], connected_at)
        with patch("racevision.live_state.time.time", return_value=200):
            service.state.start_run("r2", 320, 180, 10)
        self.assertNotEqual(service.status()["source"]["last_connected_at"], connected_at)

    def test_resource_ticker_updates_before_first_stream(self):
        service = LiveService(parse({"source": {"id": "course", "url": "rtsp://localhost/course-live"}}))
        service.stop = Mock()
        service.stop.wait.side_effect = [False, True]
        sample = {"sampled_at": time.time(), "host": {"cpu_percent": 12}, "process": {"cpu_percent": 5}}
        service.resource_usage = Mock()
        service.resource_usage.sample.return_value = sample
        service._ticker()
        self.assertIsNone(service.state.current_run)
        self.assertEqual(service.status()["resources"], sample)


class TestLiveMonitor(unittest.TestCase):
    def setUp(self):
        config = parse({"source": {"id": "course", "url": "rtsp://localhost/course-live"},
                        "monitoring": {"enabled": True}, "bib": {"extractor": "none"}})
        self.service = LiveService(config, detector=object())
        self.service.monitor = MonitorPublisher("rtsp://localhost/course-racevision", 10, 320)
        self.server = serve(LiveApi(self.service.state, self.service.status, self.service.monitor_frame),
                            "127.0.0.1", 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def get(self, path):
        return urllib.request.urlopen(self.base + path, timeout=5)

    def test_static_view_and_existing_json_share_the_server(self):
        for path, content in (("/monitor", "text/html"), ("/", "text/html"), ("/testlauf", "text/html"),
                              ("/monitor/capture-logic.js", "text/javascript"),
                              ("/monitor/stage.js", "text/javascript"),
                              ("/monitor/monitor.js", "text/javascript"),
                              ("/monitor/testlauf.js", "text/javascript"),
                              ("/monitor/race-vision.css", "text/css"),
                              ("/monitor/common.js", "text/javascript")):
            with self.subTest(path=path), self.get(path) as response:
                self.assertIn(content, response.headers["Content-Type"])
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                self.assertTrue(response.read())
        with self.get("/api/v1/status") as response:
            status = json.load(response)
        self.assertFalse(status["source"]["connected"])
        self.assertEqual(status["api_version"], "1")
        for path in ("/monitor/../../VERSION", "/monitor/VERSION"):
            with self.assertRaises(urllib.error.HTTPError) as error:
                self.get(path)
            self.assertEqual(error.exception.code, 404)

    def test_gui_has_one_canonical_endpoint(self):
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None
        opener=urllib.request.build_opener(NoRedirect)
        for route in ('/','/monitor/'):
            for method in ('GET','HEAD'):
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    opener.open(urllib.request.Request(self.base+route,method=method))
                self.assertEqual(caught.exception.code,302)
                self.assertEqual(caught.exception.headers['Location'],'/monitor')
                self.assertEqual(caught.exception.read(),b'');caught.exception.close()
        for route in ('/capture', '/capture/', '/capture/capture.js', '/capture/capture.css'):
            for method, status in (('GET', 404), ('HEAD', 405)):
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    opener.open(urllib.request.Request(self.base + route, method=method))
                self.assertEqual(caught.exception.code, status)
                self.assertIsNone(caught.exception.headers.get('Location'))
                caught.exception.close()
        with self.get('/monitor') as response:
            html=response.read().decode()
        self.assertEqual(html.count('<script '),3)
        self.assertLess(html.index('/monitor/common.js'),html.index('/monitor/capture-logic.js'))
        self.assertLess(html.index('/monitor/capture-logic.js'),html.index('/monitor/stage.js'))
        with self.get('/monitor/common.js') as response:
            self.assertIn('function request(',response.read().decode())
        # The test-run comparison is the same page; stage.js loads the page script by route.
        with self.get('/testlauf') as response:
            self.assertEqual(response.read().decode(),html)
        with self.get('/monitor/stage.js') as response:
            stage=response.read().decode()
        self.assertIn('"/monitor/testlauf.js"',stage)
        self.assertIn('"/monitor/monitor.js"',stage)
        with self.assertRaises(urllib.error.HTTPError) as caught:
            opener.open(urllib.request.Request(self.base+'/testlauf/'))
        self.assertEqual(caught.exception.headers['Location'],'/testlauf');caught.exception.close()
        self.assertNotIn('/capture/capture',html)
        for name in ('capture.html','capture.js','capture.css'):
            self.assertFalse((ROOT/'racevision/static'/name).exists())

    def test_no_stale_frame_from_disconnected_or_previous_run(self):
        jpeg = BytesIO()
        Image.new("RGB", (64, 64), "blue").save(jpeg, "JPEG")
        self.service.monitor._snapshot = (jpeg.getvalue(), "r1", 12.5, time.time())

        def unavailable():
            with self.assertRaises(urllib.error.HTTPError) as error:
                self.get("/api/v1/monitor/frame.jpg")
            self.assertEqual(error.exception.code, 503)

        unavailable()
        self.service.state.start_run("r1", 64, 64, 10)
        with self.get("/api/v1/monitor/frame.jpg") as response:
            self.assertEqual(response.headers["Content-Type"], "image/jpeg")
            self.assertEqual(response.headers["X-Race-Vision-Run"], "r1")
            self.assertEqual(response.headers["X-Race-Vision-Media-Time"], "12.5")
            self.assertEqual(response.read(), jpeg.getvalue())
        self.service.state.end_run("r1", "connection closed")
        unavailable()
        self.service.state.start_run("r2", 64, 64, 10)
        unavailable()
        self.service.monitor = None
        unavailable()

    def test_one_renderer_supplies_both_rtsp_picture_and_browser_jpeg(self):
        monitor = self.service.monitor
        thread = threading.Thread(target=monitor._render_loop, daemon=True)
        monitor._threads = [thread]
        thread.start()
        self.addCleanup(monitor.stop)
        monitor.offer(np.zeros((180, 320, 3), dtype=np.uint8),
                      [TrackLabel(4, (30, 40, 180, 160), "confirmed", "507", "plausible")],
                      "course", "r1", 12.5)
        with monitor._cond:
            self.assertTrue(monitor._cond.wait_for(lambda: monitor._snapshot is not None, timeout=5))
        data, run_id, media_time, wall = monitor.snapshot()
        self.assertEqual((run_id, media_time), ("r1", 12.5))
        self.assertLess(abs(wall - time.time()), 5)
        self.assertEqual(Image.open(BytesIO(data)).size, (320, 180))
        self.assertEqual(monitor._picture.shape, (180, 320, 3))
        self.assertEqual((monitor.offered, monitor.rendered), (1, 1))

    def test_tracking_color_and_bib_color_are_independent(self):
        image = np.zeros((180, 320, 3), dtype=np.uint8)
        for lifecycle, track_color in TRACK_COLORS.items():
            for bib_status, bib_color in STATUS_COLORS.items():
                with self.subTest(lifecycle=lifecycle, bib_status=bib_status):
                    label = TrackLabel(4, (30, 40, 180, 160), lifecycle, "507", bib_status)
                    picture = render(image, [label], "", 320)
                    self.assertEqual(tuple(picture[100, 30]), track_color)
                    self.assertTrue(np.any(np.all(picture == bib_color, axis=2)))

    def test_monitor_is_reachable_while_models_load_without_any_stream(self):
        with tempfile.TemporaryDirectory() as directory:
            config = parse({"source": {"id": "course", "url": "rtsp://localhost/course-live"},
                            "storage": {"dir": directory}, "api": {"listen": "127.0.0.1"},
                            "bib": {"extractor": "none"}})
            config = replace(config, api=replace(config.api, port=0))
            service = LiveService(config)
            entered, release = threading.Event(), threading.Event()
            results, errors = [], []

            def load(*args):
                entered.set()
                if not release.wait(timeout=10):
                    raise TimeoutError("test did not release model loading")
                return object(), lambda: None

            def unavailable():
                service.stop.set()
                raise VideoError("no publisher")

            service.source.probe = Mock(side_effect=unavailable)

            def run():
                try:
                    results.append(service.serve())
                except Exception as exc:
                    errors.append(exc)

            with patch("racevision.live.default_tracking", side_effect=load):
                thread = threading.Thread(target=run, daemon=True)
                thread.start()
                try:
                    self.assertTrue(entered.wait(timeout=5), str(errors))
                    base = f"http://127.0.0.1:{service.api_server.server_port}"
                    with urllib.request.urlopen(base + "/monitor", timeout=2) as response:
                        self.assertIn("Erfassungssteuerung", response.read().decode())
                    with urllib.request.urlopen(base + "/api/v1/status", timeout=2) as response:
                        status = json.load(response)
                    self.assertEqual(status["source"]["state"], "starting")
                    self.assertFalse(status["source"]["connected"])
                    self.assertIsNone(status["source"]["last_connected_at"])
                    self.assertIn("resources", status)
                    service.source.probe.assert_not_called()
                finally:
                    release.set()
                    service.stop.set()
                    thread.join(timeout=10)
            self.assertFalse(thread.is_alive())
            self.assertEqual(errors, [])
            self.assertEqual(results, [0])

    def test_model_failure_closes_the_early_started_api(self):
        with tempfile.TemporaryDirectory() as directory:
            config = replace(self.service.config, storage=replace(self.service.config.storage, dir=directory),
                             monitoring=replace(self.service.config.monitoring, enabled=False),
                             api=replace(self.service.config.api, port=0, listen="127.0.0.1"))
            service = LiveService(config)
            with patch("racevision.live.default_tracking", side_effect=RuntimeError("model unavailable")):
                with self.assertRaisesRegex(RuntimeError, "model unavailable"):
                    service.serve()
            self.assertTrue(service.stop.is_set())
            self.assertEqual(service.api_server.fileno(), -1)

    @unittest.skipUnless(os.environ.get("PLAYWRIGHT_MODULE") and shutil.which("node"),
                         "set PLAYWRIGHT_MODULE to an existing Playwright installation")
    def test_browser_waiting_history_corrections_and_recovery(self):
        picture = np.full((180, 320, 3), 80, dtype=np.uint8)  # Raw video; overlays are drawn only by the GUI.
        encoded = BytesIO()
        Image.fromarray(picture).save(encoded, "JPEG")
        self.service.state.start_run("r1", 320, 180, 10)
        self.service.monitor._snapshot = (encoded.getvalue(), "r1", 1.5, time.time())
        result = subprocess.run(["node", str(ROOT / "review/test_live_monitor.cjs"), self.base],
                                capture_output=True, text=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
