"""race-vision.yml: the operator configuration of the live service (docs/INSTALLATION.md).

Only what Race Vision is responsible for: where the source is, where the
monitoring stream goes, the API listener, storage, and a few operating
choices. Detection, tracking, capture and scheduler rules stay internal
defaults (measured in docs/E2E_CROSSLAUF_V1.md and docs/BIB_EVIDENCE.md); they
are not operator settings. MediaMTX paths, users and ports belong to the
MediaMTX configuration, not here.

Unknown keys are errors, so a typo is reported instead of silently ignored.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import yaml

DEFAULT_PATH = "/etc/race-vision/race-vision.yml"
EXTRACTORS = ("doctr", "none")
ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
AUTO = "auto"                               # monitoring.publish_url derived from source.url
SOURCE_SUFFIX, MONITORING_SUFFIX = "-live", "-racevision"


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class SourceConfig:
    id: str
    url: str
    rtsp_transport: str = "tcp"
    mediamtx_api: str = ""


@dataclass(frozen=True)
class AnalysisConfig:
    device: str = "cpu"
    threads: int = 0
    max_rate_hz: float = 10.0


@dataclass(frozen=True)
class SceneConfig:
    file: str = ""
    near_zone: str = ""


@dataclass(frozen=True)
class BibConfigSection:
    extractor: str = "doctr"


@dataclass(frozen=True)
class TelemetryConfig:
    consumer_delays_s: tuple[float, ...] = (15.0, 60.0)


@dataclass(frozen=True)
class MonitoringConfig:
    enabled: bool = False
    publish_url: str = AUTO                 # "auto" (or empty): derived from source.url, see monitoring_url
    fps: float = 10.0
    width: int = 960
    mediamtx_api: str = ""
    details: bool = False
    background_opacity: float = 0.55
    font_size: int = 16


@dataclass(frozen=True)
class ApiConfig:
    enabled: bool = True
    listen: str = "0.0.0.0"
    port: int = 8780


@dataclass(frozen=True)
class StorageConfig:
    dir: str = "/var/lib/race-vision"


@dataclass(frozen=True)
class LoggingConfig:
    level: str = "info"


@dataclass(frozen=True)
class WorkbenchConfig:
    video_root: str = ""                    # default: storage.dir/videos
    additional_video_roots: tuple[str, ...] = ()


@dataclass(frozen=True)
class LiveConfig:
    source: SourceConfig
    analysis: AnalysisConfig = field(default_factory=AnalysisConfig)
    scene: SceneConfig = field(default_factory=SceneConfig)
    bib: BibConfigSection = field(default_factory=BibConfigSection)
    telemetry: TelemetryConfig = field(default_factory=TelemetryConfig)
    monitoring: MonitoringConfig = field(default_factory=MonitoringConfig)
    api: ApiConfig = field(default_factory=ApiConfig)
    storage: StorageConfig = field(default_factory=StorageConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    workbench: WorkbenchConfig = field(default_factory=WorkbenchConfig)
    path: str = ""
    profile: str = ""


SECTIONS = {
    "source": SourceConfig, "analysis": AnalysisConfig, "scene": SceneConfig, "bib": BibConfigSection,
    "telemetry": TelemetryConfig, "monitoring": MonitoringConfig, "api": ApiConfig,
    "storage": StorageConfig, "logging": LoggingConfig, "workbench": WorkbenchConfig,
}


def redact(url: str) -> str:
    """Mask URL passwords and authentication query values for logs and the API."""
    if not url:
        return url
    url = re.sub(r"([?&](?:password|pass|token|access_token|secret|api_key)=)[^&#]*", r"\1***", url,
                 flags=re.IGNORECASE)
    parts = urlsplit(url)
    if parts.password is None:
        return url
    host = parts.hostname or ""
    if ":" in host:
        host = f"[{host}]"
    if parts.port:
        host += f":{parts.port}"
    return urlunsplit((parts.scheme, f"{parts.username}:***@{host}", parts.path, parts.query, parts.fragment))


def api_status_url(config: "LiveConfig") -> str:
    """Where a local check reaches the API: the bound address, or loopback when bound to all."""
    if not config.api.enabled:
        return ""
    host = config.api.listen
    if host in ("", "0.0.0.0", "::"):
        host = "127.0.0.1"
    if ":" in host:
        host = f"[{host}]"
    return f"http://{host}:{config.api.port}/api/v1/status"


def derive_monitoring_url(source_url: str) -> str:
    """The monitoring target on the source's server: .../finish-live -> .../finish-racevision.

    A last path segment ending in "-live" gets "-racevision" instead, any other
    gets "-racevision" appended. Scheme, user, host and port stay those of the
    source; the query is dropped.
    """
    parts = urlsplit(source_url)
    head, _, name = parts.path.rstrip("/").rpartition("/")
    if not name:
        raise ConfigError(f"monitoring.publish_url: auto needs a path in source.url ({redact(source_url)!r}); "
                          "set an explicit rtsp:// URL")
    if name.endswith(SOURCE_SUFFIX) and len(name) > len(SOURCE_SUFFIX):
        name = name[:-len(SOURCE_SUFFIX)]
    return urlunsplit((parts.scheme, parts.netloc, f"{head}/{name}{MONITORING_SUFFIX}", "", ""))


def monitoring_url(config: "LiveConfig") -> str:
    """The URL the monitoring stream is published to: explicit, or derived for "auto"/empty."""
    configured = config.monitoring.publish_url.strip()
    if configured in ("", AUTO):
        return derive_monitoring_url(config.source.url)
    return configured


def _stream_identity(url: str) -> tuple:
    parts = urlsplit(url)
    return (parts.hostname, parts.port or 554, parts.path.rstrip("/"))


def _section(name: str, cls, raw) -> object:
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ConfigError(f"{name}: expected a mapping")
    known = {f for f in cls.__dataclass_fields__}
    unknown = sorted(set(raw) - known)
    if unknown:
        raise ConfigError(f"{name}: unknown key(s): {', '.join(unknown)}")
    values = {}
    for key, value in raw.items():
        default = cls.__dataclass_fields__[key].default
        if value is None:
            continue
        if isinstance(default, bool):
            if not isinstance(value, bool):
                raise ConfigError(f"{name}.{key}: expected true or false")
        elif isinstance(default, int) and not isinstance(default, bool):
            if not isinstance(value, int) or isinstance(value, bool):
                raise ConfigError(f"{name}.{key}: expected an integer")
        elif isinstance(default, float):
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ConfigError(f"{name}.{key}: expected a number")
            value = float(value)
        elif isinstance(default, tuple):
            if name == "workbench" and key == "additional_video_roots":
                if not isinstance(value, list) or len(value) > 16 or not all(isinstance(v, str) and v.startswith("/") for v in value):
                    raise ConfigError("workbench.additional_video_roots: at most 16 absolute directory paths")
                values[key] = tuple(value)
                continue
            if not isinstance(value, list) or not all(isinstance(v, (int, float)) for v in value):
                raise ConfigError(f"{name}.{key}: expected a list of numbers")
            value = tuple(float(v) for v in value)
        elif not isinstance(value, str):
            raise ConfigError(f"{name}.{key}: expected text")
        values[key] = value
    try:
        return cls(**values)
    except TypeError as exc:
        raise ConfigError(f"{name}: {exc}") from None


def _check_url(label: str, url: str, schemes: tuple[str, ...]) -> None:
    parts = urlsplit(url)
    if parts.scheme not in schemes or not parts.hostname:
        raise ConfigError(f"{label}: expected a URL with scheme {' or '.join(schemes)} and a host, got {redact(url)!r}")


def parse(data, path: str = "", profile: str | None = None) -> LiveConfig:
    if not isinstance(data, dict):
        raise ConfigError("the configuration must be a mapping")
    profiles = data.get("profiles", {})
    if not isinstance(profiles, dict):
        raise ConfigError("profiles: expected a mapping")
    for name, values in profiles.items():
        if not isinstance(name, str) or not ID_PATTERN.fullmatch(name):
            raise ConfigError("profiles: invalid profile name")
        if not isinstance(values, dict) or set(values) - {"source_url", "monitor_url"}:
            raise ConfigError(f"profiles.{name}: expected source_url and optional monitor_url")
        if not isinstance(values.get("source_url"), str):
            raise ConfigError(f"profiles.{name}.source_url: required text")
        _check_url(f"profiles.{name}.source_url", values["source_url"], ("rtsp", "rtsps"))
        if "monitor_url" in values:
            if not isinstance(values["monitor_url"], str):
                raise ConfigError(f"profiles.{name}.monitor_url: expected text")
            _check_url(f"profiles.{name}.monitor_url", values["monitor_url"], ("rtsp", "rtsps"))
    selected = profile if profile is not None else data.get("profile", "")
    if not isinstance(selected, str):
        raise ConfigError("profile: expected text")
    data = dict(data)
    if selected:
        if selected not in profiles:
            raise ConfigError(f"profile: unknown profile {selected!r}")
        for section in ("source", "monitoring"):
            if section in data and not isinstance(data[section], dict):
                raise ConfigError(f"{section}: expected a mapping")
        values = profiles[selected]
        data["source"] = {**data.get("source", {}), "id": selected, "url": values["source_url"]}
        data["monitoring"] = {**data.get("monitoring", {}), "publish_url": values.get("monitor_url", AUTO)}
    unknown = sorted(set(data) - set(SECTIONS) - {"profiles", "profile"})
    if unknown:
        raise ConfigError(f"unknown section(s): {', '.join(unknown)}")
    if "source" not in data or not isinstance(data["source"], dict):
        raise ConfigError("source: section is required (id and url)")
    for key in ("id", "url"):
        if not data["source"].get(key):
            raise ConfigError(f"source.{key}: required")
    sections = {name: _section(name, cls, data.get(name)) for name, cls in SECTIONS.items()}
    config = LiveConfig(path=path, profile=selected, **sections)

    if not ID_PATTERN.match(config.source.id):
        raise ConfigError("source.id: letters, digits, '.', '_' or '-', at most 64 characters")
    # v1 is tested with RTSP only; other ffmpeg inputs are not claimed.
    _check_url("source.url", config.source.url, ("rtsp", "rtsps"))
    if config.source.rtsp_transport not in ("tcp", "udp"):
        raise ConfigError("source.rtsp_transport: tcp or udp")
    for label, api in (("source.mediamtx_api", config.source.mediamtx_api),
                       ("monitoring.mediamtx_api", config.monitoring.mediamtx_api)):
        if api:
            _check_url(label, api, ("http", "https"))
    if config.analysis.threads < 0:
        raise ConfigError("analysis.threads: 0 (automatic) or more")
    if not 0 < config.analysis.max_rate_hz <= 60:
        raise ConfigError("analysis.max_rate_hz: between 0 and 60")
    if config.analysis.device not in ("cpu", "cuda"):
        raise ConfigError("analysis.device: cpu or cuda")
    if config.bib.extractor not in EXTRACTORS:
        raise ConfigError(f"bib.extractor: one of {', '.join(EXTRACTORS)}")
    if config.scene.near_zone and not config.scene.file:
        raise ConfigError("scene.near_zone needs scene.file")
    if any(d <= 0 for d in config.telemetry.consumer_delays_s):
        raise ConfigError("telemetry.consumer_delays_s: positive seconds")
    if not 0 <= config.monitoring.background_opacity <= 1:
        raise ConfigError("monitoring.background_opacity: between 0 (transparent) and 1 (opaque)")
    if not 12 <= config.monitoring.font_size <= 28:
        raise ConfigError("monitoring.font_size: between 12 and 28 pixels")
    if config.monitoring.enabled:
        target = monitoring_url(config)
        _check_url("monitoring.publish_url", target, ("rtsp", "rtsps"))
        if _stream_identity(target) == _stream_identity(config.source.url):
            raise ConfigError(f"monitoring.publish_url: {redact(target)} is the source stream itself; "
                              "publish to a different path")
        if not 0 < config.monitoring.fps <= 30:
            raise ConfigError("monitoring.fps: between 0 and 30")
        if not 160 <= config.monitoring.width <= 3840:
            raise ConfigError("monitoring.width: between 160 and 3840 pixels")
    if not 1 <= config.api.port <= 65535:
        raise ConfigError("api.port: 1-65535")
    if not config.storage.dir.startswith("/") and not config.storage.dir.startswith("."):
        raise ConfigError("storage.dir: an absolute path (or ./relative for development)")
    if config.logging.level not in ("debug", "info", "warning", "error"):
        raise ConfigError("logging.level: debug, info, warning or error")
    return config


def load(path: str | Path = DEFAULT_PATH, profile: str | None = None) -> LiveConfig:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"cannot read {path}: {exc.strerror}") from None
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigError(f"{path}: invalid YAML: {exc}") from None
    return parse(data, str(path), profile)
