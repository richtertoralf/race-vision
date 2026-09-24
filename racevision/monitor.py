"""Monitoring stream: what Race Vision currently knows, drawn onto the analysed frames.

docs/LIVE.md. The renderer draws only existing state -- person boxes and
track ids from tracking, the BIB leader and status from track evidence,
recent BIB regions, and a telemetry line. It runs no detection and no OCR.

The analysis hands over (frame, labels) through a one-slot handoff and never
waits: if rendering or publishing is slow, older monitoring frames are
dropped and counted. A publisher thread writes the newest rendered picture
at a constant rate to an ffmpeg process that publishes it by RTSP (usually to
MediaMTX); between two analysed frames the last picture is repeated. If
ffmpeg fails (target unreachable), the publisher retries with a pause; the
analysis is not affected.
"""

from __future__ import annotations

import logging
import subprocess
import threading
import time
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageDraw

from .draw import _font

log = logging.getLogger("racevision.monitor")

STATUS_COLORS = {"plausible": (40, 200, 90), "unresolved": (240, 190, 40), "no_reading": (150, 150, 150),
                 "no_attempt": (110, 110, 110)}
STATUS_MARK = {"plausible": "✓", "unresolved": "?"}


@dataclass
class TrackLabel:
    track_id: int
    bbox: tuple[float, float, float, float]
    lifecycle: str
    leader: str | None = None
    status: str = "no_attempt"
    regions: list[tuple[float, float, float, float]] = field(default_factory=list)


def label_text(label: TrackLabel) -> str:
    """``T908 128 ✓`` / ``T860 057 ?`` / ``T12``; ``P`` marks a provisional track (as in draw.py)."""
    prefix = "T" if label.lifecycle == "confirmed" else "P"
    text = f"{prefix}{label.track_id}"
    if label.leader is not None:
        text += f" {label.leader} {STATUS_MARK.get(label.status, '')}".rstrip()
    return text


def render(image: np.ndarray, labels: list[TrackLabel], header: str, width: int) -> np.ndarray:
    """The monitoring picture, scaled to ``width`` (even height for H.264)."""
    height, source_width = image.shape[:2]
    scale = width / source_width
    out_height = max(2, int(round(height * scale / 2)) * 2)
    picture = Image.fromarray(image).resize((width, out_height), Image.BILINEAR)
    draw = ImageDraw.Draw(picture)
    font = _font(max(12, width // 60))
    for label in labels:
        color = STATUS_COLORS.get(label.status, (110, 110, 110))
        x1, y1, x2, y2 = (v * scale for v in label.bbox)
        draw.rectangle((x1, y1, x2, y2), outline=color, width=2)
        for region in label.regions:
            draw.rectangle(tuple(v * scale for v in region), outline=(255, 60, 200), width=2)
        text = label_text(label)
        box = draw.textbbox((x1, y1), text, font=font)
        top = max(0, y1 - (box[3] - box[1]) - 4)
        draw.rectangle((x1, top, x1 + box[2] - box[0] + 6, top + box[3] - box[1] + 4), fill=color)
        draw.text((x1 + 3, top + 1), text, fill=(0, 0, 0), font=font)
    box = draw.multiline_textbbox((0, 0), header, font=font, spacing=3)
    draw.rectangle((0, 0, box[2] + 10, box[3] + 8), fill=(0, 0, 0))
    draw.multiline_text((5, 3), header, fill=(255, 255, 255), font=font, spacing=3)
    return np.asarray(picture)


class MonitorPublisher:
    def __init__(self, url: str, fps: float, width: int) -> None:
        self.url = url
        self.fps = fps
        self.width = width
        self._cond = threading.Condition()
        self._pending: tuple[np.ndarray, list[TrackLabel], str] | None = None
        self._picture: np.ndarray | None = None
        self._stop = threading.Event()
        self.offered = 0           # frames handed over by the analysis
        self.dropped = 0           # replaced before they were rendered
        self.rendered = 0
        self.written = 0           # pictures written to ffmpeg (incl. repeats)
        self.restarts = 0
        self.state = "idle"        # idle | publishing | error | stopped
        self.error: str | None = None
        self._threads: list[threading.Thread] = []

    # -- analysis side (never blocks) ----------------------------------------

    def offer(self, image: np.ndarray, labels: list[TrackLabel], header: str) -> None:
        with self._cond:
            if self._pending is not None:
                self.dropped += 1
            self._pending = (image, labels, header)
            self.offered += 1
            self._cond.notify_all()

    # -- threads -------------------------------------------------------------

    def start(self) -> None:
        for target, name in ((self._render_loop, "monitor-render"), (self._publish_loop, "monitor-publish")):
            thread = threading.Thread(target=target, name=name, daemon=True)
            thread.start()
            self._threads.append(thread)

    def stop(self) -> None:
        self._stop.set()
        with self._cond:
            self._cond.notify_all()

    def _render_loop(self) -> None:
        while not self._stop.is_set():
            with self._cond:
                self._cond.wait_for(lambda: self._pending is not None or self._stop.is_set(), timeout=1.0)
                item, self._pending = self._pending, None
            if item is None:
                continue
            image, labels, header = item
            try:
                picture = render(image, labels, header, self.width)
            except Exception as exc:  # pragma: no cover - a drawing error must not stop monitoring
                log.warning("monitor: render failed: %s", exc)
                continue
            with self._cond:
                self._picture = picture
                self.rendered += 1

    def _command(self, width: int, height: int) -> list[str]:
        return ["ffmpeg", "-nostdin", "-loglevel", "error",
                "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", f"{self.fps:g}", "-i", "-",
                "-an", "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency",
                "-g", str(max(1, int(self.fps * 2))), "-pix_fmt", "yuv420p",
                "-f", "rtsp", "-rtsp_transport", "tcp", self.url]

    def _publish_loop(self) -> None:
        period = 1.0 / self.fps
        backoff = 1.0
        while not self._stop.is_set():
            with self._cond:
                picture = self._picture
            if picture is None:
                time.sleep(0.2)
                continue
            height, width = picture.shape[:2]
            proc = subprocess.Popen(self._command(width, height), stdin=subprocess.PIPE, stderr=subprocess.PIPE)
            self.state, self.error = "publishing", None
            started = time.monotonic()
            next_write = time.monotonic()
            try:
                while not self._stop.is_set():
                    with self._cond:
                        picture = self._picture
                    if picture.shape[:2] != (height, width):
                        break                       # source size changed: restart the encoder
                    proc.stdin.write(picture.tobytes())
                    self.written += 1
                    next_write += period
                    delay = next_write - time.monotonic()
                    if delay > 0:
                        time.sleep(delay)
                    else:
                        next_write = time.monotonic()
                    if proc.poll() is not None:
                        raise BrokenPipeError("ffmpeg exited")
                    if time.monotonic() - started > 10:
                        backoff = 1.0
            except (BrokenPipeError, OSError) as exc:
                err = b""
                try:
                    proc.kill()
                    err = proc.stderr.read() or b""
                except Exception:  # pragma: no cover
                    pass
                message = err.decode("utf-8", "replace").strip().splitlines()
                self.state = "error"
                self.error = message[-1] if message else f"{type(exc).__name__}"
                self.restarts += 1
                log.warning("monitor: publishing to %s failed (%s); retrying in %.0f s", self.url, self.error, backoff)
                self._stop.wait(backoff)
                backoff = min(backoff * 2, 30.0)
            finally:
                if proc.poll() is None:
                    try:
                        proc.stdin.close()
                    except OSError:
                        pass
                    proc.terminate()
                    try:
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:  # pragma: no cover
                        proc.kill()
        self.state = "stopped"

    def status(self) -> dict:
        return {"state": self.state, "error": self.error, "offered": self.offered, "dropped": self.dropped,
                "rendered": self.rendered, "written": self.written, "restarts": self.restarts}
