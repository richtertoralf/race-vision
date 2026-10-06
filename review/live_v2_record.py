#!/usr/bin/env python3
"""Durable API cursor capture and process-tree resources, one-second cadence."""
import argparse
import json
import os
import signal
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen


def atomic_json(path, data):
    temporary = path.with_suffix('.pending')
    with temporary.open('w') as handle:
        json.dump(data, handle, indent=2)
        handle.write('\n')
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def get_json(base, endpoint):
    with urlopen(base.rstrip('/') + '/api/v1/' + endpoint, timeout=3) as response:
        return json.load(response)


def read_process(pid):
    try:
        text = Path(f'/proc/{pid}/stat').read_text()
        close = text.rindex(')')
        fields = text[close + 2:].split()
        return {'pid': pid, 'ppid': int(fields[1]), 'name': text[text.index('(') + 1:close],
                'cpu_ticks': int(fields[11]) + int(fields[12]), 'start_ticks': int(fields[19]),
                'rss_bytes': int(fields[21]) * os.sysconf('SC_PAGE_SIZE')}
    except (OSError, ValueError, IndexError):
        return None


def resource_tree(pid, previous, elapsed):
    all_rows = {}
    for path in Path('/proc').iterdir():
        if path.name.isdigit():
            row = read_process(int(path.name))
            if row:
                all_rows[row['pid']] = row
    selected = {pid}
    while True:
        added = {p for p, row in all_rows.items() if row['ppid'] in selected} - selected
        if not added:
            break
        selected.update(added)
    rows = []
    hz = os.sysconf('SC_CLK_TCK')
    for p in sorted(selected):
        if p not in all_rows:
            continue
        row = all_rows[p]
        old = previous.get(p)
        row['cpu_percent'] = None if old is None or old['start_ticks'] != row['start_ticks'] else \
            max(0, row['cpu_ticks'] - old['cpu_ticks']) / hz / elapsed * 100
        rows.append(row)
    return rows, {row['pid']: row for row in rows}


def capture_events(base, checkpoint, persist):
    """Persist complete pages before advancing the durable cursor."""
    while True:
        params = {'limit': 10000}
        if checkpoint.get('cursor'):
            params['since'] = checkpoint['cursor']
        response = get_json(base, 'events?' + urlencode(params))
        persist('events', response)
        if response['gap'] or response['reset']:
            raise RuntimeError('event gap/reset: invalidate attempt; do not hide lost events')
        last = checkpoint.get('sequence', 0)
        for event in response['events']:
            if event['sequence'] != last + 1:
                raise RuntimeError(f'event sequence discontinuity: {last} -> {event["sequence"]}')
            last = event['sequence']
        checkpoint.update(cursor=response['next'], sequence=last, epoch=response['epoch'])
        if not response['more']:
            return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--api', required=True)
    parser.add_argument('--pid', type=int, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--stop-file', type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    checkpoint_path = args.out / 'recorder_status.json'
    checkpoint = json.loads(checkpoint_path.read_text()) if checkpoint_path.exists() else {}
    handles = {}
    stopping = False
    edge = None
    run_id = None
    def stop(signum, frame):
        nonlocal stopping
        stopping = True
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, stop)
    def persist(kind, payload):
        if kind not in handles:
            handles[kind] = (args.out / f'api_{kind}.jsonl').open('a', buffering=1)
        record = {'wall_time': time.time(), 'monotonic': time.monotonic(),
                  'media_time': edge, 'run_id': run_id, 'payload': payload}
        handle = handles[kind]
        handle.write(json.dumps(record) + '\n')
        handle.flush()
        os.fsync(handle.fileno())
    previous = {}
    track_signatures = {}
    telemetry_seen = set()
    last_sample = time.monotonic()
    next_tick = last_sample
    try:
        while not stopping and not (args.stop_file and args.stop_file.exists()):
            now = time.monotonic()
            if now < next_tick:
                time.sleep(min(.1, next_tick - now))
                continue
            try:
                status = get_json(args.api, 'status')
                edge, run_id = status['source']['live_edge'], status['source']['run_id']
                persist('status', status)
                capture_events(args.api, checkpoint, persist)
                atomic_json(checkpoint_path, {**checkpoint, 'phase': 'recording', 'updated_at': time.time()})
                window = min(3600, max(3, int(time.time() - checkpoint.get('last_success_wall', time.time())) + 3))
                for endpoint in ('sources', 'runs', f'telemetry?seconds={window}', 'tracks?state=all'):
                    body = get_json(args.api, endpoint)
                    if endpoint.startswith('telemetry'):
                        rows = [row for row in body['rows'] if (row['run_id'], row['time']) not in telemetry_seen]
                        telemetry_seen.update((row['run_id'], row['time']) for row in rows)
                        body = {'rows': rows}
                    persist(endpoint.split('?')[0], body)
                    if endpoint.startswith('tracks'):
                        for track in body['tracks']:
                            key = (track['run_id'], track['track_id'])
                            signature = json.dumps(track, sort_keys=True)
                            if not track['active'] and track_signatures.get(key) == signature:
                                continue
                            track_signatures[key] = signature
                            detail = get_json(args.api, 'tracks/' + str(track['track_id']) + '?' +
                                              urlencode({'run_id': track['run_id']}))
                            persist('track_details', detail)
                if edge is not None and run_id is not None:
                    persist('lookup', get_json(args.api, 'lookup?' + urlencode(
                        {'run_id': run_id, 'media_time': edge, 'known_at': edge})))
                rows, previous = resource_tree(args.pid, previous, max(1e-6, now - last_sample))
                last_sample = now
                persist('resources', {'processes': rows})
                checkpoint['last_success_wall'] = time.time()
            except Exception as exc:
                persist('errors', {'error': str(exc), 'type': type(exc).__name__})
                checkpoint['last_error'] = str(exc)
                atomic_json(checkpoint_path, {**checkpoint, 'phase': 'error', 'updated_at': time.time()})
                if isinstance(exc, RuntimeError):
                    raise
            next_tick += 1.0
            if time.monotonic() > next_tick:
                persist('cadence', {'missed_deadline': True, 'late_s': time.monotonic() - next_tick})
                next_tick = time.monotonic() + 1.0
        # The operator stops the recorder before stopping the API, then reconciles with run files.
        capture_events(args.api, checkpoint, persist)
        atomic_json(checkpoint_path, {**checkpoint, 'phase': 'stopped', 'updated_at': time.time()})
    finally:
        for handle in handles.values():
            handle.close()

if __name__ == '__main__':
    main()
