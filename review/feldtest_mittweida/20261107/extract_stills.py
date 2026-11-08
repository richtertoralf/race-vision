#!/usr/bin/env python3
"""Extract one still per sighting-worklist item from the local MediaMTX
recording, with the recorded person box / OCR region drawn in. Output stays
local (person images are never versioned).

Usage (repository root):
    python3 review/feldtest_mittweida/20261107/extract_stills.py \
        ~/race-vision-data/feldtest_mittweida/20261107 \
        /var/lib/mediamtx/recordings/course-live \
        ~/race-vision-data/feldtest_mittweida/20261107/frames

Reads sighting-worklist.json next to this script, the run files under
<protocol>/runs/<run_id>/ and writes <frames>/<run>-T<track>-<kind>.jpg plus
stills-index.json. Requires ffmpeg.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def nearest(rows, key, target):
    return min(rows, key=lambda r: abs(r[key] - target)) if rows else None


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    protocol, recordings, frames = (Path(a).expanduser() for a in sys.argv[1:4])
    frames.mkdir(parents=True, exist_ok=True)
    worklist = json.loads((HERE / "sighting-worklist.json").read_text(encoding="utf-8"))
    cache: dict[str, dict] = {}
    index = []
    for item in worklist:
        rid, tid = item["run_id"], item["track_id"]
        if rid not in cache:
            run = protocol / "runs" / rid
            cache[rid] = {"attempts": load_jsonl(run / "attempts.jsonl"),
                          "readings": [e for e in load_jsonl(run / "events.jsonl") if e["type"] == "bib_reading"],
                          "capture": load_jsonl(run / "capture.jsonl")}
        data = cache[rid]
        rec = item.get("recording")
        if not rec:
            index.append({**item, "still": None, "note": "no recording position"})
            continue
        boxes = []
        if item["kind"] == "plausible":
            reads = [e for e in data["readings"] if e["track_id"] == tid]
            read = nearest(reads, "media_time", item["media_time"])
            atts = [a for a in data["attempts"] if a["track_id"] == tid]
            att = min(atts, key=lambda a: abs(a["frame"]["timestamp"] - (read["media_time"] if read else item["media_time"]))) if atts else None
            if att:
                boxes.append((att["person_bbox"], "green"))
                boxes.append((att["crop_bbox"], "yellow"))
            if read:
                boxes.append((read["region"], "red"))
                # position the still at the reading moment, not at the later plausible decision
                shift = read["media_time"] - item["media_time"]
                rec = {"file": rec["file"], "offset_s": round(rec["offset_s"] + shift, 3)}
        else:
            samples = [(row["media_time"], row["decisions"][str(tid)]) for row in data["capture"] if str(tid) in row["decisions"]]
            if samples:
                mt, d = min(samples, key=lambda s: abs(s[0] - item["media_time"]))
                x, y = d["point"]
                boxes.append(([x * 1280 - 60, y * 720 - 150, x * 1280 + 60, y * 720 + 150], "green"))
                rec = {"file": rec["file"], "offset_s": round(rec["offset_s"] + (mt - item["media_time"]), 3)}
        draw = ",".join(f"drawbox=x={int(b[0])}:y={int(b[1])}:w={int(b[2]-b[0])}:h={int(b[3]-b[1])}:color={c}@0.9:t=3" for b, c in boxes)
        label = f"{rid[:8]} T{tid} {item.get('number') or '-'} {item['relevance_final']} {item['kind']}"
        vf = (draw + "," if draw else "") + f"drawtext=text='{label}':x=10:y=10:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6"
        out = frames / f"{rid[:8]}-T{tid}-{item['kind']}.jpg"
        cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", f"{max(0, rec['offset_s']):.3f}", "-i", str(recordings / rec["file"]),
               "-frames:v", "1", "-vf", vf, "-q:v", "3", str(out)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        ok = proc.returncode == 0 and out.exists()
        index.append({**item, "recording_used": rec, "still": out.name if ok else None, "boxes": len(boxes),
                      "error": proc.stderr.strip()[-200:] if not ok else None})
        print("ok " if ok else "ERR", out.name, rec["file"], rec["offset_s"])
    (frames / "stills-index.json").write_text(json.dumps(index, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("stills:", sum(1 for i in index if i.get("still")), "of", len(index))
    return 0


if __name__ == "__main__":
    sys.exit(main())
