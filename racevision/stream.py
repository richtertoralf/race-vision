"""A live video source: the newest decoded frame, never a growing queue.

docs/LIVE.md. Decoding reuses ``FrameReader`` (ffmpeg, real PTS). A reader
thread decodes every frame and keeps only the newest one in a one-slot
handoff; the analysis takes it when it is ready. When analysis is slower than
the source, older frames are replaced -- counted, never silently -- and the
analysis always works on the present instead of falling further behind.

The *live edge* is the media time of the newest received frame. It is the
clock of ``captured_at``, ``processed_at`` and ``known_at`` (docs/BIB_EVIDENCE.md).
One connection is one run: media time and track ids restart after a
reconnect, so a new ``SourceContext`` (run id) begins.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass

from .context import SourceContext
from .video import Frame, FrameReader, VideoError, VideoInfo, probe_video

SOCKET_TIMEOUT_US = 10_000_000       # ffmpeg RTSP socket timeout: a stalled stream ends the run


@dataclass
class Received:
    frame: Frame
    wall: float                      # wall clock at receipt (time.time())


class LatestFrame:
    """One-slot handoff between the reader thread and the analysis."""

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._item: Received | None = None
        self._latest: Received | None = None
        self._closed = False
        self.received = 0            # frames delivered by the decoder
        self.replaced = 0            # frames overwritten before analysis took them
        self.taken = 0
        self.rate_skipped = 0        # taken, but sooner than analysis.max_rate_hz allows
        self.edge: float | None = None
        self.edge_wall: float | None = None
        self.error: str | None = None

    def put(self, frame: Frame, wall: float) -> None:
        with self._cond:
            if self._item is not None:
                self.replaced += 1
            self._item = Received(frame, wall)
            self._latest = self._item
            self.received += 1
            self.edge, self.edge_wall = frame.timestamp, wall
            self._cond.notify_all()

    def peek(self) -> Received | None:
        """Non-consuming preview of the latest decoded frame (bounded to one image)."""
        with self._cond:
            return self._latest

    def take(self, timeout: float | None = None) -> Received | None:
        """The newest frame, waiting for one; None once closed and empty (or on timeout)."""
        with self._cond:
            if not self._cond.wait_for(lambda: self._item is not None or self._closed, timeout):
                return None
            item, self._item = self._item, None
            if item is not None:
                self.taken += 1
            return item

    def close(self, error: str | None = None) -> None:
        with self._cond:
            self._closed = True
            if error and not self.error:
                self.error = error
            self._cond.notify_all()

    @property
    def closed(self) -> bool:
        return self._closed


class StreamSource:
    """One decoder for an RTSP or file source, independent of acquisition sections."""

    def __init__(self, url: str, source_id: str, rtsp_transport: str = "tcp", probe_timeout: float = 15.0, *, kind: str = "rtsp", start: float = 0, pts_offset: float = 0) -> None:
        self.url = url
        self.kind, self.start_time, self.pts_offset = kind, start, pts_offset
        self.media_paused = threading.Event()
        self.source_id = source_id
        self.input_args = ("-rtsp_transport", rtsp_transport, "-timeout", str(SOCKET_TIMEOUT_US))
        if kind == "file":self.input_args = ()
        self.probe_timeout = probe_timeout

    def probe(self) -> VideoInfo:
        return probe_video(self.url, self.input_args, timeout=self.probe_timeout)

    def start(self, info: VideoInfo) -> tuple[SourceContext, LatestFrame, threading.Thread]:
        """Start decoding in a thread; the slot is closed when the stream ends or fails."""
        context = SourceContext(self.source_id, f"{time.strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:6]}")
        slot = LatestFrame()
        reader = FrameReader(info, cadence=0, context=context, input_args=self.input_args,
                             start=self.start_time, pts_offset=self.pts_offset)

        def pump() -> None:
            error = "end of stream"
            stream = iter(reader)
            origin = None
            clock = time.monotonic()
            try:
                for frame in stream:
                    if slot.closed:break
                    if self.kind == "file":
                        first=origin is None
                        if first:origin=frame.timestamp
                        while not slot.closed:
                            if self.media_paused.is_set() and not first:
                                paused_at=time.monotonic()
                                while self.media_paused.is_set() and not slot.closed:time.sleep(.02)
                                clock+=time.monotonic()-paused_at
                            delay=clock+frame.timestamp-origin-time.monotonic()
                            if delay<=0:break
                            time.sleep(min(.02,delay))
                        if slot.closed:break
                    slot.put(frame, time.time())
            except VideoError as exc:
                error = f"decoder: {str(exc).splitlines()[0]}"
            except Exception as exc:  # pragma: no cover - reported, never swallowed
                error = f"reader: {type(exc).__name__}: {exc}"
            finally:
                stream.close()
                slot.close(error)

        thread = threading.Thread(target=pump, name=f"reader-{context.run_id}", daemon=True)
        thread.start()
        return context, slot, thread


def frames_from(slot: LatestFrame, max_rate_hz: float, stop: threading.Event):
    """Analysis frames from the slot: the newest one, at most ``max_rate_hz``; ends with the stream.

    Frame indices are renumbered per analysed frame (``Frame.index`` counts
    analysed frames), ``dt`` is the gap to the previous analysed frame.
    """
    period = 1.0 / max_rate_hz if max_rate_hz > 0 else 0.0
    index, previous, next_due = 0, None, None
    while not stop.is_set():
        item = slot.take(timeout=0.5)
        if item is None:
            if slot.closed:
                return
            continue
        frame = item.frame
        if next_due is not None and frame.timestamp < next_due:
            slot.rate_skipped += 1
            continue
        next_due = frame.timestamp + period
        dt = 0.0 if previous is None else frame.timestamp - previous
        previous = frame.timestamp
        yield Frame(index=index, timestamp=frame.timestamp, image=frame.image, source_index=frame.source_index,
                    dt=dt, context=frame.context, timestamp_origin=frame.timestamp_origin)
        index += 1
