#!/usr/bin/env python3
"""Render a verified original loop with causal live knowledge, without inference."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from racevision.monitor import TrackLabel, render
from racevision.video import FrameReader, FrameWriter, probe_video


def jsonl(path):
    with Path(path).open() as handle:
        return [json.loads(line) for line in handle if line.strip()]


def labels_at(observations, states):
    labels = []
    for obs in observations:
        bib = states.get(obs['track_id'], {})
        labels.append(TrackLabel(obs['track_id'], tuple(obs['bbox']), obs['state'],
                                 bib.get('leader'), bib.get('status', 'no_attempt')))
    return labels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--video', required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--storage', type=Path, required=True)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--loop-start', type=float, required=True,
                        help='verified run media time corresponding to first original frame')
    parser.add_argument('--delay', type=float, choices=[0, 15, 60], required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists() or args.out.with_suffix('.partial.mp4').exists():
        parser.error('output already exists')
    if args.out.resolve().is_relative_to(ROOT):
        parser.error('rendered video must live outside the repository')
    with open(args.video, 'rb') as handle:
        digest = hashlib.file_digest(handle, 'sha256').hexdigest()
    if digest != args.sha256:
        parser.error('original video SHA-256 does not match')
    frames = sorted((row for row in jsonl(args.storage / 'analysis_frames.jsonl')
                     if row['run_id'] == args.run_id), key=lambda row: row['media_time'])
    events = sorted(jsonl(args.storage / 'runs' / args.run_id / 'events.jsonl'),
                    key=lambda event: event['sequence'])
    info = probe_video(args.video)
    if info.width % 2 or info.height % 2:
        parser.error('odd original dimensions require a timestamp-preserving renderer update')
    destination = args.out.with_suffix('.partial.mp4')
    writer = FrameWriter(str(destination), info.width, info.height, info.fps)
    i = j = count = 0
    states = {}
    current = None
    first = previous = None
    try:
        for frame in FrameReader(info, cadence=0):
            if first is None:
                first = frame.timestamp
            if previous is not None and abs(frame.timestamp - previous - 1 / info.fps) > .002:
                raise ValueError('variable frame rate: refuse to silently replace source timestamps')
            previous = frame.timestamp
            t = args.loop_start + frame.timestamp - first
            k = t + args.delay
            while i < len(frames) and frames[i]['media_time'] <= t:
                current = frames[i]
                i += 1
            while j < len(events):
                event = events[j]
                if event.get('known_at') is not None and event['known_at'] > k:
                    break
                if event['type'] == 'bib_candidates_changed':
                    states[event['track_id']] = event
                j += 1
            geometry = current['observations'] if current is not None and t - current['media_time'] <= 1.5 else []
            # Never invent boxes on frames earlier than their acquisition was known.
            if current is not None and current['known_at'] > k:
                geometry = []
            labels = labels_at(geometry, states)
            writer.write(render(frame.image, labels, f'picture={t:.3f}s knowledge={k:.3f}s delay={args.delay:g}s',
                                info.width))
            count += 1
    finally:
        writer.close()
    destination.replace(args.out)
    with args.out.open('rb') as handle:
        digest = hashlib.file_digest(handle, 'sha256').hexdigest()
    args.out.with_suffix(args.out.suffix + '.manifest.json').write_text(json.dumps(
        {'video': str(args.out), 'sha256': digest, 'original_sha256': args.sha256, 'frames': count,
         'fps': info.fps, 'run_id': args.run_id, 'loop_start': args.loop_start, 'delay_s': args.delay}, indent=2) + '\n')
    print(json.dumps({'video': str(args.out), 'frames': count, 'sha256': digest}))

if __name__ == '__main__':
    main()
