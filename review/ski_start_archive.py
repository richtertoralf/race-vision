"""Archive closed ski-start data; source video bytes stay external with hashes."""
import argparse,json,hashlib,subprocess,tarfile
from pathlib import Path
from datetime import datetime,timezone
from live_v2_archive import check


def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);p.add_argument('--name',required=True);args=p.parse_args()
    repo=Path(__file__).resolve().parent.parent;archive=repo/'artifacts'/f'{args.name}.tar.zst';manifest=repo/'artifacts'/f'{args.name}.manifest.json'
    if archive.exists() or manifest.exists():raise ValueError('Refuse to overwrite immutable archive')
    state=json.loads((args.root/'status.json').read_text())
    if not state.get('owned_test_processes_stopped'):raise ValueError('Test must be closed before archiving')
    files={}
    for path in args.root.rglob('*'):
        if path.is_file() and path.suffix not in ('.mkv','.pyc') and '__pycache__' not in path.parts:
            files['experiments/ski-start/archive_data/'+str(path.relative_to(args.root))]=path
    checkout=list((repo/'racevision').rglob('*.py'))+list((repo/'docs').glob('*.md'))+list((repo/'review').glob('ski*.py'))
    checkout += [repo/name for name in ['README.md','AGENTS.md','requirements.txt','requirements-ocr.txt','.gitattributes','review/test_ski_start.py','review/live_v2_run.py','review/live_v2_record.py','review/live_v2_variants.py','review/live_v2_finalize.py','review/live_v2_archive.py','review/server.py','review/README.md','review/static/ski_ocr.html','review/static/ski_ocr_regions.html','artifacts/ski-start-20261006-sources.json']]
    for path in checkout:
        if path.is_file():files['experiments/ski-start/checkout/'+str(path.relative_to(repo))]=path
    entries=[];partial=archive.with_suffix('.partial.zst')
    with partial.open('xb') as dest:
        proc=subprocess.Popen(['zstd','-q','-9','-T2','-c'],stdin=subprocess.PIPE,stdout=dest)
        try:
            with tarfile.open(fileobj=proc.stdin,mode='w|',format=tarfile.GNU_FORMAT) as tar:
                for name,path in sorted(files.items()):
                    sha=digest(path);info=tarfile.TarInfo(name);info.size=path.stat().st_size;info.mode=0o644
                    with path.open('rb') as f:tar.addfile(info,f)
                    if digest(path)!=sha:raise ValueError(f'File changed while archiving: {path}')
                    entries.append({'path':name,'size_bytes':info.size,'sha256':sha})
        finally:proc.stdin.close()
        if proc.wait()!=0:raise ValueError('Compression failed')
    partial.replace(archive)
    result={'archive_name':archive.name,'archive_sha256':digest(archive),'archive_size_bytes':archive.stat().st_size,'uncompressed_size_bytes':sum(e['size_bytes'] for e in entries),'num_files':len(entries),'created_at':datetime.now(timezone.utc).isoformat(),'description':'Closed ski-start experiment: unchanged raw API/storage data, invalid first attempt, human reviews, offline comparisons, overlays, operational logs and checkout snapshot. No tracking-quality evaluation. Native stream recordings remain external with checksums.','restore':f'zstd -dc artifacts/{archive.name} | tar -x','files':entries}
    manifest.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='files'}),flush=True);check(manifest)


if __name__=='__main__':main()
