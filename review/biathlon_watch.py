"""Durable three-minute reports, disk guards and bounded owned test lifetime."""
import argparse,json,os,signal,shutil,time
from pathlib import Path
from urllib.request import urlopen


def write(path,data):
    tmp=path.with_suffix('.pending');tmp.write_text(json.dumps(data,indent=2)+'\n');tmp.replace(path)


def alive(pid):return bool(pid and Path(f'/proc/{pid}').exists())


def owned_stop(pid,root,token,sig):
    if not alive(pid):return
    cmd=Path(f'/proc/{pid}/cmdline').read_bytes()
    if bytes(str(root),'utf8') not in cmd or bytes(token,'utf8') not in cmd:raise ValueError('Refuse to signal unrelated process')
    os.kill(pid,sig)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);args=p.parse_args();root=args.root;last_report=0;low_fps=None;old_queue=None
    while True:
        state=json.loads((root/'status.json').read_text());free=shutil.disk_usage(root).free/2**30;now=time.time();capture=json.loads((root/'capture.json').read_text())
        if free<3 and alive(capture['pid']):owned_stop(capture['pid'],root,'ffmpeg',signal.SIGINT);state['capture_disk_guard_triggered']=True
        status=None
        try:
            status=json.load(urlopen('http://127.0.0.1:8785/api/v1/status',timeout=3));state['phase']='running' if state.get('phase') not in ('restarting','stopping') else state['phase'];state['last_success_wall']=now
        except Exception as exc:state['last_poll_error']=str(exc)
        if status:
            telemetry=status.get('telemetry',{});edge=status['source'].get('live_edge') or 0;fps=telemetry.get('analysis',{}).get('fps',0);age=telemetry.get('jobs',{}).get('oldest_pending_s') or 0
            low_fps=(low_fps or now) if edge>45 and fps<2 else None;old_queue=(old_queue or now) if age>3 else None
            state['adaptation_attention']={'low_fps_over_60_s':bool(low_fps and now-low_fps>=60),'queue_age_over_3_s_for_30_s':bool(old_queue and now-old_queue>=30)}
            state['current']={'wall_time':now,'media_time':edge,'run_id':status['source']['run_id'],'analysis_fps':fps,'pending_jobs':telemetry.get('jobs',{}).get('pending'),'oldest_pending_s':age,'free_gib':free,'experiment':status.get('experiment')}
            if now-last_report>=180:
                row={'wall_time':now,'variant':state['variant'],**state['current'],'reader_service_s':telemetry.get('jobs',{}).get('service_s'),'job_outcomes':telemetry.get('jobs',{}).get('outcomes'),'scope':'Technical report; no measured recognition accuracy'}
                with (root/'progress.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')
                with (root/'progress.md').open('a') as f:f.write(f"\n{time.strftime('%Y-%m-%d %H:%M:%S UTC',time.gmtime(now))}: {state['variant']}, media {edge:.1f}s, fps {fps:.2f}, queue age {age:.2f}s, free {free:.2f}GiB. No human accuracy reference yet.\n")
                last_report=now
        else:edge=0
        reason=None
        if state.get('phase') not in ('restarting','prepared'):
            if edge>=state['target_media_s']:reason='planned_media_duration'
            elif now-state['started_wall']>=state['max_wall_s']:reason='planned_wall_limit'
            elif free<2:reason='disk_guard'
            elif not alive(state['service_pid']):reason='service_exited'
            elif now-state.get('last_success_wall',state['started_wall'])>180:reason='api_unavailable'
        if reason:
            state.update(phase='stopping',stop_reason=reason);write(root/'status.json',state)
            owned_stop(state['service_pid'],root,'biathlon_run.py',signal.SIGTERM)
            for _ in range(120):
                if not alive(state['service_pid']):break
                time.sleep(.5)
            if alive(state['service_pid']):
                state.update(phase='stop_incomplete',error='Owned service did not terminate; no hard kill');write(root/'status.json',state);return
            (root/state['variant']/'recorder.stop').touch();owned_stop(capture['pid'],root,'ffmpeg',signal.SIGINT)
            state.update(phase='closed',stopped_wall=time.time());write(root/'status.json',state);return
        write(root/'status.json',state);time.sleep(10)


if __name__=='__main__':main()
