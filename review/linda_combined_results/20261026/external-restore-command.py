import hashlib,json,subprocess,tarfile,sys
from pathlib import Path
from datetime import datetime,timezone
repo=Path.cwd();manifest=json.loads((repo/'artifacts/linda-combined-pipeline-20261026.manifest.json').read_text());audit=repo/'debug/combined-remote-audit-20261026';receipt=json.loads((audit/'receipt.json').read_text());blob=audit/manifest['archive_sha256'];dest=repo/'debug/combined-fresh-restore-20261026';dest.mkdir(exist_ok=False)
assert hashlib.sha256(blob.read_bytes()).hexdigest()==manifest['archive_sha256']
expected={r['path']:r for r in manifest['files']};seen=[]
proc=subprocess.Popen(['zstd','-dc',str(blob)],stdout=subprocess.PIPE)
with tarfile.open(fileobj=proc.stdout,mode='r|') as tar:
 for m in tar:
  assert m.isfile() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts
  data=tar.extractfile(m).read();e=expected[m.name]
  assert len(data)==e['size_bytes'] and hashlib.sha256(data).hexdigest()==e['sha256']
  p=dest/m.name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);seen.append(m.name)
assert proc.wait()==0 and set(seen)==set(expected)
restored=dest/'experiments/linda-combined-pipeline-20261026';replays=repo/'debug/combined-fresh-replays-20261026';rows=[]
for folder in sorted((restored/'quality').iterdir()):
 output=replays/folder.name
 cmd=[sys.executable,'review/linda_combined_run.py','--inputs',str(restored/'inputs.json'),'--tracking',str(restored/'tracking-full.json'),'--cache',str(restored/'query-cache'),'--variant',folder.name,'--recorded-services',str(folder/'manifest.json'),'--out',str(output)]
 result=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
 assert result.returncode==0,result.stderr
 original=[];new=[]
 for ep in json.loads((folder/'manifest.json').read_text())['episodes']:
  name=ep['episode_id']+'.json'
  def keys(file):return [(e['track_id'],e['bib'],e['media_time'],e['known_at']) for e in json.loads(file.read_text())['declarations']]
  original.extend((ep['episode_id'],*t) for t in keys(folder/name));new.extend((ep['episode_id'],*t) for t in keys(output/name))
 assert original==new
 rows.append({'variant':folder.name,'declarations':len(original),'all_declaration_tuples_identical':True,'exit_code':result.returncode})
 print(folder.name,len(original),'identical',flush=True)
proof={'checked_at_utc':datetime.now(timezone.utc).isoformat(),'source':'Fresh GitHub LFS full download (no local LFS cache restore)','remote_receipt':'external-download-receipt.json','archive_sha256':manifest['archive_sha256'],'archive_size_bytes':len(blob.read_bytes()),'members_hash_verified':len(seen),'all_members_verified':True,'replay_code_sha256':hashlib.sha256((repo/'review/linda_combined_run.py').read_bytes()).hexdigest(),'variants':rows,'limits':'Decision replay from preserved attempts and exact recorded service times only; no new model inference or cold environment/full source video restore.'}
base=repo/'review/linda_combined_results/20261026';(base/'external-download-receipt.json').write_bytes((audit/'receipt.json').read_bytes());(base/'external-restore-replay-receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
