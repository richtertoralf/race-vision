"""Media helpers shared by the live service and the review server.

Standard library only: the review server loads this file directly (without the
racevision package, whose import pulls in the models). One place for HTTP byte
ranges, ffprobe and single JPEG stills.
"""
from __future__ import annotations

import json
import mimetypes
import re
import subprocess
from fractions import Fraction
from pathlib import Path

RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")
CHUNK = 256 * 1024


def parse_range(header: str | None, size: int) -> tuple[int, int, bool]:
    """Byte range of a Range header as (start, end, partial); ValueError if unsatisfiable."""
    if not header:
        return 0, size - 1, False
    match = RANGE_RE.fullmatch(header.strip())
    if not match or not any(match.groups()):
        raise ValueError("invalid range")
    first, last = match.groups()
    if first:
        start, end = int(first), min(int(last), size - 1) if last else size - 1
    else:
        suffix = int(last)
        if suffix <= 0:
            raise ValueError("empty suffix range")
        start, end = max(0, size - suffix), size - 1
    if start >= size or start > end:
        raise ValueError("range outside file")
    return start, end, True


def send_file(handler, path: Path, head: bool = False, content_type: str | None = None) -> None:
    """Answer a GET/HEAD on a BaseHTTPRequestHandler with the file, supporting byte ranges (200/206/416)."""
    with path.open("rb") as source:
        size = path.stat().st_size
        try:
            start, end, partial = parse_range(None if head else handler.headers.get("Range"), size)
        except ValueError:
            handler.send_response(416)
            handler.send_header("Content-Range", f"bytes */{size}")
            handler.send_header("Content-Length", "0")
            handler.end_headers()
            return
        handler.send_response(206 if partial else 200)
        handler.send_header("Content-Type", content_type or mimetypes.guess_type(path.name)[0] or "application/octet-stream")
        handler.send_header("Content-Length", str(max(0, end - start + 1)))
        handler.send_header("Accept-Ranges", "bytes")
        handler.send_header("Cache-Control", "no-store")
        handler.send_header("X-Content-Type-Options", "nosniff")
        if partial:
            handler.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        handler.end_headers()
        if head:
            return
        source.seek(start)
        remaining = end - start + 1
        try:
            while remaining > 0:
                block = source.read(min(CHUNK, remaining))
                if not block:
                    break
                handler.wfile.write(block)
                remaining -= len(block)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass  # the browser seeks elsewhere and drops the running answer


def probe(path: Path, *extra: str, timeout: float = 15) -> dict:
    """ffprobe JSON of a file: format and streams by default, or the given ffprobe options."""
    args = list(extra) or ["-show_streams", "-show_format"]
    run = subprocess.run(["ffprobe", "-v", "error", *args, "-of", "json", str(path)],
                         capture_output=True, text=True, timeout=timeout, check=True)
    return json.loads(run.stdout)


def number(value, default: float = 0.0) -> float:
    """ffprobe number or fraction ("30000/1001") as float; default for missing or invalid values."""
    try:
        result = float(Fraction(str(value)))
    except (ValueError, ZeroDivisionError):
        return default
    return result if result == result and abs(result) != float("inf") else default


def still_jpeg(path: Path, seconds: float, width: int = 1280, timeout: float = 30) -> bytes:
    """One JPEG frame at the given second, scaled to the width."""
    return subprocess.check_output(["ffmpeg", "-v", "error", "-ss", str(seconds), "-i", str(path), "-frames:v", "1",
                                    "-vf", f"scale={width}:-2", "-f", "image2pipe", "-vcodec", "mjpeg", "-"],
                                   timeout=timeout)
