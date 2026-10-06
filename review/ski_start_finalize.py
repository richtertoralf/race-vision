"""Summarize a closed ski-start run without evaluating tracking or identity."""
import argparse,json,statistics,hashlib
from pathlib import Path
from live_v2_finalize import event_integrity


def rows(path):
    if path.exists():
        with path.open() as f:
            for line in f:
                if line.strip():yield json.loads(line)


def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);args=p.parse_args();root=args.root
    directory=root/'S_A1_fixed';storage=directory/'storage';run=next((storage/'runs').iterdir());events=list(rows(run/'events.jsonl'));integrity=event_integrity(directory,events)
    frames=list(rows(storage/'analysis_frames.jsonl'));frames=[f for f in frames if f['media_time']>=30];times=[f['media_time'] for f in frames];gaps=[b-a for a,b in zip(times,times[1:])]
    telemetry=[t for t in rows(run/'telemetry.jsonl') if (t.get('live_edge') or 0)>=30];services=[j['service_s'] for j in rows(run/'jobs.jsonl') if j.get('service_s') is not None]
    resources=list(rows(directory/'api/api_resources.jsonl'));print('resource example',str(resources[0])[:500])
    report={'scope':'OCR and operational metrics only; no tracking, attribution, crossing or global accuracy evaluation','run_id':run.name,'first_analysis_media_time_after_warmup':times[0],'last_analysis_media_time':times[-1],'analysis_frames_after_warmup':len(times),'analysis_fps_over_span':(len(times)-1)/(times[-1]-times[0]),'analysis_gaps_gt_1_5_s':sum(g>1.5 for g in gaps),'max_analysis_gap_s':max(gaps),'median_reader_service_s_all_jobs':statistics.median(services),'max_pending_jobs':max(sum(t['jobs']['pending'].values()) for t in telemetry),'max_pending_tracks':max(t['jobs'].get('pending_tracks',0) for t in telemetry),'event_integrity':integrity,'final_ocr_counters':json.loads((root/'ocr_latest.json').read_text()),'invalid_first_attempt_retained':True,'loop_verified':False,'raw_inference_pixels_available':False,'external_recordings':[]}
    for path in sorted((root/'recordings').glob('*.mkv')):report['external_recordings'].append({'path':str(path),'size_bytes':path.stat().st_size,'sha256':digest(path)})
    (root/'final_summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='external_recordings'},indent=2))


if __name__=='__main__':main()
