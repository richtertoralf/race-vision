"""Real RTSP recovery with an isolated MediaMTX; no models or installed services.

Run explicitly: .venv/bin/python -B -m unittest racevision.test_rtsp_reconnect
Requires ffmpeg, ffprobe and mediamtx >= 1.21.2 on PATH. Takes one to two minutes.
"""

import json
import shutil
import signal
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path

from .live import LiveService
from .live_config import parse
from .tracking import ByteTracker


class EmptyDetector:
    def detect_batch(self, images):
        return [[] for _ in images]


@unittest.skipUnless(all(shutil.which(tool) for tool in ("ffmpeg", "ffprobe", "mediamtx")),
                     "ffmpeg, ffprobe and mediamtx required")
class TestRtspReconnect(unittest.TestCase):
    @staticmethod
    def free_port():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]

    def wait_for(self, predicate, timeout=45):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            result = predicate()
            if result:
                return result
            time.sleep(0.1)
        self.fail("Timed out waiting for RTSP recovery")

    def start_process(self, command):
        process = subprocess.Popen(command, stdout=self.process_log, stderr=subprocess.STDOUT,
                                   cwd=Path(self.process_log.name).parent)
        self.addCleanup(self.stop_process, process)
        return process

    @staticmethod
    def stop_process(process):
        if process.poll() is None:
            process.send_signal(signal.SIGCONT)  # Also clean up a failed stall assertion.
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)

    def snapshot(self):
        with urllib.request.urlopen(self.status_url, timeout=2) as response:
            return json.load(response)

    def test_late_publisher_disconnect_stall_and_server_restart(self):
        root = Path(__file__).resolve().parent.parent
        (root / "debug").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root / "debug") as directory:
            directory = Path(directory)
            with (directory / "processes.log").open("w") as self.process_log:
                rtsp_port = self.free_port()
                config_file = directory / "mediamtx.yml"
                config_file.write_text(
                    f"logLevel: warn\nrtspAddress: 127.0.0.1:{rtsp_port}\n"
                    "rtspTransports: [tcp]\nrtmp: no\nhls: no\nwebrtc: no\nsrt: no\nmoq: no\n"
                    "paths:\n  course-live:\n    source: publisher\n")

                def start_server():
                    server = self.start_process(["mediamtx", str(config_file)])

                    def ready():
                        self.assertIsNone(server.poll(), (directory / "processes.log").read_text())
                        try:
                            with socket.create_connection(("127.0.0.1", rtsp_port), timeout=0.2):
                                return True
                        except OSError:
                            return False

                    self.wait_for(ready, timeout=5)
                    return server

                url = f"rtsp://127.0.0.1:{rtsp_port}/course-live"

                def publish():
                    return self.start_process([
                        "ffmpeg", "-v", "error", "-nostdin", "-re", "-f", "lavfi", "-i",
                        "testsrc2=size=64x64:rate=10", "-c:v", "libx264", "-threads", "1",
                        "-preset", "ultrafast", "-tune", "zerolatency", "-g", "10",
                        "-f", "rtsp", "-rtsp_transport", "tcp", url])

                server = start_server()
                api_port = self.free_port()
                config = parse({"source": {"id": "course", "url": url},
                                "storage": {"dir": str(directory / "runs")},
                                "api": {"listen": "127.0.0.1", "port": api_port},
                                "bib": {"extractor": "none"}})
                service = LiveService(config, detector=EmptyDetector(), tracker_factory=ByteTracker)
                self.status_url = f"http://127.0.0.1:{api_port}/api/v1/status"
                results, errors = [], []

                def serve():
                    try:
                        results.append(service.serve())
                    except Exception as exc:
                        errors.append(exc)

                thread = threading.Thread(target=serve, daemon=True)
                thread.start()

                def stop_service():
                    service.stop.set()
                    thread.join(timeout=20)
                    self.assertFalse(thread.is_alive(), "LiveService failed to stop")

                self.addCleanup(stop_service)

                def unavailable():
                    self.assertTrue(thread.is_alive(), str(errors))
                    with service.state.lock:
                        if service.state.source_status["state"] != "unreachable":
                            return False
                    status = self.snapshot()
                    self.assertTrue(status["pipeline"]["running"])
                    self.assertFalse(status["source"]["connected"])
                    self.assertTrue(status["source"]["error"])
                    return status

                def analysed_after(previous_run=None):
                    status = self.snapshot()
                    source = status["source"]
                    if (source["connected"] and source["run_id"] != previous_run
                            and status["pipeline"]["analysis_frames"] >= 2):
                        self.assertIsNone(source["error"])
                        return source["run_id"]
                    return None

                try:
                    initial = self.wait_for(unavailable)
                    self.assertIsNone(initial["source"]["run_id"])
                    self.assertEqual(initial["pipeline"]["analysis_frames"], 0)
                    publisher = publish()
                    first = self.wait_for(analysed_after)
                    self.stop_process(publisher)
                    self.wait_for(unavailable)
                    publisher = publish()
                    second = self.wait_for(lambda: analysed_after(first))

                    # Open TCP connections with no traffic: exercise the real decoder timeout.
                    server.send_signal(signal.SIGSTOP)
                    self.wait_for(unavailable)
                    server.send_signal(signal.SIGCONT)
                    # MediaMTX can expire the publishing session during the outage as well.
                    self.stop_process(publisher)
                    publisher = publish()
                    third = self.wait_for(lambda: analysed_after(second))

                    self.stop_process(publisher)
                    self.stop_process(server)
                    self.wait_for(unavailable)
                    server = start_server()
                    publish()
                    fourth = self.wait_for(lambda: analysed_after(third))
                    self.assertEqual(len({first, second, third, fourth}), 4)
                    final = self.snapshot()
                    self.assertEqual(final["events"]["epoch"], initial["events"]["epoch"])
                    self.assertGreaterEqual(final["source"]["reconnects"], 3)
                finally:
                    stop_service()
                self.assertEqual(errors, [])
                self.assertEqual(results, [0])
                events = service.state.events.since(None)["events"]
                self.assertEqual([e["run_id"] for e in events if e["type"] == "run_started"],
                                 [first, second, third, fourth])
                self.assertEqual([e["run_id"] for e in events if e["type"] == "run_ended"],
                                 [first, second, third, fourth])


if __name__ == "__main__":
    unittest.main()
