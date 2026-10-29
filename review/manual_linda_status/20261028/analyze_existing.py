"""Read existing run files; summarize selected cases without inference or source writes."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import statistics

ROOT = Path('/home/tori/race-vision-region-workbench/data/runs')
OUT = Path(__file__).resolve().parent
CASES = {
    '20261028T183739-249acc': [156],
    '20261028T183935-d1c4f7': [6, 156],
    '20261028T200600-890b51': [107, 112],
    'c2e3ad0fff7b4e30ac92e9d73e04e673': [26],
    '20261028T095819-e18bec': [19],
    '20261028T182900-a45e55': [6, 58, 61],
}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    raw = path.read_bytes()
    provenance.append({'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)})
    return [json.loads(line) for line in raw.splitlines() if line]


def stat(values):
    values = sorted(v for v in values if isinstance(v, (int, float)))
    if not values:
        return None
    return {'n': len(values), 'mean': statistics.mean(values), 'median': statistics.median(values),
            'p95': values[min(len(values)-1, int(.95*(len(values)-1)))], 'max': values[-1]}


provenance = []
summary = {}
for rid, tids in CASES.items():
    run = ROOT/rid
    events = read(run/'events.jsonl')
    attempts = read(run/'attempts.jsonl')
    jobs = read(run/'jobs.jsonl')
    capture = read(run/'capture.jsonl')
    tracks = read(run/'tracks_final.jsonl')
    telemetry = read(run/'telemetry.jsonl')
    metadata = json.loads((run/'run.json').read_text())
    executed = [j for j in jobs if j['outcome'] in ('executed', 'no_hit')]
    decisions = {(round(row['media_time'], 3), int(tid)): d for row in capture for tid, d in row['decisions'].items()}
    relevant_tracks = {tid for (_, tid), d in decisions.items() if d['relevance'] == 'relevant'}
    selected = {}
    for tid in tids:
        ev = [r for r in events if r.get('track_id') == tid]
        att = [r for r in attempts if r.get('track_id') == tid]
        js = [j for j in executed if j['track_id'] == tid]
        times = sorted({j['media_time'] for j in js})
        samples = sorted(t for (t, n) in decisions if n == tid)
        track = next((t for t in tracks if t['track_id'] == tid), None)
        duration = track['last_seen']-track['first_seen'] if track else (samples[-1]-samples[0] if len(samples)>1 else 0)
        selected[str(tid)] = {'jobs_executed': len(js), 'job_kinds': dict(Counter(j['kind'] for j in js)),
            'unique_moments': len(times), 'observed_media_span_s': duration,
            'jobs_per_observed_media_second': len(js)/duration if duration else None,
            'ocr_gaps_s': stat([b-a for a,b in zip(times,times[1:])]),
            'readings': [r for r in ev if r['type']=='bib_reading'],
            'states': [r for r in ev if r['type'] in ('bib_candidates_changed','track_identity_reset')],
            'capture_states_at_executed_jobs': dict(Counter(decisions.get((j['media_time'],tid),{}).get('relevance','missing') for j in js)),
            'track': track}
        (OUT/f'{rid}-t{tid}-attempts.json').write_text(json.dumps(att, indent=2)+'\n')
    progress=[]
    for previous,row in zip(telemetry,telemetry[1:]):
        if row['analysis']['frames']>previous['analysis']['frames']:
            progress.append(row)
    summary[rid] = {'metadata': metadata, 'selected_tracks': selected,
        'executed_jobs': len(executed), 'job_outcomes': dict(Counter(j['outcome'] for j in jobs)),
        'executed_job_capture_states': dict(Counter(decisions.get((j['media_time'],j['track_id']),{}).get('relevance','missing') for j in executed)),
        'tracks_ever_relevant': len(relevant_tracks),
        'jobs_per_ever_relevant_track': stat([sum(j['track_id']==tid for j in executed) for tid in relevant_tracks]),
        'avoided_base_final': max((r.get('avoided_base',0) for r in capture),default=0),
        'analysis_frames_max': max((r['analysis']['frames'] for r in telemetry),default=0),
        'progress_samples': len(progress),
        'progress_process_cpu_percent': stat([r['resources']['process'].get('cpu_percent') for r in progress]),
        'progress_host_cpu_percent': stat([r['resources']['host'].get('cpu_percent') for r in progress]),
        'progress_analysis_fps': stat([r['analysis'].get('fps') for r in progress]),
        'progress_analysis_lag_s': stat([r['analysis'].get('lag_s') for r in progress]),
        'process_rss_max': max((r['resources']['process'].get('memory_rss_bytes',0) for r in telemetry),default=0),
        'max_pending': max((sum(r['jobs']['pending'].values()) for r in telemetry),default=0),
        'queue_wait_s':stat([j['started_at']-j['created_at'] for j in executed]),
        'service_s':stat([j.get('service_s') for j in executed]),
        'job_finish_minus_frame_s':stat([j['processed_at']-j['media_time'] for j in executed])}
(OUT/'analysis.json').write_text(json.dumps(summary, indent=2)+'\n')
(OUT/'input-manifest.json').write_text(json.dumps(provenance, indent=2)+'\n')
for rid,s in summary.items():
    print(rid, 'jobs',s['executed_jobs'],'avoided',s['avoided_base_final'], 'states',s['executed_job_capture_states'])
    for k in ('progress_process_cpu_percent','progress_analysis_fps','max_pending','queue_wait_s','service_s','job_finish_minus_frame_s'):
        print(k,s[k])
    for tid,t in s['selected_tracks'].items():
        print('T'+tid,t['jobs_executed'],t['unique_moments'],round(t['observed_media_span_s'],3),round(t['jobs_per_observed_media_second'] or 0,3),t['job_kinds'])
