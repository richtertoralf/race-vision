"""Stream live-v2 raw files into a deterministic archive with per-file hashes.

External media stays external and is separately hashed like E1's source videos.
Archive member names restore below experiments/live-v2/archive_data.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile

from live_v2_align import ROOT
REPO=Path(__file__).resolve().parent.parent
PREFIX='experiments/live-v2/archive_data'


def digest(path):
    with path.open('rb') as handle:return hashlib.file_digest(handle,'sha256').hexdigest()


def selected():
    files={}
    for name in ['A1','A1_attempt02','A1_attempt03','P1_finish_v7_v3','F_A1','F_B','F_A2',
                  'ground_truth_frozen_20261005T170939Z','shared_reference_60','final_20261006']:
        for path in (ROOT/name).rglob('*'):
            if path.is_file():files[f'{PREFIX}/data/{path.relative_to(ROOT)}']=path
    for path in ROOT.glob('*'):
        if path.is_file() and path.suffix in ['.json','.jsonl','.log','.png','.jpg']:
            files[f'{PREFIX}/data/{path.name}']=path
    for path in (ROOT/'comparison_recordings').glob('*'):
        if path.is_file() and path.suffix!='.mkv':files[f'{PREFIX}/data/comparison_recordings/{path.name}']=path
    # Only manifests/check images of derived videos, not the encoded media or temporary parts.
    for path in (ROOT/'rendered_20261006').glob('*.manifest.json'):
        files[f'{PREFIX}/data/rendered_20261006/{path.name}']=path
    checkout=list((REPO/'racevision').rglob('*.py'))+list((REPO/'docs').glob('*.md'))
    checkout+=list((REPO/'review').glob('live_v2*.py'))+list((REPO/'review').glob('test_live_v2*.py'))
    checkout+=[REPO/name for name in ['AGENTS.md','README.md','THIRD_PARTY.md','pyproject.toml','requirements.txt','requirements-ocr.txt',
        'review/annotation.py','review/test_annotation.py','review/server.py','review/README.md',
        'review/live_v2_finish_scene.json','review/static/annotate.js','review/static/annotate.html']]
    checkout+=list((REPO/'review/annotation_sets/live_v2_shared_60').rglob('*'))
    for path in checkout:
        if path.is_file() and '__pycache__' not in path.parts:
            files[f'{PREFIX}/checkout/{path.relative_to(REPO)}']=path
    for name in ['status.json','monitor_status.json','progress.jsonl']:
        path=REPO/'experiments/live-v2'/name
        if path.exists():files[f'{PREFIX}/status/{name}']=path
    return sorted(files.items())


def create(name):
    archive=REPO/f'artifacts/{name}.tar.zst';manifest=archive.with_suffix('').with_suffix('.manifest.json')
    if archive.exists() or manifest.exists():raise ValueError('immutable archive already exists')
    partial=archive.with_suffix('.partial.zst')
    entries=[]
    with partial.open('wb') as out:
        proc=subprocess.Popen(['zstd','-q','-9','-T2','-c'],stdin=subprocess.PIPE,stdout=out)
        try:
            with tarfile.open(fileobj=proc.stdin,mode='w|',format=tarfile.GNU_FORMAT) as tar:
                for member,path in selected():
                    entry={'path':member,'size_bytes':path.stat().st_size,'sha256':digest(path)}
                    info=tarfile.TarInfo(member);info.size=entry['size_bytes'];info.mtime=0;info.mode=0o644
                    info.uid=info.gid=0;info.uname=info.gname=''
                    with path.open('rb') as handle:tar.addfile(info,handle)
                    if digest(path)!=entry['sha256']:raise ValueError(f'file changed while archiving: {path}')
                    entries.append(entry)
        finally:proc.stdin.close()
        if proc.wait()!=0:raise ValueError('zstd failed')
    partial.replace(archive)
    result={'archive_name':archive.name,'archive_sha256':digest(archive),'archive_size_bytes':archive.stat().st_size,
       'uncompressed_size_bytes':sum(e['size_bytes'] for e in entries),'num_files':len(entries),
       'created_at':datetime.now(timezone.utc).isoformat(),
       'description':'Livetest v2: unveränderte API-/Laufdaten, Vorläufe, eingefrorene Betreiberannotation, vollständige Zyklusauswertung und Code-Snapshot. Externe Stream-Aufnahmen/Modelle/Videos separat mit Prüfsummen, nicht im Archiv.',
       'restore':f'zstd -dc artifacts/{archive.name} | tar -x','files':entries}
    manifest.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({'archive':str(archive),'files':len(entries),'bytes':archive.stat().st_size,'sha256':result['archive_sha256']}),flush=True)
    check(manifest)


def check(manifest):
    data=json.loads(manifest.read_text());archive=manifest.parent/data['archive_name']
    if digest(archive)!=data['archive_sha256']:raise ValueError('archive hash mismatch')
    expected={e['path']:e for e in data['files']};seen=set()
    proc=subprocess.Popen(['zstd','-q','-d','-c',str(archive)],stdout=subprocess.PIPE)
    with tarfile.open(fileobj=proc.stdout,mode='r|') as tar:
        for member in tar:
            handle=tar.extractfile(member)
            sha=hashlib.file_digest(handle,'sha256').hexdigest()
            if member.name not in expected or sha!=expected[member.name]['sha256'] or member.size!=expected[member.name]['size_bytes']:
                raise ValueError(f'archive member differs: {member.name}')
            seen.add(member.name)
    if proc.wait()!=0 or seen!=set(expected):raise ValueError('archive incomplete')
    print(json.dumps({'archive_verified':True,'verified_files':len(seen)}),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--name');p.add_argument('--check',type=Path)
    args=p.parse_args()
    if args.check:check(args.check)
    elif args.name:create(args.name)
    else:p.error('--name or --check required')


if __name__=='__main__':main()
