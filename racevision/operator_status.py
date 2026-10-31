"""Read-only headless operator status: systemd, effective live API and local HTTP listeners.

No model loading, RTSP probes, service mutations or configuration writes.
"""

from __future__ import annotations

import argparse
import http.client
import ipaddress
import json
import os
import re
import shlex
import subprocess
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .live_config import DEFAULT_PATH, ConfigError, load

ROOT = Path(__file__).resolve().parent.parent
INSTALL = Path("/opt/race-vision")
REVIEW_VIEWS = (("Review", "/"), ("BIB-Lauf-Review", "/e2e"),
                ("BIB-Annotation", "/annotate"), ("Holdout-Review", "/holdout-review"))


def command(*args) -> str | None:
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=3)
        return result.stdout if result.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def systemd_status() -> dict:
    fields = ("LoadState", "ActiveState", "SubState", "UnitFileState", "MainPID", "ExecStart",
              "ActiveEnterTimestampMonotonic", "NRestarts")
    output = command("systemctl", "show", "race-vision.service", "--no-pager", "--property=" + ",".join(fields))
    return dict(line.split("=", 1) for line in (output or "").splitlines() if "=" in line)


def ipv4_addresses() -> tuple[list[tuple[str, str]], str | None]:
    output = command("ip", "-j", "-4", "address", "show", "up")
    try:
        interfaces = json.loads(output or "null")
        if not isinstance(interfaces, list):
            raise ValueError
        found = set()
        for interface in interfaces:
            name = interface["ifname"]
            if ("UP" not in interface.get("flags", []) or interface.get("operstate") == "DOWN"
                    or name.startswith(("docker", "br-", "veth", "virbr", "lxcbr", "cni", "flannel"))):
                continue
            for info in interface.get("addr_info", []):
                address = ipaddress.ip_address(info["local"])
                if (address.version == 4 and not (address.is_loopback or address.is_link_local
                        or address.is_multicast or address.is_unspecified)
                        and not set(info.get("flags", [])) & {"tentative", "dadfailed", "deprecated"}):
                    found.add((name, str(address)))
        return sorted(found), None
    except (ValueError, TypeError, KeyError):
        return [], "IPv4-Adressen konnten nicht ermittelt werden; keine Netz-URLs geraten."


@dataclass(frozen=True)
class Listener:
    host: str
    port: int

    @property
    def probe_host(self) -> str:
        return {"0.0.0.0": "127.0.0.1", "*": "127.0.0.1", "::": "::1", "localhost": "127.0.0.1"}.get(self.host, self.host)


def listeners() -> tuple[list[Listener], str | None]:
    output = command("ss", "-H", "-ltn")
    if output is None:
        return [], "Lauschende Ports konnten nicht geprüft werden."
    found = set()
    for line in output.splitlines():
        try:
            endpoint = line.split()[3]
            host, port = endpoint.rsplit(":", 1)
            found.add(Listener(host.strip("[]").split("%")[0], int(port)))
        except (ValueError, IndexError):
            continue
    return sorted(found, key=lambda item: (item.port, item.host)), None


def http_get(listener: Listener, path: str) -> dict | None:
    host = listener.probe_host
    authority = f"[{host}]" if ":" in host else host
    url = f"http://{authority}:{listener.port}{path}"
    try:
        # Local discovery must not be sent through an environment HTTP proxy.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url, timeout=0.7) as response:
            return {"code": response.status, "server": response.headers.get("Server", ""),
                    "body": response.read(128 * 1024)}
    except urllib.error.HTTPError as exc:
        return {"code": exc.code, "server": exc.headers.get("Server", ""), "body": b""}
    except (OSError, ValueError, urllib.error.URLError, http.client.HTTPException):
        return None


def identify(listener: Listener):
    response = http_get(listener, "/api/v1/status")
    if response and response["code"] == 200:
        try:
            data = json.loads(response["body"])
            if isinstance(data, dict) and data.get("service") == "race-vision":
                return "live", listener, data
        except (ValueError, UnicodeDecodeError):
            pass
    response = http_get(listener, "/")
    if response and response["code"] == 200 and response["server"].startswith("race-vision-review/"):
        return "review", listener, None
    return None


def active_arguments(unit: dict) -> list[str]:
    """Prefer the running command line; systemd's configured ExecStart is a fallback."""
    pid = unit.get("MainPID", "0")
    if pid.isdigit() and int(pid) > 0:
        try:
            return Path(f"/proc/{pid}/cmdline").read_bytes().decode().strip("\0").split("\0")
        except (OSError, UnicodeDecodeError):
            pass
    match = re.search(r"argv\[\]=(.*?);\s*ignore_errors=", unit.get("ExecStart", ""))
    try:
        return shlex.split(match[1]) if match else []
    except ValueError:
        return []


def argument(args: list[str], name: str, default=None):
    for index, value in enumerate(args):
        if value.startswith(name + "="):
            return value.split("=", 1)[1]
        if value == name and index + 1 < len(args):
            return args[index + 1]
    return default


def review_processes(proc: Path = Path("/proc")) -> list[Listener]:
    """Recognise the separate review command, including its custom host/port."""
    found = set()
    for entry in proc.glob("[0-9]*/cmdline"):
        try:
            args = entry.read_bytes().decode().strip("\0").split("\0")
            if not any(arg == "review/server.py" or arg.endswith("/race-vision/review/server.py") for arg in args):
                continue
            port = int(argument(args, "--port", "8770"))
            if 1 <= port <= 65535:
                found.add(Listener(argument(args, "--host", "0.0.0.0"), port))
        except (OSError, UnicodeDecodeError, ValueError):
            continue
    return sorted(found, key=lambda listener: (listener.port, listener.host))


def config_file(path: str, profile: str | None = None):
    try:
        config = load(path, profile)
        return config, "OK (YAML/Schema; keine Netzwerk-/Modellprüfung)"
    except ConfigError as exc:
        state = "nicht geprüft (Datei nicht lesbar)" if "cannot read" in str(exc) or "Permission denied" in str(exc) else "ungültig"
        return None, f"{state}: {exc}"


def duration(seconds: float) -> str:
    seconds = max(0, int(seconds))
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    return f"{hours} h {minutes} min {seconds} s"


def uptime(unit: dict, status: dict) -> str:
    try:
        if unit.get("ActiveState") == "active" and int(unit.get("ActiveEnterTimestampMonotonic", 0)) > 0:
            return duration(time.monotonic() - int(unit["ActiveEnterTimestampMonotonic"]) / 1_000_000)
        if status.get("started_at"):
            started = datetime.fromisoformat(status["started_at"].replace("Z", "+00:00"))
            return duration((datetime.now(timezone.utc) - started).total_seconds())
    except (ValueError, TypeError):
        pass
    return "—"


def safe_text(text: str) -> str:
    """Mask credentials even in URLs embedded in runtime/configuration errors."""
    def mask(match):
        try:
            parts = urlsplit(match[0])
            authority = parts.netloc.rsplit("@", 1)[-1]
            if "@" in parts.netloc:
                authority = "***:***@" + authority
            query = parts.query
            if query:
                pairs = parse_qsl(query, keep_blank_values=True)
                query = urlencode([(key, "***" if key.lower() in
                                    ("password", "pass", "token", "access_token", "secret", "api_key") else value)
                                   for key, value in pairs])
            return urlunsplit((parts.scheme, authority, parts.path, query, parts.fragment))
        except ValueError:
            return "<invalid masked URL>"
    return re.sub(r"(?:rtsp|rtsps|http|https)://[^\s'\"<>]+", mask, text, flags=re.IGNORECASE)


def browser_view(label: str, path: str, listener: Listener | None, addresses: list[tuple[str, str]],
                 absent: str = "nicht gestartet", binding_known: bool = True) -> list[str]:
    if listener is None:
        return [f"  {label}: {absent}"]
    response = http_get(listener, path)
    if not response or response["code"] != 200:
        state = "nicht implementiert (HTTP 404)" if response and response["code"] == 404 else "nicht erreichbar"
        return [f"  {label}: {state}"]
    host = listener.probe_host
    if not binding_known:
        authority = f"[{host}]" if ":" in host else host
        return [f"  {label}: aktiv lokal; Bind-Adresse nicht feststellbar, keine Netz-URLs behauptet",
                f"    Diagnose: http://{authority}:{listener.port}{path}"]
    try:
        loopback = ipaddress.ip_address(host).is_loopback and listener.host not in ("0.0.0.0", "*", "::")
    except ValueError:
        loopback = False
    if loopback:
        authority = f"[{host}]" if ":" in host else host
        return [f"  {label}: aktiv, nur Loopback; vom entfernten Browser nicht erreichbar",
                f"    lokal: http://{authority}:{listener.port}{path}"]
    candidates = addresses if listener.host in ("0.0.0.0", "*", "::") else [
        (name, address) for name, address in addresses if address == listener.host]
    rows = []
    for name, address in candidates:
        checked = http_get(Listener(address, listener.port), path)
        if checked and checked["code"] == 200:
            rows.append(f"    http://{address}:{listener.port}{path}  [{name}]")
    if rows:
        return [f"  {label}: aktiv", *rows]
    return [f"  {label}: aktiv lokal, keine geprüfte IPv4-Netzadresse verfügbar"]


def report(config_path: str | None = None) -> tuple[str, int]:
    unit = systemd_status()
    args = active_arguments(unit)
    path = argument(args, "--config", config_path or os.environ.get("RACE_VISION_CONFIG", DEFAULT_PATH))
    config, check = config_file(path, argument(args, "--profile"))
    addresses, network_problem = ipv4_addresses()
    bound, listener_problem = listeners()
    expected_review = review_processes()
    # Default/readable-config endpoints are also tried when socket discovery is unavailable.
    candidates = set(bound) | set(expected_review)
    if config and config.api.enabled:
        host = config.api.listen
        try:
            local = ipaddress.ip_address(host).is_loopback or host in {address for _, address in addresses}
        except ValueError:
            local = host == "localhost"
        if local or host in ("0.0.0.0", "*", "::"):
            candidates.add(Listener(host, config.api.port))
    elif config is None:
        candidates.add(Listener("127.0.0.1", 8780))
    with ThreadPoolExecutor(max_workers=8) as pool:
        services = [result for result in pool.map(identify, sorted(candidates, key=lambda item: item.port)) if result]
    live = [entry for entry in services if entry[0] == "live"]
    pid = int(unit.get("MainPID", "0") or 0)
    if pid:
        live = [entry for entry in live if entry[2].get("resources", {}).get("process", {}).get("pid") in (None, pid)]
    live.sort(key=lambda entry: ((entry[2].get("resources", {}).get("process", {}).get("pid") != pid),
                                 entry[1] not in bound, entry[1].port != (config.api.port if config else 8780)))
    chosen = live[0] if live else None
    endpoint, status = (chosen[1], chosen[2]) if chosen else (None, {})
    runtime = status.get("configuration") or {}
    binding_known = endpoint in bound if endpoint else False
    runtime_api = runtime.get("api", {})
    if endpoint and not binding_known and runtime_api.get("port") == endpoint.port and runtime_api.get("listen"):
        endpoint = Listener(runtime_api["listen"], endpoint.port)
        binding_known = True
    if runtime.get("path") and runtime["path"] != path:
        path = runtime["path"]
        config, check = config_file(path)
    settings = runtime or ({section: asdict(getattr(config, section)) for section in
                           ("api", "analysis", "bib", "scene", "storage")} if config and not status else {})
    installed = INSTALL if (INSTALL / "VERSION").is_file() else ROOT
    try:
        version = (installed / "VERSION").read_text().strip()
    except OSError:
        version = "unbekannt"
    service_state = "nicht installiert" if unit.get("LoadState") == "not-found" else \
        f"{unit.get('ActiveState', 'unbekannt')} ({unit.get('SubState', 'unbekannt')})"
    rows = ["Race-Vision – Status", "", "Installation und Dienst",
            f"  Version: {version} ({installed})", f"  Build: {build_line(installed)}",
            f"  Dienst: {service_state}",
            f"  Autostart: {unit.get('UnitFileState', 'nicht ermittelbar')}",
            f"  Laufzeit: {uptime(unit, status)}", f"  Konfiguration: {path}", f"  Dateicheck: {check}"]
    if status.get("version") and status["version"] != version:
        rows.append(f"  Laufender API-Prozess: Version {status['version']}")
    if status and unit.get("ActiveState") != "active":
        rows.append("  API-Prozess antwortet; systemd meldet keinen aktiven Dienst.")
    if len(live) > 1 and len({entry[1].port for entry in live}) > 1:
        rows.append("  Hinweis: mehrere Live-APIs gefunden; Prozess des Dienstes bzw. konfigurierter Port bevorzugt.")
    source = status.get("source") or (asdict(config.source) if config else {})
    current = status.get("telemetry") or {}
    if not source.get("connected") or current.get("run_id") != source.get("run_id"):
        current = {}
    analysis, jobs = current.get("analysis", {}), current.get("jobs", {})
    counts = status.get("bib_counts") or {}
    if status and not counts:
        if source.get("run_id") is None:
            counts = {"readings": 0, "plausible_tracks": 0}
        else:
            response = http_get(endpoint, "/api/v1/tracks?run_id=" + source["run_id"])
            try:
                tracks = json.loads(response["body"])["tracks"] if response and response["code"] == 200 else None
                if isinstance(tracks, list):
                    counts = {"readings": sum(row.get("readings", 0) for row in tracks),
                              "plausible_tracks": sum(row.get("bib", {}).get("status") == "plausible" for row in tracks)}
            except (ValueError, KeyError, TypeError):
                pass
    api = settings.get("api", {})
    monitoring = status.get("monitoring") or ({"enabled": config.monitoring.enabled} if config else {})
    source_state = source.get("state", "kein laufender Status")
    if status and not source.get("connected"):
        source_state = f"{'RECONNECTING' if source_state == 'disconnected' else 'WAITING_FOR_SOURCE'} ({source_state})"
    rows += ["", "Kamera und Analyse", f"  Quelle: {source.get('url', 'nicht ermittelbar')}",
             f"  RTSP-Transport: {source.get('rtsp_transport', 'nicht gemeldet')}",
             f"  Streamstatus: {source_state}",
             f"  Analyse: {number(analysis.get('fps'))} fps; Abstand: {number(analysis.get('lag_s'))} s",
             f"  OCR-Rückstand: {number(jobs.get('oldest_pending_s'))} s",
             f"  Reconnect: {'aktiviert (1–30 s Retry-Pause)' if status else 'kein laufender Status'}; "
             f"Neuverbindungen: {source.get('reconnects', '—')}",
             f"  Letztes Bild (UTC): {source.get('last_frame_at') or 'noch keines / nicht gemeldet'}",
             f"  Letzte Verbindung (UTC): {source.get('last_connected_at') or 'noch keine / nicht gemeldet'}",
             f"  BIB-Lesungen: {counts.get('readings', 'nicht gemeldet')}; "
             f"plausible Tracks: {counts.get('plausible_tracks', 'nicht gemeldet')} (gehaltene Tracks des aktuellen Laufs)"]
    if source.get("error"):
        rows.append(f"  Quellfehler: {source['error']}")
    if not source.get("connected") and status:
        rows.append("  Analyse wartet auf Videobilder; eine fehlende Quelle beendet den Dienst nicht.")
    pipeline = status.get("pipeline", {})
    configured_reader = settings.get("bib", {}).get("extractor", pipeline.get("extractor", "nicht gemeldet"))
    if configured_reader == "none":
        reader = "deaktiviert (none)"
    else:
        detail = pipeline.get("reader") or ("noch nicht geladen" if "reader" in pipeline else "Variante nicht gemeldet")
        reader = f"{configured_reader} / {detail}"
    rows += ["", "Wirksame Konfiguration" if runtime else "Konfiguration (Datei; laufende Werte nur soweit API-gemeldet)",
             f"  Profil: {status.get('profile') or (config.profile if config and not status else None) or 'kein Profil'}",
             f"  Personendetektion: {'aktiviert' if status else 'kein laufender Status'}; "
             f"Gerät: {settings.get('analysis', {}).get('device', 'nicht gemeldet')}",
             f"  Analyse-Limit: {number(settings.get('analysis', {}).get('max_rate_hz'))} Hz",
             f"  BIB-Leser: {reader}",
             f"  Monitoring-Bild/RTSP: {'aktiviert' if monitoring.get('enabled') else 'deaktiviert' if monitoring else 'unbekannt'}"
             f" ({monitoring.get('state', 'kein Publisher-Status')})",
             f"  API: {'aktiv' if status else 'deaktiviert' if api.get('enabled') is False else 'nicht erreichbar' if unit.get('ActiveState') == 'active' else 'nicht gestartet'}; "
             f"Bind: {endpoint.host if endpoint and binding_known else 'nicht feststellbar' if endpoint else api.get('listen', 'unbekannt')}; "
             f"Port: {endpoint.port if endpoint else api.get('port', 'unbekannt')}",
             "", "Browseransichten", "  Dashboard: nicht implementiert (Status/Telemetrie im Live-Monitor)"]
    absent = "deaktiviert (API)" if api.get("enabled") is False else "nicht erreichbar" if unit.get("ActiveState") == "active" else "nicht gestartet"
    rows += browser_view("Status/API", "/api/v1/status", endpoint, addresses, absent, binding_known)
    rows += browser_view("Live-Monitor", "/monitor", endpoint, addresses, absent, binding_known)
    if status and not monitoring.get("enabled"):
        rows.append("    Browserseite bleibt aktiv; Livebild und RTSP-Publish sind deaktiviert.")
    review = [entry[1] for entry in services if entry[0] == "review"]
    verified_ports = {listener.port for listener in review if listener in bound}
    review = [listener for listener in review if listener in bound or listener.port not in verified_ports]
    for label, route in REVIEW_VIEWS:
        for listener in review or [None]:
            rows += browser_view(label, route, listener, addresses,
                                 "nicht erreichbar (Review-Prozess gefunden)" if expected_review else "nicht gestartet")
    rows += ["", "Server-IPv4: " + (", ".join(f"{address} [{name}]" for name, address in addresses) or "keine geeigneten Adressen ermittelt"),
             "HTTP wurde vom Server aus geprüft; Zugriff vom Browser erfordert den passenden LAN-/VPN-Zugang."]
    rows += [problem for problem in (network_problem, listener_problem) if problem]
    if check.startswith("nicht geprüft"):
        rows.append("Hinweis: Konfiguration ohne Leserecht; vollständig: sudo race-vision --status")
    return safe_text("\n".join(rows)), exit_code(unit, status, config, check)


def build_line(installed: Path) -> str:
    """Commit, Branch und Herkunft aus BUILD (install.sh/upgrade.sh)."""
    try:
        data = json.loads((installed / "BUILD").read_text())
    except (OSError, ValueError):
        return "keine Buildinformation"
    commit = data.get("commit") or "unbekannt"
    parts = [f"commit {commit[:7]}" + (", mit lokalen Änderungen" if data.get("dirty") else "")]
    if data.get("branch"):
        parts.append(f"branch {data['branch']}")
    origin = f"{data.get('source') or ''} {data.get('installed_at') or ''}".strip()
    if origin:
        parts.append(origin)
    return ", ".join(parts)


def exit_code(unit: dict, status: dict, config, check: str) -> int:
    """ADR-002: 0 kein technischer Fehler (auch gestoppter Dienst oder fehlende
    Kameraquelle), 1 technischer Fehler, 2 ungültige lesbare Konfiguration.
    Ohne Leserecht auf die Konfiguration wird eine fehlende API nicht gewertet."""
    if check.startswith("ungültig"):
        return 2
    active = unit.get("ActiveState")
    api_expected = bool(config and config.api.enabled)
    if (unit.get("LoadState") in (None, "", "not-found") or active == "failed"
            or (active == "active" and api_expected and not status)):
        return 1
    return 0


def number(value) -> str:
    return f"{value:g}" if isinstance(value, (int, float)) else "—"


def main(arguments=None) -> int:
    parser = argparse.ArgumentParser(description="Read-only Race Vision service and browser status")
    parser.add_argument("--config", help="configuration path for discovery/file check; runtime API remains authoritative")
    args = parser.parse_args(arguments)
    text, code = report(args.config)
    print(text)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
