"""Videoein- und -ausgabe.

Dekodierung und Kodierung laufen ueber das externe ``ffmpeg``-Programm. Die
Bilder werden als rohe RGB-Daten durch eine Pipe gereicht. Dadurch bleibt die
Videoschicht vollstaendig von der Erkennungs- und Trackinglogik getrennt und
das Projekt bindet keine Videobibliothek in den eigenen Prozess ein.

Zwei Dinge sind hier bewusst getrennt:

*Quellbildrate* ist, wie viele Bilder die Datei oder der Stream liefert.
*Detection Cadence* ist, wie oft race-vision ein Bild tatsaechlich auswertet.

Die Quelle bestimmt die Cadence nicht. ``FrameReader`` dekodiert alles und gibt
nur die Bilder heraus, die der naechste faellige Auswertezeitpunkt verlangt.
Die Zeitstempel stammen aus dem Video (PTS). Der Rueckfall auf eine Schaetzung
aus Startzeit und mittlerer FPS wird als ``estimated`` gekennzeichnet.
Das ist der Unterschied zu M1: die vorhandenen
Aufnahmen sind nicht gleichmaessig getaktet -- der Crosslauf-Mitschnitt wechselt
innerhalb derselben Datei zwischen 15 und 30 fps und hat Luecken bis 0,28 s.

Eine spaetere andere Quelle (etwa ein Netzwerkstream) muesste lediglich
dieselbe Schnittstelle liefern: einen Iterator ueber :class:`Frame`.
"""

from __future__ import annotations

import json
import math
import queue
import re
import shutil
import subprocess
import threading
from dataclasses import dataclass
from typing import Iterator

import numpy as np

from .context import FrameContext, SourceContext

FFMPEG = "ffmpeg"
FFPROBE = "ffprobe"

# showinfo schreibt je Bild eine Zeile auf stderr. Das ist der einzige Weg, die
# echten Zeitstempel der tatsaechlich gelieferten Bilder zu bekommen, ohne die
# Datei ein zweites Mal zu dekodieren.
_PTS_RE = re.compile(r"pts_time:\s*([0-9.eE+-]+)")


class VideoError(RuntimeError):
    pass


@dataclass(frozen=True)
class VideoInfo:
    """Grunddaten einer Videodatei.

    ``fps`` ist die *mittlere* Bildrate. Bei einem Mitschnitt mit schwankender
    Bildrate ist das ein Mittelwert ueber die ganze Datei und sagt nichts
    darueber, wie dicht die Bilder an einer bestimmten Stelle liegen.
    """

    path: str
    width: int
    height: int
    fps: float
    duration: float


@dataclass(frozen=True)
class Frame:
    """Ein dekodiertes Einzelbild.

    ``index`` zaehlt die **ausgewerteten** Bilder ab 0, ``source_index`` die
    dekodierten innerhalb dieses Reader-Laufs/Seeks (None: unbekannt).
    ``timestamp`` ist Medienzeit in Sekunden, ``dt`` der Abstand zum vorigen
    ausgewerteten Bild. timestamp_origin unterscheidet Quell-PTS, Schaetzung
    und nicht spezifizierte Herkunft. Keine UTC- oder globale Frame-Garantie.
    """

    index: int
    timestamp: float
    image: np.ndarray  # (H, W, 3), uint8, RGB
    source_index: int | None = None
    dt: float = 0.0
    context: SourceContext | None = None
    timestamp_origin: str = "unspecified"

    def reference(self, context: SourceContext | None = None) -> FrameContext:
        if context is not None and self.context is not None and context != self.context:
            raise ValueError("frame belongs to a different source/run")
        height, width = self.image.shape[:2]
        return FrameContext(self.context or context, self.timestamp, self.index,
                            self.source_index, width, height, self.timestamp_origin)


def _require(tool: str) -> None:
    if shutil.which(tool) is None:
        raise VideoError(
            f"'{tool}' wurde nicht gefunden. race-vision benutzt ffmpeg zum "
            f"Dekodieren und Kodieren (unter Debian/Ubuntu: apt install ffmpeg)."
        )


def _parse_rate(value: str | None) -> float:
    """Wandelt eine ffprobe-Bildrate ('30000/1001') in eine Zahl."""
    if not value:
        return 0.0
    if "/" in value:
        num, _, den = value.partition("/")
        try:
            num_f, den_f = float(num), float(den)
        except ValueError:
            return 0.0
        return num_f / den_f if den_f else 0.0
    try:
        return float(value)
    except ValueError:
        return 0.0


def probe_video(path: str, input_args: tuple[str, ...] = (), timeout: float | None = None) -> VideoInfo:
    """Liest Breite, Hoehe, mittlere Bildrate und Laufzeit mit ``ffprobe``.

    ``input_args`` are ffmpeg input options placed before the input (e.g. for
    RTSP); a live stream has no duration (0.0).
    """
    _require(FFPROBE)
    cmd = [
        FFPROBE, "-v", "error", *input_args,
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,avg_frame_rate,r_frame_rate",
        "-show_entries", "format=duration",
        "-of", "json", path,
    ]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise VideoError(f"ffprobe: no answer from '{path}' within {timeout:.0f} s") from None
    if out.returncode != 0:
        raise VideoError(f"ffprobe konnte '{path}' nicht lesen:\n{out.stderr.strip()}")
    data = json.loads(out.stdout)
    if not data.get("streams"):
        raise VideoError(f"'{path}' enthaelt keine Videospur.")
    stream = data["streams"][0]

    # Die vorhandenen Aufnahmen sind Mitschnitte eines Streams: r_frame_rate ist
    # dort haeufig ein gerundeter Nennwert, avg_frame_rate die tatsaechliche
    # mittlere Bildrate. Deshalb hat avg_frame_rate Vorrang.
    fps = _parse_rate(stream.get("avg_frame_rate")) or _parse_rate(stream.get("r_frame_rate"))
    if fps <= 0:
        raise VideoError(f"Bildrate von '{path}' konnte nicht bestimmt werden.")

    duration = data.get("format", {}).get("duration")
    try:
        duration = float(duration) if duration else 0.0
    except ValueError:            # live streams report "N/A"
        duration = 0.0
    return VideoInfo(
        path=path,
        width=int(stream["width"]),
        height=int(stream["height"]),
        fps=fps,
        duration=duration,
    )


def measure_frame_intervals(
    path: str, start: float = 0.0, duration: float = 10.0
) -> list[float]:
    """Misst die tatsaechlichen Bildabstaende eines Abschnitts.

    Rein diagnostisch: damit laesst sich belegen, ob eine Quelle konstant
    getaktet ist oder nicht.
    """
    _require(FFPROBE)
    cmd = [
        FFPROBE, "-v", "error", "-select_streams", "v:0",
        "-read_intervals", f"{start:.3f}%+{duration:.3f}",
        "-show_entries", "frame=pts_time", "-of", "csv=p=0", path,
    ]
    out = subprocess.run(cmd, capture_output=True, text=True)
    times = []
    for line in out.stdout.splitlines():
        line = line.strip().rstrip(",")
        if not line:
            continue
        try:
            times.append(float(line))
        except ValueError:
            continue
    times.sort()
    return [b - a for a, b in zip(times, times[1:])]


class Cadence:
    """Entscheidet anhand der Uhr, welches Bild ausgewertet wird.

    ``rate`` ist die Wunschfrequenz in Hertz; ``0`` heisst "jedes Bild". Die
    Entscheidung faellt ueber den echten Zeitstempel, nicht ueber einen
    Bildzaehler. Nach einer Luecke wird nichts nachgeholt: die verlorene Zeit
    ist verloren, und ein Schwall Bilder hintereinander wuerde dem Tracker nur
    unnatuerlich kurze Zeitschritte vorsetzen.
    """

    def __init__(self, rate: float) -> None:
        self.rate = max(0.0, float(rate))
        self.period = 1.0 / self.rate if self.rate > 0 else 0.0
        self._next_due: float | None = None

    def accept(self, timestamp: float) -> bool:
        if self._next_due is None:
            self._next_due = timestamp
        elif timestamp < self._next_due:
            return False

        if self.period > 0:
            self._next_due += self.period
            if self._next_due <= timestamp:
                self._next_due = timestamp + self.period
        else:
            self._next_due = timestamp
        return True


class FrameReader:
    """Liefert die auszuwertenden Bilder eines Videoabschnitts als RGB-Arrays.

    ``cadence`` ist die gewuenschte Auswertefrequenz in Hertz. ``None`` oder
    ``0`` bedeutet: jedes dekodierte Bild wird ausgewertet.

    Dekodiert wird immer vollstaendig -- das kostet fast nichts (rund 500 Bilder
    je Sekunde) und ist der einzige Weg, die echten Zeitstempel zu sehen. Die
    Auswahl trifft danach die Uhr, nicht ein Bildzaehler: ein Bild wird
    herausgegeben, sobald sein Zeitstempel den naechsten faelligen Zeitpunkt
    erreicht hat. Faellt die Quelle kurz aus, wird nichts nachgeholt.
    """

    def __init__(
        self,
        info: VideoInfo,
        start: float = 0.0,
        duration: float | None = None,
        cadence: float | None = None,
        context: SourceContext | None = None,
        input_args: tuple[str, ...] = (),
        pts_offset: float = 0.0,
    ) -> None:
        _require(FFMPEG)
        self.info = info
        self.context = context
        # ffmpeg input options before '-i', e.g. RTSP transport and socket timeout for a live source.
        self.input_args = tuple(input_args)
        self.pts_offset = float(pts_offset)
        self.start = max(0.0, float(start))
        self.duration = float(duration) if duration else None
        self.cadence = float(cadence) if cadence else 0.0
        if self.cadence < 0:
            raise VideoError("Detection Cadence darf nicht negativ sein.")

        # Wird beim Durchlauf gefuellt, damit der Bericht Quelle und Auswertung
        # auseinanderhalten kann.
        self.decoded = 0
        self.yielded = 0
        self.source_first_time = 0.0
        self.source_last_time = 0.0

    @property
    def frame_bytes(self) -> int:
        return self.info.width * self.info.height * 3

    def _command(self) -> list[str]:
        # '-v info' ist noetig, weil showinfo auf der Info-Ebene protokolliert.
        cmd = [FFMPEG, "-v", "info", "-nostdin", "-copyts", *self.input_args]
        if self.start > 0:
            cmd += ["-ss", f"{self.start:.3f}"]
        cmd += ["-i", self.info.path]
        # Bewusst kein '-t': die Laenge wird ueber die echten Zeitstempel
        # begrenzt, sonst zaehlen showinfo und Ausgabe unterschiedlich weit.
        cmd += [
            "-map", "0:v:0",
            "-vf", "showinfo",
            "-fps_mode", "passthrough",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ]
        return cmd

    def __iter__(self) -> Iterator[Frame]:
        size = self.frame_bytes
        end = self.pts_offset + self.start + self.duration if self.duration else None

        proc = subprocess.Popen(
            self._command(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            bufsize=64 * 1024 * 1024,
        )
        assert proc.stdout is not None and proc.stderr is not None

        stamps: "queue.Queue[float]" = queue.Queue()
        log_tail: list[str] = []

        def pump_stderr() -> None:
            for raw in proc.stderr:  # type: ignore[union-attr]
                line = raw.decode("utf-8", "replace")
                match = _PTS_RE.search(line)
                if match:
                    try:
                        stamps.put(float(match.group(1)))
                    except ValueError:
                        stamps.put(float("nan"))
                elif len(log_tail) < 40:
                    log_tail.append(line.rstrip())

        pump = threading.Thread(target=pump_stderr, daemon=True)
        pump.start()

        self.decoded = 0
        self.yielded = 0
        index = 0
        clock = Cadence(self.cadence)
        previous = None
        try:
            while True:
                raw = proc.stdout.read(size)
                if len(raw) < size:
                    break
                try:
                    timestamp = stamps.get(timeout=30.0)
                except queue.Empty:  # pragma: no cover - nur bei ffmpeg-Fehler
                    raise VideoError(
                        "ffmpeg lieferte Bilder ohne Zeitstempel. "
                        "Unterstuetzt dieses ffmpeg den Filter 'showinfo'?"
                    )
                timestamp_origin = "source_pts"
                if not math.isfinite(timestamp):
                    timestamp = self.pts_offset + self.start + self.decoded / max(self.info.fps, 1e-6)
                    timestamp_origin = "estimated"

                source_index = self.decoded
                self.decoded += 1
                if self.decoded == 1:
                    self.source_first_time = timestamp
                self.source_last_time = timestamp

                if end is not None and timestamp >= end:
                    break

                if not clock.accept(timestamp):
                    continue

                image = np.frombuffer(raw, dtype=np.uint8).reshape(
                    self.info.height, self.info.width, 3
                )
                dt = 0.0 if previous is None else timestamp - previous
                previous = timestamp
                self.yielded += 1

                yield Frame(
                    index=index,
                    timestamp=timestamp,
                    image=image,
                    source_index=source_index,
                    dt=dt,
                    context=self.context,
                    timestamp_origin=timestamp_origin,
                )
                index += 1
        finally:
            if proc.stdout is not None:
                try:
                    proc.stdout.close()
                except OSError:  # pragma: no cover
                    pass
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:  # pragma: no cover
                    proc.kill()
                    proc.wait()
            pump.join(timeout=5)
            if proc.stderr is not None:
                try:
                    proc.stderr.close()
                except OSError:  # pragma: no cover
                    pass
            # Ein abgebrochener Lesevorgang ist der Normalfall; nur ein echter
            # Fehler ohne ein einziges geliefertes Bild soll auffallen.
            if self.decoded == 0 and proc.returncode not in (0, None):
                raise VideoError(
                    "ffmpeg konnte nicht dekodieren:\n" + "\n".join(log_tail[-12:])
                )

    @property
    def measured_fps(self) -> float:
        """Tatsaechlich beobachtete Quellbildrate des gelesenen Abschnitts."""
        span = self.source_last_time - self.source_first_time
        return (self.decoded - 1) / span if span > 0 and self.decoded > 1 else 0.0


class FrameWriter:
    """Schreibt RGB-Bilder ueber ``ffmpeg`` in eine H.264-Datei.

    ``+faststart`` sorgt dafuer, dass das Ergebnis im Sichtungswerkzeug unter
    ``review/`` sofort durchsuchbar ist.
    """

    def __init__(self, path: str, width: int, height: int, fps: float, crf: int = 20) -> None:
        _require(FFMPEG)
        self.path = path
        cmd = [
            FFMPEG, "-v", "error", "-nostdin", "-y",
            "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{width}x{height}", "-r", f"{max(fps, 1.0):.6f}",
            "-i", "-",
            "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            path,
        ]
        self._proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE
        )

    def write(self, image: np.ndarray) -> None:
        assert self._proc.stdin is not None
        self._proc.stdin.write(np.ascontiguousarray(image, dtype=np.uint8).tobytes())

    def close(self) -> None:
        if self._proc.stdin is not None:
            self._proc.stdin.close()
        err = self._proc.stderr.read().decode("utf-8", "replace") if self._proc.stderr else ""
        self._proc.wait()
        if self._proc.stderr is not None:
            self._proc.stderr.close()
        if self._proc.returncode not in (0, None):
            raise VideoError(f"ffmpeg konnte '{self.path}' nicht schreiben:\n{err.strip()}")

    def __enter__(self) -> "FrameWriter":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
