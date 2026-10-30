#!/usr/bin/env python3
"""Continue the live-v2 sequence; preserve attempts and report unlabelled metrics."""
import json
import os
import signal
import subprocess
import time
from pathlib import Path
from urllib.request import urlopen

REPO = Path(__file__).resolve().parent.parent
ROOT = Path(os.environ.get('RACE_VISION_DATA', Path.home() / 'race-vision-data')) / 'live-v2'
STATUS = REPO / 'experiments/live-v2/status.json'
PROGRESS = REPO / 'experiments/live-v2/progress.jsonl'
SEQUENCE = [('F_A1', 'finish-v7-v3'), ('F_B', 'finish-v7-exact2'), ('F_A2', 'finish-v7-v3')]
CAPTURE = ROOT / 'capture_comparison_20261005.json'
# Coverage includes a partial cycle, a full cycle and late-result tail.
COVERAGE_S = 7960.0


def update(**values):
    state = json.loads(STATUS.read_text()) if STATUS.exists() else {}
    state.update(updated_at=time.time(), **values)
    temp = STATUS.with_suffix('.pending')
    temp.write_text(json.dumps(state, indent=2) + '\n')
    temp.replace(STATUS)


def report(action, **values):
    row = {'wall_time': time.time(), 'action': action, **values}
    with PROGRESS.open('a', buffering=1) as handle:
        handle.write(json.dumps(row) + '\n')
    print(json.dumps(row), flush=True)


def status():
    with urlopen('http://127.0.0.1:8782/api/v1/status', timeout=3) as response:
        return json.load(response)


def start(name, variant):
    directory = ROOT / name
    directory.mkdir(exist_ok=False)
    config = (ROOT / 'P1_finish_v7_v3/config.yml').read_text().replace('/P1_finish_v7_v3/storage', f'/{name}/storage')
    (directory / 'config.yml').write_text(config)
    import hashlib
    files = ['review/live_v2_run.py', 'review/live_v2_finish.py', 'review/live_v2_variants.py',
             'review/live_v2_finish_scene.json', 'docs/LIVE_TEST_V2.md']
    (directory / 'provenance.json').write_text(json.dumps({'variant': variant,
        'prepared_wall': time.time(), 'sha256': {f: hashlib.sha256((REPO/f).read_bytes()).hexdigest()
                                               for f in files}}, indent=2)+'\n')
    env = dict(os.environ, DOCTR_CACHE_DIR=str(ROOT / 'cache/doctr'),
               HF_HOME=str(ROOT / 'cache/huggingface'), PYTHONUNBUFFERED='1')
    args = [str(REPO / '.venv/bin/python'), '-B', 'review/live_v2_run.py',
            '--config', str(directory / 'config.yml'), '--variant', variant]
    with (directory / 'service.log').open('x') as log:
        process = subprocess.Popen(args, cwd=REPO, env=env, stdout=log, stderr=log, start_new_session=True)
    (directory / 'process.json').write_text(json.dumps({'pid': process.pid, 'args': args,
                                                       'variant': variant, 'started_wall': time.time()}, indent=2)+'\n')
    args = ['python3', '-B', 'review/live_v2_record.py', '--api', 'http://127.0.0.1:8782',
            '--pid', str(process.pid), '--out', str(directory / 'api'),
            '--stop-file', str(directory / 'stop_recorder')]
    with (directory / 'recorder.log').open('x') as log:
        recorder = subprocess.Popen(args, cwd=REPO, stdout=log, stderr=log, start_new_session=True)
    (directory / 'recorder_process.json').write_text(json.dumps({'pid': recorder.pid}, indent=2)+'\n')
    report('attempt_started', attempt=name, variant=variant, service_pid=process.pid)
    return directory


def summarize(directory):
    rows = []
    for path in (directory / 'storage/runs').glob('*/telemetry.jsonl'):
        with path.open() as handle:
            rows.extend(json.loads(line) for line in handle if line.strip())
    stable = [r for r in rows if r.get('live_edge') is not None and r['live_edge'] >= 30]
    def average(values):
        values = [v for v in values if v is not None]
        return sum(values)/len(values) if values else None
    events = []
    for path in (directory / 'storage/runs').glob('*/events.jsonl'):
        with path.open() as handle:
            events.extend(json.loads(line) for line in handle if line.strip())
    frames = []
    with (directory / 'storage/analysis_frames.jsonl').open() as handle:
        frames = [json.loads(line) for line in handle if line.strip()]
    gaps = [b['media_time']-a['media_time'] for a,b in zip(frames,frames[1:]) if a['run_id']==b['run_id']]
    return {'scope':'whole attempt after warmup; cycle segmentation pending verification',
            'telemetry_rows':len(stable), 'analysis_fps_mean':average(r['analysis']['fps'] for r in stable),
            'jobs_age_at_start_mean_s':average(r.get('jobs',{}).get('age_at_start_s') for r in stable),
            'queue_max':max((sum(r.get('jobs',{}).get('pending',{}).values()) for r in stable),default=0),
            'image_gaps_gt_1_5_s':sum(g>1.5 for g in gaps),
            'plausible_person_number_pairs':len({(e['run_id'],e['track_id'],e['bib']) for e in events if e['type']=='bib_plausible'}),
            'quality':'not evaluated; operator ground truth required'}


def main():
    for index,(name,variant) in enumerate(SEQUENCE):
        directory = ROOT / name
        if (directory / 'collection_complete.json').exists():
            continue
        if not directory.exists():
            directory = start(name,variant)
        procinfo = json.loads((directory / 'process.json').read_text())
        recorder_info=json.loads((directory/'recorder_process.json').read_text())
        update(phase='live_collection', current_attempt=name, service_pid=procinfo['pid'],
               recorder_pid=recorder_info['pid'], variant=variant)
        first_run = None
        last_success = time.time()
        while True:
            try:
                snapshot = status()
                run = snapshot['source']['run_id']
                edge = snapshot['source']['live_edge']
                if run and first_run is None:
                    first_run = run
                    report('source_connected', attempt=name, run_id=run)
                if first_run and run != first_run:
                    raise RuntimeError('source reconnected; invalidate and inspect instead of silently continuing')
                last_success = time.time()
                recorder_status = directory / 'api/recorder_status.json'
                if recorder_status.exists():
                    state = json.loads(recorder_status.read_text())
                    if state.get('phase') == 'error' and ('gap' in state.get('last_error','') or 'discontinuity' in state.get('last_error','')):
                        raise RuntimeError(state['last_error'])
                update(phase='live_collection', current_attempt=name, run_id=run,
                       live_edge=edge, latest_telemetry=snapshot.get('telemetry'))
                if edge is not None and edge >= COVERAGE_S:
                    break
            except RuntimeError:
                raise
            except Exception as exc:
                if time.time()-last_success > 90:
                    raise RuntimeError(f'API unavailable for 90 seconds: {exc}') from exc
            if (ROOT / 'STOP').exists():
                raise RuntimeError('operator STOP marker present')
            if subprocess.check_output(['df','--output=avail','-B1',str(ROOT)],text=True).splitlines()[-1].strip().isdigit():
                free=int(subprocess.check_output(['df','--output=avail','-B1',str(ROOT)],text=True).splitlines()[-1])
                if free < 12_000_000_000:
                    raise RuntimeError('less than 12 GB free; stop and preserve data')
            time.sleep(5)
        # Leave the recorder alive until the service has saved its final API responses.
        recorder_pid=json.loads((directory/'recorder_process.json').read_text())['pid']
        os.kill(procinfo['pid'],signal.SIGTERM)
        for _ in range(30):
            time.sleep(1)
            try: status()
            except Exception: break
        else: raise RuntimeError('service did not stop; refuse to start another variant')
        os.kill(recorder_pid,signal.SIGTERM)
        time.sleep(3)
        result=summarize(directory)
        (directory/'collection_complete.json').write_text(json.dumps(result,indent=2)+'\n')
        report('attempt_collected',attempt=name,variant=variant,**result)
        state=json.loads(STATUS.read_text());done=state.get('collected_attempts',[])
        update(collected_attempts=done+[name],phase='between_variants')
    capture=json.loads(CAPTURE.read_text())
    path=Path(f"/proc/{capture['pid']}/cmdline")
    if path.exists() and 'comparison_recordings' in path.read_bytes().decode(errors='replace'):
        os.kill(capture['pid'],signal.SIGINT)
    update(phase='collection_finished_awaiting_loop_verification_and_ground_truth')
    report('collection_finished',quality_evaluation=False)

if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        update(phase='collection_error',error=str(exc))
        report('collection_error',error=str(exc))
        # Stop only processes owned by this experiment, preserving all data.
        for path in ROOT.glob('*/process.json'):
            try:
                pid=json.loads(path.read_text())['pid']
                command=Path(f'/proc/{pid}/cmdline')
                if command.exists() and str(path.parent) in command.read_bytes().decode(errors='replace'):
                    os.kill(pid,signal.SIGTERM)
            except (OSError,ValueError): pass
        raise
