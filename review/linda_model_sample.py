#!/usr/bin/env python3
"""Freeze model-blind video frames on a time grid, away from old diagnostic moments."""

from __future__ import annotations

import argparse
import bisect
import hashlib
import io
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def select_times(old_times, duration=6600, stride=120, start=60, guard=30):
    return [t for t in range(start, duration, stride) if all(abs(t - old) > guard for old in old_times)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video-index", type=Path, required=True)
    parser.add_argument("--old-cases", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("output must be new")
    index = json.loads(args.video_index.read_text())
    old = json.loads(args.old_cases.read_text())
    anchors = select_times([r["event"]["media_time"] for r in old])
    bases = [datetime.strptime(r["name"][:-4], "%Y-%m-%d_%H-%M-%S-%f").replace(tzinfo=timezone.utc).timestamp() for r in index]
    # Existing audited mapping: source index zero corresponds to global video frame 479.
    origin = bases[0] + index[0]["pts"][479]
    args.out.mkdir(parents=True)
    frames = []
    for n, media in enumerate(anchors, 1):
        absolute = origin + media
        part = max(0, bisect.bisect_right(bases, absolute) - 1)
        local = bisect.bisect_left(index[part]["pts"], absolute - bases[part])
        local = min(local, len(index[part]["pts"]) - 1)
        pts = index[part]["pts"][local]
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{pts:.6f}",
              "-i", index[part]["path"], "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"])
        name = f"N{n:03d}"
        image = Image.open(io.BytesIO(raw)).convert("RGB")
        image.save(args.out / f"{name}-frame.png")
        frames.append({"frame_id": name, "media_time": media, "video_file": index[part]["name"],
                       "video_pts_s": pts, "video_local_frame_index": local,
                       "png_sha256": hashlib.sha256((args.out / f"{name}-frame.png").read_bytes()).hexdigest()})
    manifest = {"schema": "racevision.linda_model_blind_sample/1", "selection": {
        "start_s": 60, "stride_s": 120, "end_exclusive_s": 6600, "old_case_guard_s": 30,
        "method": "All eligible time-grid frames, no OCR/model output used. Human object selection follows before inference.",
        "limits": "Time separation does not certify different physical people; single-camera same-event diagnostic extension, not an external holdout."},
        "source_old_cases_sha256": hashlib.sha256(args.old_cases.read_bytes()).hexdigest(),
        "source_video_index_sha256": hashlib.sha256(args.video_index.read_bytes()).hexdigest(),
        "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "frames": frames}
    (args.out / "selection.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    for start in range(0, len(frames), 6):
        sheet = Image.new("RGB", (1280, 1170), "#202020")
        draw = ImageDraw.Draw(sheet)
        for i, row in enumerate(frames[start:start+6]):
            image = Image.open(args.out / f"{row['frame_id']}-frame.png").resize((640, 360))
            x, y = i % 2 * 640, i // 2 * 390
            sheet.paste(image, (x, y+30))
            draw.text((x+6, y+4), f"{row['frame_id']}  media {row['media_time']} s", fill="white", font=font)
        sheet.save(args.out / f"blind-sheet-{start // 6 + 1:02d}.jpg", quality=96)
    print(json.dumps({"sampled_frames": len(frames), "anchors": anchors}))


if __name__ == "__main__":
    main()
