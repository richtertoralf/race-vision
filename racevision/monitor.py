"""Monitoring stream: what Race Vision currently knows, drawn onto the analysed frames.

docs/LIVE.md. The renderer draws only existing state -- person boxes and
track ids from tracking, the BIB leader and status from track evidence,
recent BIB regions, existing evidence times/counters, scene geometry and telemetry. It runs no detection and no OCR.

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
from io import BytesIO

import numpy as np
from PIL import Image, ImageDraw

from .draw import _font
from .scene import Scene, foot_point

log = logging.getLogger("racevision.monitor")

TRACK_COLORS = {"provisional": (255, 190, 45), "confirmed": (60, 190, 255)}
STATUS_COLORS = {"plausible": (40, 200, 90), "unresolved": (235, 55, 55), "no_reading": (180, 130, 225),
                 "no_attempt": (150, 150, 150)}
STATUS_MARK = {"plausible": "✓", "unresolved": "?"}


@dataclass
class TrackLabel:
    track_id: int
    bbox: tuple[float, float, float, float]
    lifecycle: str
    leader: str | None = None
    status: str = "no_attempt"
    regions: list[tuple[float, float, float, float]] = field(default_factory=list)
    details: list[str] = field(default_factory=list)
    summary: list[str] = field(default_factory=list)


def label_text(label: TrackLabel) -> str:
    """Technical plausibility is not verified correctness; all IDs retain T."""
    suffix = "" if label.lifecycle == "confirmed" else " (vorl.)"
    bib = "—" if label.leader is None else label.leader
    mark = STATUS_MARK.get(label.status, "")
    return f"T{label.track_id}{suffix}  BIB: {bib} {mark}".rstrip()


def track_label(view, bbox=None, lifecycle=None, media_time=None, crossing_enabled=False) -> TrackLabel:
    """Copy existing TrackView evidence for the renderer, without updating it."""
    bib = view.bib or {}
    regions = [r.region for r in view.readings[-5:]
               if r.region is not None and media_time is not None
               and abs(r.media_time - media_time) <= 1.0]
    details = [f"Alter {view.last_seen-view.first_seen:.1f}s",
               f"OCR: {len(view.attempts)} / Les.: {len(view.readings)}",
               f"Track: {lifecycle or view.lifecycle}"]
    crossings = [e for e in view.scene_events if e['kind'] == 'cross']
    for event in crossings[-2:]:
        details.extend([f"CROSS: ✓ {event['name']}", f"{event['media_time']:.2f}s ({event['direction']:+d})"])
    if not crossings and crossing_enabled:
        details.append("CROSS: —")
    # Timeline also contains vote-only updates. Keep actual leader/status changes.
    transitions = []
    previous = (None, "no_attempt")
    for event in view.bib_timeline:
        key = (event['leader'], event['status'])
        if key != previous:
            transitions.append(event)
        previous = key
    for event in transitions[-2:]:
        number = event['leader'] or "—"
        mark = STATUS_MARK.get(event['status'], "")
        details.append(f"bekannt {event['known_at']:.2f}s: {number} {mark} [{event['status']}]")
    if view.readings:
        first = min(view.readings, key=lambda r: r.known_at)
        last = max(view.readings, key=lambda r: r.known_at)
        details.append(f"Erste Lesung bekannt {first.known_at:.2f}s / letzter OCR-Score {last.score:.2f}")
    first_plausible = next((e for e in view.bib_timeline if e['status'] == 'plausible'), None)
    if first_plausible:
        details.insert(3, f"Erstmals plausibel {first_plausible['known_at']:.2f}s")
    alternatives = [c['number'] for c in bib.get('candidates', []) if c['number'] != bib.get('leader')]
    if alternatives:
        details.append("Weitere Kandidaten: " + ", ".join(alternatives[:2]))
    leader = next((c for c in bib.get('candidates', []) if c['number'] == bib.get('leader')), None)
    if leader:
        details.append(f"Bilder {leader['frames']}  Stütze {leader['support']:.2f}")
    if bib.get('status') == 'no_reading':
        details.append("OCR bisher ohne Ziffernlesung")
    if view.ended:
        details.append("Track beendet" + (" / BIB ungelöst" if bib.get('status') != 'plausible' else ""))
    return TrackLabel(view.track_id, tuple(bbox if bbox is not None else view.bbox),
                      lifecycle or view.lifecycle, bib.get('leader'), bib.get('status', 'no_attempt'),
                      regions, details,
                      [f"OCR {len(view.attempts)}/{len(view.readings)}"])


def label_layout(draw, label, bbox, image_size, font_size, detailed=False):
    """Fit inside the clipped box; tiny boxes fall back to a visible image label.

    Return panel bounds, text lines and font. Never truncate an ID or BIB.
    Optional evidence rows are omitted when space is insufficient.
    """
    width, height = image_size
    x1, y1, x2, y2 = bbox
    x1, y1 = max(0, min(width-1, x1)), max(0, min(height-1, y1))
    x2, y2 = max(x1, min(width, x2)), max(y1, min(height, y2))
    full = label_text(label) if detailed else f"T{label.track_id}  {label.leader or '—'} {STATUS_MARK.get(label.status, '')}".rstrip()
    number = label.leader or "—"
    compact = [f"T{label.track_id}", f"BIB: {number} {STATUS_MARK.get(label.status, '')}".rstrip()]
    for size in range(font_size, 11, -1):
        font = _font(size)
        for lines in ([full], compact):
            bound = draw.multiline_textbbox((0, 0), "\n".join(lines), font=font, spacing=2)
            tw, th = bound[2]-bound[0]+6, bound[3]-bound[1]+6
            if tw <= x2-x1-4 and th <= y2-y1-4:
                visible = list(lines)
                for detail in (label.details if detailed else label.summary):
                    if len(visible) >= 8:
                        break
                    # Wrap existing evidence text; keep tokens (IDs/times) intact.
                    wrapped = []
                    current = ""
                    for word in detail.split():
                        candidate = (current + " " + word).strip()
                        cb = draw.textbbox((0, 0), candidate, font=font)
                        if current and cb[2]-cb[0]+6 > x2-x1-4:
                            wrapped.append(current)
                            current = word
                        else:
                            current = candidate
                    wrapped.append(current)
                    if len(visible)+len(wrapped) > 8:
                        continue
                    test = visible+wrapped
                    box = draw.multiline_textbbox((0, 0), "\n".join(test), font=font, spacing=2)
                    if box[2]-box[0]+6 <= x2-x1-4 and box[3]-box[1]+6 <= y2-y1-4:
                        visible = test
                if not detailed and label.summary and label.summary[0] not in visible:
                    continue
                bound = draw.multiline_textbbox((0, 0), "\n".join(visible), font=font, spacing=2)
                return (x1+2, y1+2, x1+bound[2]-bound[0]+8, y1+bound[3]-bound[1]+8), visible, font
    # Keep normal-view counters even when the box is too small. Prefer a
    # readable adjacent panel over shrinking an entire diagnostic block.
    compact = [full] + label.summary[:1] if not detailed else compact + label.details[:2]
    font = _font(12)
    for size in range(12, 5, -1):
        font = _font(size)
        bound = draw.multiline_textbbox((0, 0), "\n".join(compact), font=font, spacing=2)
        tw, th = bound[2]-bound[0]+6, bound[3]-bound[1]+6
        if tw <= width and th <= height:
            break
    left, top = max(0, min(x1+2, width-tw)), max(0, min(y1+2, height-th))
    return (left, top, left+tw, top+th), compact, font


def place_panel(panel, bbox, image_size, occupied, other_boxes=()):
    """Prefer the box corners, then nearby image positions with less overlap."""
    width, height = image_size
    pw, ph = panel[2]-panel[0], panel[3]-panel[1]
    x1, y1, x2, y2 = bbox
    candidates = [panel]
    for x, y in ((x1+2, y2-ph-2), (x2-pw-2, y1+2), (x2-pw-2, y2-ph-2),
                 (x1+2, y1-ph-2), (x1+2, y2+2)):
        x, y = max(0, min(x, width-pw)), max(0, min(y, height-ph))
        candidates.append((x, y, x+pw, y+ph))
    def overlap(candidate):
        a,b,c,d = candidate
        def area(q):
            return max(0,min(c,q[2])-max(a,q[0])) * max(0,min(d,q[3])-max(b,q[1]))
        # Text/text collisions dominate. Other person boxes are a softer cost:
        # crowd scenes cannot always provide free background for every label.
        return sum(area(q) for q in occupied) + 0.15*sum(area(q) for q in other_boxes)
    return min(candidates, key=overlap)


def render(image: np.ndarray, labels: list[TrackLabel], header: str, width: int,
           scene: Scene | None = None, detailed: bool = False,
           background_opacity: float = 0.55, text_size: int = 16) -> np.ndarray:
    """Draw existing evidence; preserve image geometry and even H.264 height."""
    height, source_width = image.shape[:2]
    scale = width / source_width
    out_height = max(2, int(round(height * scale / 2)) * 2)
    picture = Image.fromarray(image).resize((width, out_height), Image.BILINEAR)
    draw = ImageDraw.Draw(picture, "RGBA")
    alpha = round(255 * background_opacity)
    font_size = text_size
    font = _font(font_size)
    if scene is not None:
        for zone in scene.zones:
            if not zone.polygon:
                continue
            draw.line([(x*scale, y*scale) for x, y in (*zone.polygon, zone.polygon[0])],
                      fill=(70, 180, 255), width=2)
        for line in scene.lines:
            draw.line((line.a[0]*scale, line.a[1]*scale, line.b[0]*scale, line.b[1]*scale),
                      fill=(255, 180, 30), width=3)
            draw.text((max(0, line.a[0]*scale), max(0, line.a[1]*scale-20)),
                      line.name, font=font, fill=(255, 180, 30), stroke_width=1, stroke_fill=(0,0,0))
    # Labels are drawn last, so the diagnostic header never hides an ID.
    top = 3
    for index, line in enumerate(header.splitlines()):
        size = max(8, font_size-3) if index == 1 else font_size
        header_font = _font(size)
        while size > 6 and draw.textbbox((0, 0), line, font=header_font)[2] > width-10:
            size -= 1
            header_font = _font(size)
        bounds = draw.textbbox((0,0), line, font=header_font)
        row_height = bounds[3]-bounds[1]+6
        draw.rectangle((0,top-3,min(width,bounds[2]-bounds[0]+10),top+row_height), fill=(0,0,0,alpha))
        draw.text((5-bounds[0],top-bounds[1]), line, fill=(255,255,255), font=header_font)
        top += row_height
    occupied = [(0,0,width,top)]
    boxes = [tuple(v*scale for v in label.bbox) for label in labels]
    # Draw all geometry before all labels, so later boxes cannot cross text.
    for label in labels:
        color = TRACK_COLORS.get(label.lifecycle, (110,110,110))
        coords = tuple(v*scale for v in label.bbox)
        if coords[2] > coords[0] and coords[3] > coords[1]:
            draw.rectangle(coords, outline=color, width=2)
        if detailed:
            for region in label.regions:
                draw.rectangle(tuple(v*scale for v in region), outline=(255,60,200), width=2)
            fx,fy = foot_point(coords)
            draw.ellipse((fx-3,fy-3,fx+3,fy+3), fill=(255,180,30))
    for label in sorted(labels, key=lambda item: item.track_id):
        color = STATUS_COLORS.get(label.status, (110, 110, 110))
        coords = tuple(v*scale for v in label.bbox)
        x1,y1,x2,y2 = coords
        if x2 <= x1 or y2 <= y1 or x2 < 0 or y2 < 0 or x1 >= width or y1 >= out_height:
            continue
        panel, lines, fitted_font = label_layout(draw, label, coords, picture.size, font_size, detailed)
        panel = place_panel(panel, coords, picture.size, occupied,
                            [box for box in boxes if box != coords])
        if not (x1 <= panel[0] and y1 <= panel[1] and panel[2] <= x2 and panel[3] <= y2):
            # Explicitly connect an adjacent label to its own person box.
            center = ((panel[0]+panel[2])/2, (panel[1]+panel[3])/2)
            anchor = (max(0,min(width-1,max(x1,min(center[0],x2)))),
                      max(0,min(out_height-1,max(y1,min(center[1],y2)))))
            endpoint = (max(panel[0],min(anchor[0],panel[2])),
                        max(panel[1],min(anchor[1],panel[3])))
            draw.line((anchor,endpoint), fill=color, width=2)
            draw.ellipse((anchor[0]-2,anchor[1]-2,anchor[0]+2,anchor[1]+2), fill=color)
        occupied.append(panel)
        draw.rectangle(panel, fill=(12,12,12,alpha), outline=color, width=1)
        text = "\n".join(lines)
        bound = draw.multiline_textbbox((0,0), text, font=fitted_font, spacing=2)
        draw.multiline_text((panel[0]+3-bound[0],panel[1]+3-bound[1]), text,
                            fill=(255,255,255), font=fitted_font, spacing=2)
    return np.asarray(picture)


class MonitorPublisher:
    def __init__(self, url: str, fps: float, width: int) -> None:
        self.url = url
        self.fps = fps
        self.width = width
        self.scene: Scene | None = None
        self.details = False
        self.background_opacity = 0.55
        self.font_size = 16
        self._cond = threading.Condition()
        self._pending: tuple[np.ndarray, list[TrackLabel], str, str | None, float | None] | None = None
        self._picture: np.ndarray | None = None
        self._snapshot: tuple[bytes, str | None, float | None, float] | None = None
        self._stop = threading.Event()
        self._enabled = True
        self._generation = 0
        self.offered = 0           # frames handed over by the analysis
        self.dropped = 0           # replaced before they were rendered
        self.rendered = 0
        self.written = 0           # pictures written to ffmpeg (incl. repeats)
        self.restarts = 0
        self.state = "idle"        # idle | publishing | error | stopped
        self.error: str | None = None
        self._threads: list[threading.Thread] = []
        self._proc: subprocess.Popen | None = None

    # -- analysis side (never blocks) ----------------------------------------

    def set_enabled(self, enabled: bool):
        """Fence queued renders/publication when acquisition pauses or enters test mode."""
        with self._cond:
            self._enabled=enabled;self._generation+=1
            if not enabled:self._pending=self._picture=self._snapshot=None
            self._cond.notify_all()

    def offer(self, image: np.ndarray, labels: list[TrackLabel], header: str,
              run_id: str | None = None, media_time: float | None = None) -> None:
        with self._cond:
            if not self._enabled:return
            if self._pending is not None:
                self.dropped += 1
            self._pending = (image, labels, header, run_id, media_time)
            self.offered += 1
            self._cond.notify_all()

    def snapshot(self):
        """The latest rendered frame, encoded once for all browser clients."""
        with self._cond:
            return self._snapshot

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
            proc = self._proc
        # Interrupt a blocked RTSP pipe write before joining the publisher.
        if proc is not None and proc.poll() is None:
            proc.terminate()
        for thread in self._threads:
            thread.join(timeout=5)

    def _render_loop(self) -> None:
        while not self._stop.is_set():
            with self._cond:
                self._cond.wait_for(lambda: self._pending is not None or self._stop.is_set(), timeout=1.0)
                item, self._pending = self._pending, None
                generation=self._generation
            if item is None:
                continue
            image, labels, header, run_id, media_time = item
            try:
                picture = render(image, labels, header, self.width, self.scene, self.details,
                                 self.background_opacity, self.font_size)
                encoded = BytesIO()
                Image.fromarray(picture).save(encoded, format="JPEG", quality=85)
            except Exception as exc:  # pragma: no cover - a drawing error must not stop monitoring
                log.warning("monitor: render failed: %s", exc)
                continue
            with self._cond:
                if not self._enabled or generation!=self._generation:continue
                self._picture = picture
                self._snapshot = (encoded.getvalue(), run_id, media_time, time.time())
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
            with self._cond:
                self._proc = proc
            if self._stop.is_set():
                proc.terminate()
            self.state, self.error = "publishing", None
            started = time.monotonic()
            next_write = time.monotonic()
            try:
                while not self._stop.is_set():
                    with self._cond:
                        picture = self._picture
                    if picture is None:break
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
                        proc.wait(timeout=3)
                with self._cond:
                    self._proc = None
        self.state = "stopped"

    def status(self) -> dict:
        return {"state": self.state, "error": self.error, "offered": self.offered, "dropped": self.dropped,
                "rendered": self.rendered, "written": self.written, "restarts": self.restarts}
