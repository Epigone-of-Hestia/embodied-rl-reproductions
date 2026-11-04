"""Own-prefix Git Data API; immutable full-byte and per-member readback before cleanup."""
import base64,hashlib,io,json,subprocess,time,urllib.request,urllib.error,zipfile
from pathlib import Path,PurePosixPath
R=Path(__file__).resolve().parent;D=R/'archive_local';O=R.parents[2]/'会议与计划/20261105_GaussianFluids双设计/展示文件';REPO='Epigone-of-Hestia/embodied-rl-reproductions';PREFIX='GaussianFluids_20261104/overnight_20261105/local';API='https://api.github.com/repos/'+REPO
TOKEN=subprocess.run(['D:/Tools/GitHubCLI/bin/gh.exe','auth','token'],check=True,capture_output=True,text=True).stdout.strip();assert TOKEN
def sha(b):return hashlib.sha256(b).hexdigest()
def request(method,path,body=None):
 req=urllib.request.Request(API+path,data=None if body is None else json.dumps(body).encode(),method=method,headers={'Authorization':'Bearer '+TOKEN,'Accept':'application/vnd.github+json','Content-Type':'application/json','User-Agent':'GF-local-verified-archive'})
 for i in range(4):
  try:
   with urllib.request.urlopen(req,timeout=90) as f:return json.load(f)
  except urllib.error.HTTPError as e:
   if e.code<500 or i==3:raise RuntimeError('GitHub HTTP '+str(e.code)) from None
  except (TimeoutError,OSError):
   if i==3:raise RuntimeError('Transport failure; reconcile fixed intent, do not force') from None
  time.sleep(2**i)
pkg=json.loads((D/'PACKAGE.json').read_text());payload=[D/x['name'] for x in pkg['parts']]+[D/'PACKAGE.json',D/'MANIFEST.json']
readme=D/'README.txt';cloud=json.loads((R/'CLOUD_GITHUB_READBACK.json').read_text());readme.write_text('Gaussian Fluids complete-run experiment and replay-front-end hardware archive, 2026-11-05. NOT full research acceptance: B novelty, global FP32 retirement, full FP32/DDR hardware and long trajectory remain open.\nServer raw data: '+cloud['url']+'\nConcatenate local_reproduction.partNNN in numeric order. Verify PACKAGE.json SHA; open ZIP, verify every MANIFEST.json member. Deduplicated historical files restore from the included prior packages by the indicated exact member/SHA. Do not extract unsafe paths or overwrite an active project.\n',encoding='utf8');payload.append(readme)
intent=D/'UPLOAD_INTENT.json'
assert not (D/'LOCAL_GITHUB_READBACK.json').exists(),'Already verified; do not re-upload'
blobs=[]
for p in payload:
 b=p.read_bytes();ident=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest();v=request('POST','/git/blobs',dict(content=base64.b64encode(b).decode(),encoding='base64'));assert v['sha']==ident;blobs.append(dict(path=PREFIX+'/'+p.name,mode='100644',type='blob',sha=ident,size=len(b),sha256=sha(b)));print('UPLOADED',p.name,flush=True)
branch=request('GET','')['default_branch'];assert branch in ['main','master']
for attempt in range(4):
 head=request('GET','/git/ref/heads/'+branch)['object']['sha'];base=request('GET','/git/commits/'+head)['tree']['sha'];tree=request('POST','/git/trees',dict(base_tree=base,tree=[{k:x[k] for k in ['path','mode','type','sha']} for x in blobs]))
 commit=request('POST','/git/commits',dict(message='Archive Gaussian Fluids report, source, numerical evidence and replay-front-end PPA (open gates explicit)',tree=tree['sha'],parents=[head]))['sha'];intent.write_text(json.dumps(dict(commit=commit,parent=head,branch=branch,blobs=blobs),indent=2))
 try:request('PATCH','/git/refs/heads/'+branch,dict(sha=commit,force=False))
 except RuntimeError:
  if request('GET','/git/ref/heads/'+branch)['object']['sha']!=commit:
   if attempt==3:raise
   continue
 break
nodes=request('GET','/git/trees/'+commit+'?recursive=1');assert not nodes.get('truncated');nodes={v['path']:v for v in nodes['tree']}
recovered=D/'github_readback.zip'
with recovered.open('wb') as f:
 for row in blobs:
  assert nodes[row['path']]['sha']==row['sha'];v=request('GET','/git/blobs/'+row['sha']);b=base64.b64decode(v['content']);assert len(b)==row['size'] and sha(b)==row['sha256']
  if PurePosixPath(row['path']).name.startswith('local_reproduction.part'):f.write(b)
  print('READBACK',PurePosixPath(row['path']).name,flush=True)
assert recovered.stat().st_size==pkg['archive_size'] and sha(recovered.read_bytes())==pkg['archive_sha256']
with zipfile.ZipFile(recovered) as z:
 names=z.namelist();assert len(names)==len(set(names));mb=z.read('MANIFEST.json');assert sha(mb)==pkg['manifest_sha256'];manifest=json.loads(mb)
 assert set(names)=={'MANIFEST.json'}|{x['path'] for x in manifest['files']}
 for name in names:
  p=PurePosixPath(name);assert not p.is_absolute() and '..' not in p.parts
 for row in manifest['files']:
  b=z.read(row['path']);assert len(b)==row['size'] and sha(b)==row['sha256']
 # Verify every skipped historical file against its exact member in an included package.
 cache={}
 for row in manifest['reused_exact_members']:
  spec=row['bundled_in'];p='reproduction/'+spec['package']
  if p not in cache:
   content=z.read(p)
   if p.endswith('.zip'):
    h=zipfile.ZipFile(io.BytesIO(content));cache[p]=('zip',h)
   else:
    import tarfile
    cache[p]=('tar',tarfile.open(fileobj=io.BytesIO(content),mode='r:gz'))
  kind,h=cache[p];b=h.read(spec['member']) if kind=='zip' else h.extractfile(spec['member']).read();assert len(b)==row['size'] and sha(b)==row['sha256']
receipt=dict(status='VERIFIED_FULL_READBACK',repo=REPO,commit=commit,url='https://github.com/'+REPO+'/tree/'+commit+'/'+PREFIX,package=pkg,verified_files=len(manifest['files']),verified_reused_files=len(manifest['reused_exact_members']),verified_blobs=len(blobs),cloud_archive=cloud,scope='Archive fidelity only, not B novelty/FP32 global-order/full hardware acceptance',time=time.time())
(D/'LOCAL_GITHUB_READBACK.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8');(O/'07_GitHub归档与核验.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8');print('FULL_READBACK_VERIFIED',commit,receipt['verified_files'],receipt['verified_reused_files'],flush=True)
