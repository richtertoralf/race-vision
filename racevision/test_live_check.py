"""`race-vision check` and the start-up guards (docs/INSTALLATION.md#konfiguration-prüfen)."""

import contextlib
import io
import socket
import tempfile
import threading
import unittest
from pathlib import Path

from .live import EXIT_CONFIG, main
from .live_check import _monitoring_summary, device_problem, effective_config, rtsp_options, run_check
from .live_config import parse

ROOT = Path(__file__).resolve().parent.parent


class OneShotServer:
    """A local TCP server that answers one connection with ``reply`` (None: stay silent)."""

    def __init__(self, reply: bytes | None) -> None:
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(1)
        self.port = self.sock.getsockname()[1]
        self.reply = reply
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self) -> None:
        conn, _ = self.sock.accept()
        with conn:
            conn.recv(1024)
            if self.reply is None:
                threading.Event().wait(3)
            else:
                conn.sendall(self.reply)

    def close(self) -> None:
        self.sock.close()


def quiet(fn, *args) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = fn(*args)
    return code, out.getvalue()


def check_quiet(path: str, config_only: bool = True) -> tuple[int, str]:
    return quiet(run_check, path, config_only)


def run_quiet(*argv: str) -> tuple[int, str]:
    return quiet(main, list(argv))


class TestRtspOptions(unittest.TestCase):
    def check(self, reply):
        server = OneShotServer(reply)
        try:
            return rtsp_options(f"rtsp://user:pw@127.0.0.1:{server.port}/path", timeout=1.0)
        finally:
            server.close()

    def test_rtsp_answer_is_ok(self):
        self.assertEqual(self.check(b"RTSP/1.0 200 OK\r\nCSeq: 1\r\n\r\n"), ("rtsp", "200"))
        self.assertEqual(self.check(b"RTSP/1.0 401 Unauthorized\r\nCSeq: 1\r\n\r\n"), ("rtsp", "401"))

    def test_open_port_without_rtsp_is_not_enough(self):
        self.assertEqual(self.check(b"HTTP/1.1 400 Bad Request\r\n\r\n")[0], "not_rtsp")
        self.assertEqual(self.check(None)[0], "not_rtsp")            # accepts, never answers

    def test_closed_port_is_unreachable(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.assertEqual(rtsp_options(f"rtsp://127.0.0.1:{port}/x", timeout=1.0)[0], "unreachable")


class TestDeviceAndConfigView(unittest.TestCase):
    def test_cuda_on_a_cpu_build_is_a_clear_problem(self):
        import torch

        self.assertIsNone(device_problem("cpu"))
        if torch.cuda.is_available():
            self.skipTest("CUDA available on this machine")
        self.assertIn("CUDA is not available", device_problem("cuda"))

    def test_effective_config_has_defaults_and_masks_secrets(self):
        view = effective_config(parse({"source": {"id": "cam", "url": "rtsp://u:geheim@10.0.0.2:8554/cam"},
                                       "monitoring": {"enabled": True,
                                                      "publish_url": "rtsp://p:geheim2@10.0.0.3:8554/m"}}))
        self.assertEqual(view["analysis"], {"device": "cpu", "threads": 0, "max_rate_hz": 10})
        self.assertEqual(view["source"]["url"], "rtsp://u:***@10.0.0.2:8554/cam")
        self.assertNotIn("geheim", str(view))


class TestMonitoringSummary(unittest.TestCase):
    def test_check_names_the_resolved_target_enabled_or_not(self):
        source = {"id": "cam", "url": "rtsp://u:geheim@127.0.0.1:8554/finish-live"}
        on = _monitoring_summary(parse({"source": source, "monitoring": {"enabled": True}}))
        self.assertEqual(on, "enabled -> rtsp://u:***@127.0.0.1:8554/finish-racevision (auto from source.url), "
                             "10 fps, width 960")
        off = _monitoring_summary(parse({"source": source}))
        self.assertEqual(off, "disabled (enabling publishes to rtsp://u:***@127.0.0.1:8554/finish-racevision "
                              "(auto from source.url))")
        explicit = _monitoring_summary(parse({"source": source, "monitoring": {
            "enabled": True, "publish_url": "rtsp://10.0.0.30:8554/mon", "fps": 5, "width": 640}}))
        self.assertEqual(explicit, "enabled -> rtsp://10.0.0.30:8554/mon, 5 fps, width 640")


class TestCheckCommand(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text: str) -> str:
        path = self.dir / "race-vision.yml"
        path.write_text(text)
        return str(path)

    def test_valid_file_shows_effective_config_and_passes(self):
        # This success fixture must also be writable by an installed service account.
        self.dir.chmod(0o777)
        path = self.write(f"source:\n  id: cam\n  url: rtsp://u:geheim@127.0.0.1:8554/cam\n"
                          f"bib:\n  extractor: none\nstorage:\n  dir: {self.dir}\n")
        code, out = check_quiet(path)
        self.assertEqual(code, 0, out)
        self.assertIn("Effective configuration", out)
        self.assertIn("max_rate_hz: 10", out)                     # default applied
        self.assertIn("rtsp://u:***@127.0.0.1:8554/cam", out)
        self.assertNotIn("geheim", out)
        self.assertIn("Configuration is valid.", out)
        self.assertIn("Network checks           SKIP", out)

    def test_errors_name_the_key_and_leave_the_service_alone(self):
        for text, key in (("source:\n  id: cam\n  url: rtsp://h/x\n   bad: 1\n", "ERROR configuration syntax:"),
                          ("source:\n  id: cam\n  url: rtsp://h/x\nanalysis:\n  devcie: cpu\n", "ERROR analysis:"),
                          ("source:\n  id: cam\n  url: rtsp://h/x\nanalysis:\n  device: gpu\n",
                           "ERROR analysis.device:")):
            with self.subTest(key=key):
                code, out = check_quiet(self.write(text))
                self.assertEqual(code, 1)
                self.assertIn("Configuration check FAILED", out)
                self.assertIn(key, out)
                self.assertIn("Service was not changed.", out)

    def test_missing_file(self):
        code, out = check_quiet(str(self.dir / "missing.yml"))
        self.assertEqual(code, 1)
        self.assertIn("ERROR configuration file:", out)


class TestStartupExitCodes(unittest.TestCase):
    """An invalid configuration exits with EXIT_CONFIG, which the unit does not restart."""

    def test_invalid_configuration_is_not_retried(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.yml"
            bad.write_text("source:\n  id: cam\n")
            code, out = run_quiet("run", "--config", str(bad))
            self.assertEqual(code, EXIT_CONFIG)
            self.assertIn("configuration error", out)

    def test_cuda_without_cuda_is_a_configuration_error(self):
        import torch

        if torch.cuda.is_available():
            self.skipTest("CUDA available on this machine")
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "cuda.yml"
            cfg.write_text("source:\n  id: cam\n  url: rtsp://127.0.0.1:1/x\nanalysis:\n  device: cuda\n")
            code, out = run_quiet("run", "--config", str(cfg))
            self.assertEqual(code, EXIT_CONFIG)
            self.assertIn("CUDA is not available", out)

    def test_unit_does_not_restart_on_configuration_errors(self):
        unit = (ROOT / "systemd" / "race-vision.service").read_text()
        self.assertIn(f"RestartPreventExitStatus={EXIT_CONFIG}", unit)
        self.assertIn("Restart=on-failure", unit)
        self.assertIn("RestartSec=5", unit)
        # An absent publisher must reach the service's retry loop, without a preflight gate.
        self.assertNotIn("ExecStartPre=", unit)
        self.assertNotIn("mediamtx.service\n", unit.replace("# Kein After=mediamtx.service", ""))


class TestDetectorRevision(unittest.TestCase):
    def test_default_model_is_loaded_at_the_pinned_revision(self):
        import transformers

        from . import detection

        calls = []

        class Stop(Exception):
            pass

        def fake(model_id, **kwargs):
            calls.append((model_id, kwargs.get("revision")))
            raise Stop

        original = transformers.RTDetrV2ForObjectDetection.from_pretrained
        transformers.RTDetrV2ForObjectDetection.from_pretrained = fake
        try:
            for model in (detection.DEFAULT_MODEL, "PekingU/rtdetr_v2_r34vd"):
                with self.assertRaises(Stop):
                    detection.PersonDetector(model_id=model)
        finally:
            transformers.RTDetrV2ForObjectDetection.from_pretrained = original
        self.assertEqual(calls, [(detection.DEFAULT_MODEL, detection.DEFAULT_REVISION),
                                 ("PekingU/rtdetr_v2_r34vd", None)])
        self.assertRegex(detection.DEFAULT_REVISION, r"^[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
