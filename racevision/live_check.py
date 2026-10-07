"""`race-vision check`: the operator's configuration test, in the spirit of `nginx -t`.

docs/INSTALLATION.md#konfiguration-prüfen. Reads race-vision.yml, shows the
effective configuration (defaults applied, secrets masked) and checks it:
syntax, schema, model device, extractor, scene, file permissions for the
service account, and -- unless ``--config-only`` -- the network endpoints
(RTSP source, MediaMTX, monitoring target, own API).

It never changes, starts or restarts the service. Exit code 0 when the
configuration is usable (warnings allowed), 1 when something fails.
"""

from __future__ import annotations

import dataclasses
import grp
import json
import os
import pwd
import re
import shutil
import socket
import ssl
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import yaml

from .live_config import AUTO, ConfigError, LiveConfig, api_status_url, monitoring_url, parse, redact

SERVICE_USER = "racevision"
MIN_MEDIAMTX_VERSION = (1, 21, 0)          # same minimum as live-production-engine and mediamtx-monitor
SECRET_KEYS = re.compile(r"pass|secret|token|key", re.IGNORECASE)
RTSP_STATUS = re.compile(r"^RTSP/1\.0 (\d{3})")


# -- single checks (also used by `race-vision run` and the tests) -------------------

def device_problem(device: str) -> str | None:
    """Why the configured analysis device cannot be used, or None."""
    if device != "cuda":
        return None
    try:
        import torch
    except ImportError as exc:                                  # pragma: no cover - broken install
        return f"cuda requested, but torch cannot be imported ({exc})"
    if torch.cuda.is_available():
        return None
    if torch.version.cuda is None:
        return (f"cuda requested, but CUDA is not available: the installed torch {torch.__version__} is a "
                f"CPU build (the installer installs CPU torch). Use analysis.device: cpu.")
    return (f"cuda requested, but CUDA is not available: torch {torch.__version__} (CUDA {torch.version.cuda}) "
            f"finds no usable GPU or driver.")


def rtsp_options(url: str, timeout: float = 5.0) -> tuple[str, str]:
    """An RTSP OPTIONS request: ("rtsp", status) / ("not_rtsp", why) / ("unreachable", why).

    Only the protocol handshake -- no media, no inference. A reachable TCP
    port is not enough: some networks accept any TCP connection.
    """
    parts = urlsplit(url)
    host = parts.hostname or ""
    port = parts.port or (322 if parts.scheme == "rtsps" else 554)
    target = urlunsplit((parts.scheme, f"{host}:{port}" if ":" not in host else f"[{host}]:{port}",
                         parts.path or "/", "", ""))
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
    except OSError as exc:
        return "unreachable", f"{host}:{port}: {exc.strerror or exc}"
    try:
        sock.settimeout(timeout)
        if parts.scheme == "rtsps":
            # Like ffmpeg's RTSPS default: TLS without certificate verification.
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
            sock = context.wrap_socket(sock, server_hostname=host)
        sock.sendall(f"OPTIONS {target} RTSP/1.0\r\nCSeq: 1\r\nUser-Agent: race-vision-check\r\n\r\n".encode())
        answer = sock.recv(1024).decode("latin-1")
    except (OSError, ssl.SSLError) as exc:
        return "not_rtsp", f"{host}:{port} accepts connections but gives no RTSP answer ({exc.__class__.__name__})"
    finally:
        sock.close()
    match = RTSP_STATUS.match(answer)
    if not match:
        first = answer.splitlines()[0][:60] if answer else "empty answer"
        return "not_rtsp", f"{host}:{port} is not an RTSP server ({first!r})"
    return "rtsp", match.group(1)


def mediamtx_api_version(api: str, timeout: float = 5.0) -> str:
    with urllib.request.urlopen(api.rstrip("/") + "/v3/info", timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8")).get("version", "")


def version_tuple(text: str):
    digits = text.strip().lstrip("v").split("-")[0].split(".")
    try:
        return tuple(int(d) for d in digits[:3])
    except ValueError:
        return None


def _service_account():
    try:
        return pwd.getpwnam(SERVICE_USER)
    except KeyError:
        return None


def can_access(path: Path, write: bool, account=None) -> bool:
    """Permission of ``account`` (a pwd entry) on ``path``; the current user when None."""
    if account is None:
        return os.access(path, os.W_OK if write else os.R_OK)
    if account.pw_uid == 0:
        return True
    st = path.stat()
    groups = {account.pw_gid} | {g.gr_gid for g in grp.getgrall() if account.pw_name in g.gr_mem}
    if st.st_uid == account.pw_uid:
        bit = 0o200 if write else 0o400
    elif st.st_gid in groups:
        bit = 0o020 if write else 0o040
    else:
        bit = 0o002 if write else 0o004
    return bool(st.st_mode & bit)


def effective_config(config: LiveConfig) -> dict:
    """The configuration with all defaults applied and secrets masked."""
    def clean(key: str, value):
        if isinstance(value, dict):
            return {k: clean(k, v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [clean(key, v) for v in value]
        if isinstance(value, str) and "://" in value:
            return redact(value)
        if isinstance(value, str) and value and SECRET_KEYS.search(key):
            return "***"
        if isinstance(value, float) and value.is_integer():
            return int(value)
        return value

    data = dataclasses.asdict(config)
    data.pop("path", None)
    return {section: clean(section, values) for section, values in data.items()}


def _error_key(message: str) -> tuple[str, str]:
    """'analysis.device: cpu or cuda' -> ('analysis.device', 'cpu or cuda')."""
    match = re.match(r"^([a-z_]+(?:\.[a-z_]+)?): (.*)$", message, re.S)
    return (match.group(1), match.group(2)) if match else ("configuration", message)


# -- the report ----------------------------------------------------------------------

class Report:
    WIDTH = 24

    def __init__(self) -> None:
        self.rows: list[tuple[str, str, str]] = []
        self.errors: list[tuple[str, str]] = []

    def add(self, what: str, level: str, detail: str = "", error_key: str | None = None) -> None:
        self.rows.append((what, level, detail))
        if level == "FAIL":
            self.errors.append((error_key or what, detail))

    def print_rows(self) -> None:
        for what, level, detail in self.rows:
            print(f"  {what:{self.WIDTH}s} {level:5s} {detail}".rstrip())


def run_check(path: str, config_only: bool = False, profile: str | None = None) -> int:
    print("Race Vision configuration check\n")
    print(f"Configuration:\n  {path}\n")
    report = Report()

    def failed() -> int:
        print("Configuration check FAILED\n")
        for key, detail in report.errors:
            print(f"ERROR {key}:\n  {detail}\n")
        print("Service was not changed.")
        return 1

    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        hint = " (run with sudo)" if isinstance(exc, PermissionError) else ""
        report.add("Configuration file", "FAIL", f"{path}: {exc.strerror}{hint}", "configuration file")
        return failed()
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        report.add("Configuration syntax", "FAIL", str(exc).replace("\n", "\n  "), "configuration syntax")
        return failed()
    try:
        config = parse(data, path, profile)
    except ConfigError as exc:
        key, detail = _error_key(str(exc))
        report.add("Configuration schema", "FAIL", detail, key)
        return failed()

    print("Effective configuration (defaults applied, secrets masked):\n")
    dumped = yaml.safe_dump(effective_config(config), sort_keys=False, allow_unicode=True, default_flow_style=False)
    print("\n".join("  " + line for line in dumped.rstrip().splitlines()) + "\n")

    report.add("Configuration syntax", "OK")
    report.add("Configuration schema", "OK")
    report.add("Monitoring", "OK", _monitoring_summary(config))
    _local_checks(config, path, report)
    if config_only:
        report.add("Network checks", "SKIP", "--config-only")
    else:
        _network_checks(config, report)

    print("Checks:")
    report.print_rows()
    print()
    if report.errors:
        return failed()
    warnings = any(level == "WARN" for _, level, _ in report.rows)
    print("Configuration is valid" + (" (with warnings)." if warnings else ".") + "\n")
    print("To apply:\n  sudo systemctl restart race-vision\n")
    print("race-vision check does not change or restart the service.")
    return 0


def _monitoring_summary(config: LiveConfig) -> str:
    """The resolved monitoring target, also when disabled (what enabling it would publish to)."""
    derived = config.monitoring.publish_url.strip() in ("", AUTO)
    try:
        target = redact(monitoring_url(config))
    except ConfigError:
        target = "no target derivable from source.url; set monitoring.publish_url"
    origin = " (auto from source.url)" if derived else ""
    size = f", {config.monitoring.fps:g} fps, width {config.monitoring.width}"
    if config.monitoring.enabled:
        return f"enabled -> {target}{origin}{size}"
    return f"disabled (enabling publishes to {target}{origin})"


def _local_checks(config: LiveConfig, path: str, report: Report) -> None:
    problem = device_problem(config.analysis.device)
    if problem:
        report.add("Model/device", "FAIL", problem, "analysis.device")
    else:
        import torch

        report.add("Model/device", "OK", f"{config.analysis.device}, torch {torch.__version__}"
                   + ("; docTR runs on the CPU" if config.analysis.device == "cuda" else ""))

    if config.bib.extractor == "doctr":
        try:
            import doctr

            report.add("Extractor", "OK", f"doctr {getattr(doctr, '__version__', '?')}")
        except ImportError:
            report.add("Extractor", "FAIL", "doctr is not installed (requirements-ocr.txt); "
                                            "install it or set bib.extractor: none", "bib.extractor")
    else:
        report.add("Extractor", "OK", "none: tracking only, no BIB evidence")

    account = _service_account()
    who = SERVICE_USER if account else "this user (no racevision account: checkout mode)"
    if config.scene.file:
        scene_path = Path(config.scene.file)
        try:
            from .scene import Scene

            scene = Scene.load(scene_path)
            zones = [z.name for z in scene.zones]
            if config.scene.near_zone and config.scene.near_zone not in zones:
                report.add("Scene", "FAIL", f"no zone {config.scene.near_zone!r} in {scene_path} (zones: {zones})",
                           "scene.near_zone")
            elif not can_access(scene_path, False, account):
                report.add("Scene", "FAIL", f"{scene_path} is not readable by {who}", "scene.file")
            else:
                report.add("Scene", "OK", f"{scene_path}: zones {zones}, lines {[l.name for l in scene.lines]}")
        except (OSError, ValueError, KeyError) as exc:
            report.add("Scene", "FAIL", f"{scene_path}: {exc}", "scene.file")
    else:
        report.add("Scene", "OK", "none (no line crossings, no near zone)")

    config_path = Path(path)
    report.add("Configuration file", "OK" if can_access(config_path, False, account) else "FAIL",
               f"readable by {who}" if can_access(config_path, False, account) else f"not readable by {who}",
               "configuration file")
    storage = Path(config.storage.dir)
    if storage.is_dir():
        writable = can_access(storage, True, account)
        report.add("Storage permissions", "OK" if writable else "FAIL",
                   f"{storage} {'writable' if writable else 'not writable'} by {who}", "storage.dir")
    else:
        report.add("Storage permissions", "WARN", f"{storage} does not exist (install.sh creates it)")

    missing = [tool for tool in ("ffmpeg", "ffprobe") if shutil.which(tool) is None]
    report.add("ffmpeg", "FAIL" if missing else "OK",
               f"{', '.join(missing)} not found (apt install ffmpeg)" if missing else shutil.which("ffmpeg"),
               "ffmpeg")


def _network_checks(config: LiveConfig, report: Report) -> None:
    from .stream import StreamSource
    from .video import VideoError

    source_url = redact(config.source.url)
    try:
        info = StreamSource(config.source.url, config.source.id, config.source.rtsp_transport, probe_timeout=10).probe()
        report.add("RTSP source", "OK", f"{source_url}: {info.width}x{info.height}, {info.fps:.2f} fps")
    except VideoError as exc:
        kind, detail = rtsp_options(config.source.url)
        reason = str(exc).strip().splitlines()[-1] if str(exc).strip() else "not readable"
        if kind == "rtsp":
            # The server is there; a camera that is not publishing yet is normal before an event.
            report.add("RTSP source", "WARN", f"{source_url}: server answers, stream not readable now ({reason})")
        else:
            report.add("RTSP source", "FAIL", f"{source_url}: {detail}", "source.url")
    _mediamtx(report, "MediaMTX (source)", config.source.url, config.source.mediamtx_api, "source.mediamtx_api")

    if config.monitoring.enabled:
        publish_url = monitoring_url(config)
        target = redact(publish_url)
        kind, detail = rtsp_options(publish_url)
        if kind == "rtsp":
            note = " (authentication required; the URL credentials are used when publishing)" if detail == "401" else ""
            report.add("Monitoring target", "OK", f"{target}: RTSP server answers ({detail}){note}")
        else:
            report.add("Monitoring target", "FAIL", f"{target}: {detail}", "monitoring.publish_url")
        # A derived target is on the source's server: without an own API, its API answers for both.
        api = config.monitoring.mediamtx_api
        if not api and config.monitoring.publish_url.strip() in ("", AUTO):
            api = config.source.mediamtx_api
        _mediamtx(report, "MediaMTX (monitoring)", publish_url, api, "monitoring.mediamtx_api")
    else:
        report.add("Monitoring target", "OK", "disabled")

    if config.api.enabled:
        url = api_status_url(config)
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                running = json.loads(response.read().decode("utf-8")).get("service") == "race-vision"
            report.add("API", "INFO", f"{url}: " + ("service running" if running else "port used by something else"))
        except (OSError, ValueError):
            report.add("API", "INFO", f"{url}: no answer (service not running)")
    else:
        report.add("API", "INFO", "disabled")


def _mediamtx(report: Report, label: str, url: str, api: str, key: str) -> None:
    minimum = ".".join(map(str, MIN_MEDIAMTX_VERSION))
    if api:
        try:
            version = mediamtx_api_version(api)
        except urllib.error.HTTPError as exc:
            report.add(label, "WARN", f"API {api} refused ({exc.code}); version unknown "
                                      "(the API may be limited to local clients)")
            return
        except (OSError, ValueError) as exc:
            report.add(label, "WARN", f"API {api} not reachable ({getattr(exc, 'reason', exc)}); version unknown")
            return
        parsed = version_tuple(version)
        ok = parsed is not None and parsed >= MIN_MEDIAMTX_VERSION
        report.add(label, "OK" if ok else "FAIL", f"{version} via {api} (minimum {minimum})",
                   None if ok else key)
        return
    host = urlsplit(url).hostname or ""
    local_binary = "/usr/local/bin/mediamtx"
    if host in ("127.0.0.1", "localhost", "::1") and os.access(local_binary, os.X_OK):
        output = subprocess.run([local_binary, "--version"], capture_output=True, text=True).stdout.strip()
        parsed = version_tuple(output)
        ok = parsed is not None and parsed >= MIN_MEDIAMTX_VERSION
        report.add(label, "OK" if ok else "FAIL", f"{output} (local binary; minimum {minimum})",
                   None if ok else "mediamtx")
    else:
        report.add(label, "INFO", f"version not checked: set {key} to check it (minimum {minimum})")
