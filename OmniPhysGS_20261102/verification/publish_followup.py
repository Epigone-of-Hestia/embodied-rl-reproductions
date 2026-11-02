"""Archive corrected cleanup source before running it, then archive actual receipt.
This process stays in RAM after its files are deleted; no cloud operations here.
"""
from pathlib import Path
import json,hashlib,base64,subprocess,datetime
import archive_delivery as a
H=Path(__file__).resolve().parent;D=H/'交付';PREFIX=a.PREFIX+'verification/'
def put(paths,label):
 files={PREFIX+p.name:p.read_bytes() for p in paths}
 ids={}
 for n,b in files.items():
  expected=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
  r=a.api('git/blobs',dict(content=base64.b64encode(b).decode(),encoding='base64'));assert r['sha']==expected;ids[n]=expected
 for attempt in range(3):
  parent=a.api('git/ref/heads/main')['object']['sha'];oldcommit=a.api('git/commits/'+parent)
  before=a.api('git/trees/'+oldcommit['tree']['sha']+'?recursive=1');assert not before.get('truncated')
  tree=a.api('git/trees',dict(base_tree=oldcommit['tree']['sha'],tree=[dict(path=n,sha=s,type='blob',mode='100644') for n,s in ids.items()]))
  commit=a.api('git/commits',dict(message=label,tree=tree['sha'],parents=[parent]))
  r=subprocess.run(['gh','api','repos/'+a.REPO+'/git/refs/heads/main','--method','PATCH','--input','-'],input=json.dumps(dict(sha=commit['sha'],force=False)).encode(),capture_output=True,timeout=60)
  if r.returncode==0 or a.api('git/ref/heads/main')['object']['sha']==commit['sha']:break
  if attempt==2:raise RuntimeError('nonforce ref update rejected')
 after=a.api('git/trees/'+commit['tree']['sha']+'?recursive=1');assert not after.get('truncated')
 def outside(t):return {x['path']:x['sha'] for x in t['tree'] if x['type']=='blob' and not x['path'].startswith(PREFIX)}
 assert outside(before)==outside(after),'outside followup prefix changed'
 proof={}
 for n,b in files.items():
  got=base64.b64decode(a.api('git/blobs/'+ids[n])['content']);assert got==b
  proof[n]=dict(bytes=len(got),sha256=hashlib.sha256(got).hexdigest(),git_blob=ids[n])
 return dict(status='VERIFIED_FOLLOWUP_FULL_READBACK',commit=commit['sha'],files=proof,time_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),outside_prefix_unchanged=True)

first=put([Path(__file__),H/'cleanup_verified_v2.ps1',D/'归档核验.json',D/'归档说明.txt'],
          'Fix archived QA path mapping before verified OmniPhysGS cleanup')
(D/'收尾归档核验.json').write_text(json.dumps(first,ensure_ascii=False,indent=2),encoding='utf-8')
print('PATCH_VERIFIED',first['commit'],flush=True)
# Check the exact corrected source against the newly read-back immutable blob.
assert hashlib.sha256((H/'cleanup_verified_v2.ps1').read_bytes()).hexdigest()==first['files'][PREFIX+'cleanup_verified_v2.ps1']['sha256']
r=subprocess.run(['pwsh','-NoProfile','-File',str(H/'cleanup_verified_v2.ps1')],capture_output=True,text=True,encoding='utf-8')
print(r.stdout,flush=True)
if r.returncode:raise RuntimeError('Cleanup stopped before completion: '+r.stderr[-2000:])
final=put([D/'清理核验.json',D/'云实例归属与交易护栏.json',D/'收尾归档核验.json',D/'归档说明.txt'],
          'Record actual verified OmniPhysGS temporary-file cleanup and retained cloud ownership guards')
(D/'最终归档核验.json').write_text(json.dumps(final,ensure_ascii=False,indent=2),encoding='utf-8')
print('CLEANUP_AND_PROOF_VERIFIED',final['commit'],flush=True)
