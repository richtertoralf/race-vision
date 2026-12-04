#!/usr/bin/env python3
"""Run one test variant with lossless per-analysis geometry (docs/LIVE_TEST_V2.md)."""
import argparse
import base64
import hashlib
import json
import logging
import signal
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from racevision.live import LiveService, default_tracking
from racevision.live_config import load
from racevision.bib_track import Aggregation
from racevision.doctr_reader import DoctrSpotter
from live_v2_variants import Exact2, V7


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--variant', choices=['baseline', 'v7-v3', 'v7-exact2',
                        'finish-baseline', 'finish-v7-v3', 'finish-v7-exact2'], required=True)
    parser.add_argument('--allow-configured-threads', action='store_true',
                        help='Use the configured CPU thread count for a separate experiment')
    args = parser.parse_args()
    config = load(args.config)
    if config.analysis.device != 'cpu' or (config.analysis.threads != 6 and not args.allow_configured_threads):
        parser.error('pre-registered setup requires cpu and 6 threads')
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')
    detector, tracker = default_tracking('cpu', config.analysis.threads if args.allow_configured_threads else 6)
    extractor = DoctrSpotter() if args.variant in ('baseline', 'finish-baseline') else V7()
    service = LiveService(config, detector=detector, tracker_factory=tracker, extractor=extractor)
    aggregation = Exact2() if args.variant.endswith('v7-exact2') else Aggregation()
    service.aggregation = service.state.aggregation = aggregation
    directory = Path(config.storage.dir)
    directory.mkdir(parents=True, exist_ok=True)
    monitor_files = ['racevision/monitor.py', 'racevision/live.py', 'review/live_v2_run.py']
    (directory / 'monitor_provenance.json').write_text(json.dumps({
        'prepared_wall': time.time(), 'scope': 'monitor observability update; inference rules unchanged',
        'sha256': {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
                   for name in monitor_files}}, indent=2)+'\n')
    if args.variant.startswith('finish-'):
        import racevision.live as live_module
        from live_v2_finish import FinishWindowFlow
        class RecordedFinishFlow(FinishWindowFlow):
            def __init__(self, *a, **kw):
                super().__init__(*a, **kw)
                def record(t, edge, decisions):
                    with (directory / 'selection.jsonl').open('a') as output:
                        output.write(json.dumps({'wall_time': time.time(), 'run_id': service.run_id,
                            'media_time': t, 'known_at': edge, 'decisions': decisions}) + '\n')
                self.selection_log = record
                if service.monitor is not None:
                    from racevision.scene import Scene
                    from live_v2_finish import CORRIDOR
                    scene = service.scene
                    if scene is not None:
                        service.monitor.scene = Scene(scene.name, scene.zones + (CORRIDOR,), scene.lines)
        live_module.BibFlow = RecordedFinishFlow
    destination = directory / 'analysis_frames.jsonl'
    if destination.exists():
        parser.error('storage already contains analysis frames; use a fresh attempt directory')
    original_observe = service.state.observe
    original_run_once = service.run_once
    with destination.open('x', buffering=1) as sink:
        def observe(run_id, t, observations, edge):
            original_observe(run_id, t, observations, edge)
            row = {'wall_time': time.time(), 'run_id': run_id, 'media_time': t, 'known_at': edge,
                   'variant': args.variant, 'observations': [o.to_dict() for o in observations]}
            sink.write(json.dumps(row) + '\n')
        service.state.observe = observe
        def run_once(info):
            # Save analysis image signatures via the detector, which receives each real input frame.
            original_detect = service.detector.detect_batch
            def detect(images):
                image = images[0]
                from PIL import Image
                signature = Image.fromarray(image).resize((32, 18)).tobytes()
                with (directory / 'image_signatures.jsonl').open('a') as signatures:
                    signatures.write(json.dumps({'wall_time': time.time(), 'run_id': service.run_id,
                                                 'pixels_b64': base64.b64encode(signature).decode(),
                                                 'analysis_index': service.analysed_frames,
                                                 'sha256': hashlib.sha256(signature).hexdigest()}) + '\n')
                return original_detect(images)
            service.detector.detect_batch = detect
            try:
                return original_run_once(info)
            finally:
                service.detector.detect_batch = original_detect
                if service.stop.is_set() and service.api_server is not None:
                    # Capture the final API state while run_ended is available and HTTP still serves.
                    from urllib.request import urlopen
                    from urllib.parse import urlencode
                    checkpoint = directory.parent / 'api/recorder_status.json'
                    cursor = json.loads(checkpoint.read_text()).get('cursor') if checkpoint.exists() else None
                    base = f'http://127.0.0.1:{config.api.port}/api/v1/'
                    with (directory / 'api_shutdown.jsonl').open('a', buffering=1) as final:
                        def save(endpoint):
                            with urlopen(base + endpoint, timeout=5) as response:
                                payload = json.load(response)
                            final.write(json.dumps({'wall_time': time.time(), 'run_id': service.run_id,
                                'media_time': service.slot.edge, 'endpoint': endpoint, 'payload': payload})+'\n')
                            return payload
                        while True:
                            query = {'limit': 10000}
                            if cursor:
                                query['since'] = cursor
                            result = save('events?' + urlencode(query))
                            if result['gap'] or result['reset']:
                                raise RuntimeError('final API event gap/reset')
                            cursor = result['next']
                            if not result['more']:
                                break
                        for endpoint in ('status', 'runs', 'telemetry?seconds=3600', 'tracks?state=all'):
                            result = save(endpoint)
                            if endpoint.startswith('tracks'):
                                for track in result['tracks']:
                                    save(f"tracks/{track['track_id']}?run_id={track['run_id']}")
        service.run_once = run_once
        def stop(signum, frame):
            logging.info('test stop signal %s', signum)
            service.stop.set()
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, stop)
        return service.serve()


if __name__ == '__main__':
    raise SystemExit(main())
