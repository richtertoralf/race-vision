"""Headless status must report actual listeners and routes, never assumed browser URLs."""

import http.client
import json
import runpy
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from . import operator_status as status
from .live_config import parse

ROOT = Path(__file__).resolve().parent.parent
ADDRESSES = [("enp1s0", "10.77.0.108"), ("wg0", "172.16.90.123")]


class TestOperatorStatus(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "VERSION").write_text("0.1.3\n")
        self.config = parse({"source": {"id": "finish", "url": "rtsp://configured/finish-live"},
                             "api": {"listen": "0.0.0.0", "port": 8980}}, str(self.root / "race-vision.yml"))
        self.unit = {"LoadState": "loaded", "ActiveState": "active", "SubState": "running",
                     "UnitFileState": "disabled", "MainPID": "42", "ActiveEnterTimestampMonotonic": "1000000"}
        self.bound = [status.Listener("0.0.0.0", 8980)]
        self.api = {"service": "race-vision", "version": "0.1.3", "profile": "course01",
                    "started_at": "2026-10-23T10:00:00Z", "resources": {"process": {"pid": 42}},
                    "configuration": {"path": self.config.path, "analysis": {"device": "cpu", "max_rate_hz": 7},
                                      "api": {"enabled": True, "listen": "0.0.0.0", "port": 8980},
                                      "bib": {"extractor": "doctr"}},
                    "source": {"url": "rtsp://user:private-password@camera:8554/course-live",
                               "connected": False, "state": "unreachable", "run_id": None,
                               "last_frame_at": None, "reconnects": 3},
                    "pipeline": {"running": True, "extractor": "doctr", "reader": "FastDoctrSpotter"},
                    "monitoring": {"enabled": False}, "telemetry": None,
                    "bib_counts": {"readings": 0, "plausible_tracks": 0}}
        self.unreachable_hosts = set()
        self.missing_monitor = False
        self.review_port = None
        self.expected_review = []

    def http(self, listener, path):
        if listener.probe_host in self.unreachable_hosts:
            return None
        if listener.port == 8980 and self.api:
            code = 404 if self.missing_monitor and path == "/monitor" else 200
            body = json.dumps(self.api).encode() if path == "/api/v1/status" else b"<html>monitor</html>"
            if path.startswith("/api/v1/tracks?"):
                body = json.dumps({"tracks": [{"readings": 5, "bib": {"status": "plausible"}},
                                              {"readings": 1, "bib": {"status": "no_reading"}}]}).encode()
            return {"code": code, "server": "race-vision", "body": body}
        if listener.port == self.review_port:
            return {"code": 404 if path.startswith("/api/v1/") else 200,
                    "server": "race-vision-review/1.0 Python/3.12", "body": b"review"}
        return {"code": 200, "server": "unrelated-web-server", "body": b"other app"}

    def report(self, config_path=None, active_args=None, check="gültiges Schema"):
        config = None if check.startswith(("ungültig", "nicht geprüft")) else self.config
        with patch.object(status, "INSTALL", self.root), \
             patch.object(status, "systemd_status", return_value=self.unit), \
             patch.object(status, "active_arguments", return_value=active_args or []), \
             patch.object(status, "config_file", return_value=(config, check)), \
             patch.object(status, "ipv4_addresses", return_value=(ADDRESSES, None)), \
             patch.object(status, "listeners", return_value=(self.bound, None)), \
             patch.object(status, "review_processes", return_value=self.expected_review), \
             patch.object(status, "http_get", side_effect=self.http), \
             patch.object(status.time, "monotonic", return_value=44641):
            return status.report(config_path)

    def test_waiting_source_is_normal_and_headless_urls_include_lan_and_vpn(self):
        output, code = self.report()
        self.assertEqual(code, 0)
        self.assertIn("active (running)", output)
        self.assertIn("Autostart: disabled", output)
        self.assertIn("12 h 24 min 0 s", output)
        self.assertIn("WAITING_FOR_SOURCE", output)
        self.assertIn("BIB-Lesungen: 0", output)
        self.assertIn("Neuverbindungen: 3", output)
        self.assertIn("Monitoring-Bild/RTSP: deaktiviert", output)
        self.assertIn("Live-Monitor: aktiv", output)
        for _, address in ADDRESSES:
            self.assertIn(f"http://{address}:8980/monitor", output)
            self.assertIn(f"http://{address}:8980/api/v1/status", output)
        self.assertNotIn("http://127.0.0.1", output)
        self.assertNotIn("private-password", output)
        self.assertNotIn("user:", output)
        self.assertIn("Dashboard: nicht implementiert", output)
        self.assertIn("Review: nicht gestartet", output)
        self.assertNotIn(":8770", output)

    def test_runtime_configuration_wins_over_changed_file(self):
        output, _ = self.report()
        self.assertIn("Profil: course01", output)
        self.assertIn("camera:8554/course-live", output)
        self.assertNotIn("configured/finish-live", output)
        self.assertIn("FastDoctrSpotter", output)
        self.assertIn(self.config.path, output)

    def test_model_start_is_not_reported_as_disabled_bib_reader(self):
        self.api["pipeline"].update(extractor="none", reader=None)
        output, _ = self.report()
        self.assertIn("BIB-Leser: doctr / noch nicht geladen", output)
        self.api["configuration"]["bib"]["extractor"] = "none"
        output, _ = self.report()
        self.assertIn("BIB-Leser: deaktiviert (none)", output)

    def test_older_api_does_not_present_file_settings_as_active_values(self):
        self.api.pop("configuration")
        output, _ = self.report()
        self.assertIn("Gerät: nicht gemeldet", output)
        self.assertNotIn("Gerät: cpu", output)

    def test_active_command_line_configuration_wins_over_explicit_discovery_path(self):
        self.api["configuration"].pop("path")
        output, _ = self.report("/wrong/file.yml", ["python", "-m", "racevision.live", "run", "--config", "/active/file.yml"])
        self.assertIn("Konfiguration: /active/file.yml", output)
        self.assertNotIn("/wrong/file.yml", output)

    def test_stopped_service_has_no_live_urls(self):
        self.unit.update(ActiveState="inactive", SubState="dead", MainPID="0")
        self.api = None
        self.bound = []
        output, code = self.report()
        self.assertEqual(code, 0)
        self.assertIn("inactive (dead)", output)
        self.assertIn("Live-Monitor: nicht gestartet", output)
        self.assertNotIn("http://", output)

    def test_exit_codes_follow_adr_002(self):
        # Laufender Dienst, fehlende Kameraquelle: kein technischer Fehler.
        self.assertEqual(self.report()[1], 0)
        self.unit.update(ActiveState="failed", SubState="failed", MainPID="0")
        self.api = None
        self.assertEqual(self.report()[1], 1)
        self.unit.update(ActiveState="active", SubState="running", MainPID="42")
        self.assertEqual(self.report()[1], 1)                    # aktiv, API aktiviert, keine Antwort
        self.unit.update(LoadState="not-found", ActiveState="inactive", SubState="dead", MainPID="0")
        self.assertEqual(self.report()[1], 1)                    # fehlende Unit
        self.unit.update(LoadState="loaded")
        self.assertEqual(self.report(check="ungültig: unknown key 'x'")[1], 2)

    def test_disabled_api_and_unreadable_configuration_are_not_errors(self):
        self.api = None
        self.config = parse({"source": {"id": "cam", "url": "rtsp://camera/live"}, "api": {"enabled": False}})
        self.assertEqual(self.report()[1], 0)
        output, code = self.report(check="nicht geprüft (Datei nicht lesbar): Permission denied")
        self.assertEqual(code, 0)
        self.assertIn("vollständig: sudo race-vision --status", output)

    def test_header_shows_commit_branch_and_origin(self):
        (self.root / "BUILD").write_text(json.dumps({
            "commit": "906981ad3bab448282ff6e0d0d5c451af472ec5e", "branch": "main", "dirty": True,
            "source": "github main", "installed_at": "2026-10-31T16:00:00+01:00"}))
        output, _ = self.report()
        self.assertIn("  Build: commit 906981a, mit lokalen Änderungen, branch main, "
                      "github main 2026-10-31T16:00:00+01:00", output)
        (self.root / "BUILD").unlink()
        self.assertIn("  Build: keine Buildinformation", self.report()[0])

    def test_active_but_unreachable_and_disabled_api_are_distinct(self):
        self.api = None
        output, _ = self.report()
        self.assertIn("Live-Monitor: nicht erreichbar", output)
        self.config = parse({"source": {"id": "cam", "url": "rtsp://camera/live"},
                             "api": {"enabled": False}})
        output, _ = self.report()
        self.assertIn("Status/API: deaktiviert", output)
        self.assertNotIn("http://", output)

    def test_loopback_bind_never_advertises_lan_urls(self):
        self.bound = [status.Listener("127.0.0.1", 8980)]
        self.config = parse({"source": {"id": "cam", "url": "rtsp://camera/live"},
                             "api": {"listen": "127.0.0.1", "port": 8980}})
        self.api["configuration"]["api"]["listen"] = "127.0.0.1"
        output, _ = self.report()
        self.assertIn("nur Loopback", output)
        self.assertIn("lokal: http://127.0.0.1:8980/monitor", output)
        self.assertNotIn("http://10.77.0.108", output)
        self.assertNotIn("http://172.16.90.123", output)

    def test_specific_bind_only_lists_its_own_verified_address(self):
        listener = status.Listener("10.77.0.108", 9001)
        with patch.object(status, "http_get", return_value={"code": 200}):
            output = "\n".join(status.browser_view("Review", "/annotate", listener, ADDRESSES))
        self.assertIn("http://10.77.0.108:9001/annotate", output)
        self.assertNotIn("172.16.90.123", output)

    def test_bound_but_unreachable_address_is_not_advertised(self):
        self.unreachable_hosts.add("172.16.90.123")
        output, _ = self.report()
        self.assertIn("http://10.77.0.108:8980/monitor", output)
        self.assertNotIn("http://172.16.90.123", output)

    def test_review_custom_port_all_routes_and_independent_lifecycle(self):
        self.review_port = 9081
        self.bound.append(status.Listener("0.0.0.0", 9081))
        self.api = None
        self.unit.update(ActiveState="inactive", SubState="dead", MainPID="0")
        output, _ = self.report()
        for _, path in status.REVIEW_VIEWS:
            self.assertIn(f"http://10.77.0.108:9081{path}", output)
            self.assertIn(f"http://172.16.90.123:9081{path}", output)
        self.assertIn("Live-Monitor: nicht gestartet", output)

    def test_review_process_discovery_does_not_duplicate_verified_listener_urls(self):
        self.review_port = 9081
        self.bound.append(status.Listener("0.0.0.0", 9081))
        self.expected_review = [status.Listener("localhost", 9081)]
        output, _ = self.report()
        self.assertEqual(output.count("http://10.77.0.108:9081/annotate"), 1)
        self.assertNotIn("lokal: http://127.0.0.1:9081", output)

    def test_unrelated_service_on_review_port_is_not_review(self):
        self.bound.append(status.Listener("0.0.0.0", 8770))
        output, _ = self.report()
        self.assertIn("Review: nicht gestartet", output)
        self.assertNotIn(":8770", output)

    def test_unresponsive_review_process_is_not_reported_as_stopped(self):
        self.expected_review = [status.Listener("0.0.0.0", 9081)]
        output, _ = self.report()
        self.assertIn("Review: nicht erreichbar (Review-Prozess gefunden)", output)
        self.assertNotIn(":9081", output)

    def test_missing_route_is_not_claimed_reachable(self):
        self.missing_monitor = True
        output, _ = self.report()
        self.assertIn("Live-Monitor: nicht implementiert (HTTP 404)", output)
        self.assertNotIn(":8980/monitor", output)

    def test_older_api_counts_use_all_retained_tracks_not_only_bib_leaders(self):
        self.api.pop("bib_counts")
        self.api["source"]["run_id"] = "r1"
        self.api["source"]["connected"] = True
        self.api["telemetry"] = {"run_id": "r1", "analysis": {"fps": 2.5, "lag_s": 0.3},
                                  "jobs": {"oldest_pending_s": 4}}
        output, _ = self.report()
        self.assertIn("BIB-Lesungen: 6; plausible Tracks: 1", output)
        self.assertIn("2.5 fps", output)
        self.assertIn("OCR-Rückstand: 4 s", output)

    def test_no_stale_performance_of_disconnected_run(self):
        self.api["telemetry"] = {"run_id": "old", "analysis": {"fps": 12.34, "lag_s": 0}}
        output, _ = self.report()
        self.assertNotIn("12.34 fps", output)

    def test_another_process_is_not_mistaken_for_the_systemd_service(self):
        self.api["resources"]["process"]["pid"] = 123
        output, _ = self.report()
        self.assertIn("Status/API: nicht erreichbar", output)
        self.assertNotIn("http://", output)


class TestStatusDiscovery(unittest.TestCase):
    def test_multiple_interfaces_exclude_down_loopback_containers_and_link_local(self):
        interfaces = []
        for name, address, flags, operstate in (
                ("lo", "127.0.0.1", ["UP", "LOOPBACK"], "UNKNOWN"),
                ("eth0", "10.0.0.2", ["UP"], "UP"), ("wg0", "172.16.1.2", ["UP"], "UNKNOWN"),
                ("eth1", "10.0.1.2", ["UP"], "DOWN"), ("docker0", "172.17.0.1", ["UP"], "UP"),
                ("br-12345", "172.18.0.1", ["UP"], "UP"), ("eth2", "169.254.1.2", ["UP"], "UP")):
            interfaces.append({"ifname": name, "flags": flags, "operstate": operstate,
                               "addr_info": [{"local": address}]})
        with patch.object(status, "command", return_value=json.dumps(interfaces)):
            addresses, problem = status.ipv4_addresses()
        self.assertIsNone(problem)
        self.assertEqual(addresses, [("eth0", "10.0.0.2"), ("wg0", "172.16.1.2")])

    def test_missing_network_metadata_never_invents_an_address(self):
        for output in (None, "invalid", "{}"):
            with patch.object(status, "command", return_value=output):
                addresses, problem = status.ipv4_addresses()
            self.assertEqual(addresses, [])
            self.assertTrue(problem)

    def test_socket_bindings_are_read_from_numeric_listener_output(self):
        data = "LISTEN 0 5 0.0.0.0:8980 0.0.0.0:*\nLISTEN 0 5 127.0.0.1:9001 0.0.0.0:*\nLISTEN 0 5 [::]:9002 [::]:*\n"
        with patch.object(status, "command", return_value=data):
            listeners, problem = status.listeners()
        self.assertIsNone(problem)
        self.assertEqual(listeners, [status.Listener("0.0.0.0", 8980), status.Listener("127.0.0.1", 9001),
                                    status.Listener("::", 9002)])

    def test_ipv6_only_listener_does_not_produce_ipv4_urls(self):
        def http(listener, path):
            return {"code": 200} if listener.probe_host == "::1" else None
        with patch.object(status, "http_get", side_effect=http):
            output = "\n".join(status.browser_view("Review", "/", status.Listener("::", 9001), ADDRESSES))
        self.assertIn("keine geprüfte IPv4-Netzadresse", output)
        self.assertNotIn("http://", output)

    def test_unknown_bind_is_not_mistaken_for_loopback_only_or_wildcard(self):
        with patch.object(status, "http_get", return_value={"code": 200}):
            output = "\n".join(status.browser_view("API", "/api/v1/status", status.Listener("127.0.0.1", 8780),
                                                  ADDRESSES, binding_known=False))
        self.assertIn("Bind-Adresse nicht feststellbar", output)
        self.assertNotIn("nur Loopback", output)
        self.assertNotIn("http://10.77.0.108", output)

    def test_non_http_listener_cannot_crash_status(self):
        with patch.object(status.urllib.request.OpenerDirector, "open", side_effect=http.client.BadStatusLine("SSH banner")):
            self.assertIsNone(status.http_get(status.Listener("127.0.0.1", 22), "/"))

    def test_credentials_are_masked_in_error_urls_too(self):
        output = status.safe_text("failure RTSP://alice:private@[::1]:8554/live?token=token-value&x=2")
        self.assertNotIn("alice", output)
        self.assertNotIn("private", output)
        self.assertNotIn("token-value", output)
        self.assertIn("[::1]:8554/live", output)
        self.assertIn("x=2", output)

    def test_config_checks_do_not_claim_permission_failure_is_valid(self):
        with patch.object(status, "load", side_effect=status.ConfigError("Permission denied")):
            config, message = status.config_file("/etc/race-vision/race-vision.yml")
        self.assertIsNone(config)
        self.assertIn("nicht geprüft", message)

    def test_cli_dispatch_uses_existing_venv_and_forwards_only_status_arguments(self):
        wrapper = runpy.run_path(str(ROOT / "race-vision"))
        class Executed(Exception):
            pass
        for spelling in ("--status", "status"):
            with patch("os.execve", side_effect=Executed) as execute:
                with self.assertRaises(Executed):
                    wrapper["main"]([spelling, "--config", "/example/config.yml"])
            args = execute.call_args.args[1]
            self.assertEqual(execute.call_args.args[0], str(ROOT / ".venv/bin/python"))
            self.assertEqual(args[1:], ["-m", "racevision.operator_status", "--config", "/example/config.yml"])

    def test_review_command_line_supplies_custom_bind_and_port(self):
        with tempfile.TemporaryDirectory() as directory:
            proc = Path(directory)
            (proc / "123").mkdir()
            (proc / "123/cmdline").write_bytes(b"\0".join([
                b"python3", b"/home/tori/race-vision/review/server.py", b"--port", b"9081",
                b"--host", b"127.0.0.1", b""]))
            self.assertEqual(status.review_processes(proc), [status.Listener("127.0.0.1", 9081)])


class TestStatusHttp(unittest.TestCase):
    def test_real_http_source_waiting_and_loopback_discovery(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = json.dumps({"service": "race-vision", "version": "0.1.3", "source": {"connected": False}}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            listener = status.Listener("127.0.0.1", server.server_port)
            kind, found, data = status.identify(listener)
            self.assertEqual((kind, found), ("live", listener))
            self.assertFalse(data["source"]["connected"])
            output = "\n".join(status.browser_view("API", "/api/v1/status", listener, ADDRESSES))
            self.assertIn("nur Loopback", output)
            self.assertIn(f"http://127.0.0.1:{server.server_port}/api/v1/status", output)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
