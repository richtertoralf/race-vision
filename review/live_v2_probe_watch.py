#!/usr/bin/env python3
"""Bound a technical probe and preserve its final API snapshot and unlabelled metrics."""
import argparse
import json
import os
import signal
import time
from pathlib import Path
from urllib.request import urlopen

REPO = Path(__file__).resolve().parent.parent


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory',type=Path,required=True)
    parser.add_argument('--seconds',type=float,default=600)
    args=parser.parse_args()
    directory=args.directory
    process=json.loads((directory/'process.json').read_text())
    recorder=json.loads((directory/'recorder_process.json').read_text())
    status_path=REPO/'experiments/live-v2/status.json'
    def update(**values):
        state=json.loads(status_path.read_text());state.update(updated_at=time.time(),**values)
        temp=status_path.with_suffix('.pending');temp.write_text(json.dumps(state,indent=2)+'\n');temp.replace(status_path)
    def signal_owned(pid,needle):
        path=Path(f'/proc/{pid}/cmdline')
        if path.exists() and needle in path.read_bytes().decode(errors='replace'):
            os.kill(pid,signal.SIGTERM)
    last_success=time.monotonic()
    run_id=None
    error=None
    try:
        while True:
            try:
                with urlopen('http://127.0.0.1:8782/api/v1/status',timeout=3) as response:
                    state=json.load(response)
                last_success=time.monotonic()
                run=state['source']['run_id']
                if run_id is None:run_id=run
                if run_id and run!=run_id:raise RuntimeError('source reconnected during probe')
                checkpoint=directory/'api/recorder_status.json'
                if checkpoint.exists():
                    recorded=json.loads(checkpoint.read_text())
                    if recorded.get('phase')=='error' and ('gap' in recorded.get('last_error','') or 'discontinuity' in recorded.get('last_error','')):
                        raise RuntimeError(recorded['last_error'])
                update(phase='technical_finish_v7_probe',run_id=run,live_edge=state['source']['live_edge'],latest_telemetry=state.get('telemetry'))
                if (state['source']['live_edge'] or 0)>=args.seconds:break
            except RuntimeError:raise
            except Exception as exc:
                if time.monotonic()-last_success>90:raise RuntimeError(f'API unavailable: {exc}') from exc
            time.sleep(5)
    except Exception as exc:
        error=str(exc)
    finally:
        signal_owned(process['pid'],'live_v2_run.py')
        # Keep the recorder alive while the service saves the final live API responses.
        for _ in range(120):
            path=Path(f"/proc/{process['pid']}/cmdline")
            if not path.exists() or not path.read_bytes():break
            time.sleep(1)
        else:error=error or 'service did not stop within 120 seconds'
        signal_owned(recorder['pid'],'live_v2_record.py')
    from live_v2_supervise import summarize
    result=summarize(directory)
    result.update(error=error,probe=True,ground_truth_requested=False,
                  scope='technical probe after warmup; no complete verified loop')
    (directory/'probe_complete.json').write_text(json.dumps(result,indent=2)+'\n')
    update(phase='technical_probe_error' if error else 'technical_probe_complete_awaiting_review',probe_result=result)
    with (REPO/'experiments/live-v2/progress.jsonl').open('a') as handle:
        handle.write(json.dumps({'wall_time':time.time(),'action':'technical_probe_finished','attempt':directory.name,**result})+'\n')
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
