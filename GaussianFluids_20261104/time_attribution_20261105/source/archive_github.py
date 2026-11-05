"""Token from SSH stdin, server -> GitHub, fixed-commit full readback + every file SHA."""
import base64,hashlib,io,json,os,sys,tarfile,time,urllib.request,urllib.error
from pathlib import Path,PurePosixPath
R=Path(__file__).resolve().parent;D=R/'archive';TOKEN=sys.stdin.readline().strip();assert TOKEN and '\n' not in TOKEN
pid=os.fork()
if pid:
 print(json.dumps(dict(status='SERVER_UPLOAD_STARTED',pid=pid)),flush=True);sys.exit(0)
os.setsid();null=os.open('/dev/null',os.O_RDONLY);os.dup2(null,0);os.close(null);log=os.open(str(D/'github_upload.log'),os.O_WRONLY|os.O_CREAT|os.O_APPEND,0o600);os.dup2(log,1);os.dup2(log,2);os.close(log)
REPO='Epigone-of-Hestia/embodied-rl-reproductions';PREFIX='GaussianFluids_20261104/time_attribution_20261105/cloud';API='https://api.github.com/repos/'+REPO
def request(method,path,body=None):
 data=None if body is None else json.dumps(body).encode();req=urllib.request.Request(API+path,data=data,method=method,headers={'Authorization':'Bearer '+TOKEN,'Accept':'application/vnd.github+json','Content-Type':'application/json','User-Agent':'GaussianFluids-verified-archive'})
 for attempt in range(4):
  try:
   with urllib.request.urlopen(req,timeout=90) as f:return json.load(f)
  except urllib.error.HTTPError as e:
   if e.code<500 or attempt==3:raise RuntimeError('GitHub HTTP '+str(e.code)) from None
  except (OSError,TimeoutError):
   if attempt==3:raise RuntimeError('GitHub transport failure; reconcile persisted intents') from None
  time.sleep(2**attempt)
def sha(b):return hashlib.sha256(b).hexdigest()
try:
 pkg=json.loads((D/'PACKAGE.json').read_text());payload=[D/x['name'] for x in pkg['parts']]+[D/'PACKAGE.json',D/'MANIFEST.json']
 readme=D/'README.txt';readme.write_text('Server results, Gaussian Fluids, 2026-11-05. Concatenate cloud_results.partNNN in numeric order; verify PACKAGE.json archive SHA, safely extract tar, then verify MANIFEST.json per-file SHA. Scientific status is NOT fully accepted: B novelty/global retirement/full FP32+DDR PPA remain incomplete. See the local deliverables archive for reports and RTL.\n');payload.append(readme)
 blobs=[]
 for p in payload:
  b=p.read_bytes();expected=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest();v=request('POST','/git/blobs',dict(content=base64.b64encode(b).decode(),encoding='base64'));assert v['sha']==expected
  blobs.append(dict(path=PREFIX+'/'+p.name,mode='100644',type='blob',sha=v['sha'],size=len(b),sha256=sha(b)));print('UPLOADED',p.name,flush=True)
 repo=request('GET','');branch=repo['default_branch'];assert branch in ['main','master']
 for attempt in range(4):
  head=request('GET','/git/ref/heads/'+branch)['object']['sha'];base=request('GET','/git/commits/'+head)['tree']['sha']
  tree=request('POST','/git/trees',dict(base_tree=base,tree=[{k:x[k] for k in ['path','mode','type','sha']} for x in blobs]))
  commit=request('POST','/git/commits',dict(message='Archive verified Gaussian Fluids complete-run evidence (scientific gaps explicit)',tree=tree['sha'],parents=[head]))['sha']
  intent=dict(commit=commit,parent=head,branch=branch,repo=REPO,prefix=PREFIX,blobs=blobs);(D/'UPLOAD_INTENT.json').write_text(json.dumps(intent,indent=2))
  try:request('PATCH','/git/refs/heads/'+branch,dict(sha=commit,force=False))
  except RuntimeError:
   observed=request('GET','/git/ref/heads/'+branch)['object']['sha']
   if observed!=commit:
    if attempt==3:raise
    continue
  break
 # Read every blob from the immutable commit, not the advancing branch.
 treecheck=request('GET','/git/trees/'+commit+'?recursive=1');assert not treecheck.get('truncated');nodes={x['path']:x for x in treecheck['tree']}
 recovered=D/'github_readback.tar.gz'
 with recovered.open('wb') as out:
  for row in blobs:
   assert nodes[row['path']]['sha']==row['sha'];v=request('GET','/git/blobs/'+row['sha']);b=base64.b64decode(v['content']);assert len(b)==row['size'] and sha(b)==row['sha256']
   if PurePosixPath(row['path']).name.startswith('cloud_results.part'):out.write(b)
   print('READBACK',PurePosixPath(row['path']).name,flush=True)
 assert recovered.stat().st_size==pkg['archive_size'] and sha(recovered.read_bytes())==pkg['archive_sha256']
 checked=0
 with tarfile.open(recovered,'r:gz') as tar:
  members=tar.getmembers();names=[x.name for x in members];assert len(names)==len(set(names))
  for x in members:
   path=PurePosixPath(x.name);assert not path.is_absolute() and '..' not in path.parts and x.isfile()
  mb=tar.extractfile('MANIFEST.json').read();assert sha(mb)==pkg['manifest_sha256'];manifest=json.loads(mb)
  assert set(names)=={'MANIFEST.json'}|{'evidence/'+x['path'] for x in manifest['files']}
  for row in manifest['files']:
   b=tar.extractfile('evidence/'+row['path']).read();assert len(b)==row['size'] and sha(b)==row['sha256'];checked+=1
 receipt=dict(status='VERIFIED_FULL_READBACK',repo=REPO,commit=commit,url='https://github.com/'+REPO+'/tree/'+commit+'/'+PREFIX,package=pkg,verified_files=checked,verified_blobs=len(blobs),big_data_local_disk=False,route='Server SSH stdin token; server -> GitHub -> server; all members SHA256 checked',time=time.time())
 (R/'CLOUD_GITHUB_READBACK.json').write_text(json.dumps(receipt,indent=2));print('ARCHIVE_VERIFIED',commit,checked,flush=True)
except BaseException as e:
 (D/'UPLOAD_FAILED.json').write_text(json.dumps(dict(error_type=type(e).__name__,error=str(e),time=time.time())));print('UPLOAD_FAILED',type(e).__name__,str(e),flush=True);raise
