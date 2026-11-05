"""Archive only this Gaussian Fluids project, fixed-commit full readback.
Requires cloud archive and final shutdown proofs first. Credentials remain RAM.
Creates a verified per-file cleanup PLAN, never deletes any file itself.
"""
import base64,hashlib,io,json,re,socket,subprocess,urllib.request,urllib.error,zipfile
from pathlib import Path
N=Path(__file__).resolve().parent;R=N.parent;ROOT=R.parents[1]
O=ROOT/'会议与计划/20261105_GaussianFluids双设计/RK4系统可行性'
A=N/'archive_local';A.mkdir(exist_ok=True)
REPO='Epigone-of-Hestia/embodied-rl-reproductions';PREFIX='GaussianFluids_20261104/rk4_feasibility_20261105/local_final'
def sha(b):return hashlib.sha256(b).hexdigest()
cloud=json.loads((N/'results/PHASE3_CLOUD_GITHUB_READBACK.json').read_text(encoding='utf-8'))
power=json.loads((N/'results/PHASE3_FINAL_STATUS.json').read_text(encoding='utf-8'))
assert cloud['status']=='VERIFIED_FULL_READBACK' and power['status']=='shutdown'
with socket.socket() as s:assert s.connect_ex(('127.0.0.1',18805))!=0,'Stop own RAM controller before stable snapshot'
assert R.resolve().parent==ROOT/'复现与代码' and R.name=='GaussianFluids_源码审计_20261104'
records=[];entries={};excluded=[]
for p in sorted(R.rglob('*')):
 if not p.is_file():continue
 rel=p.relative_to(R)
 if 'archive_local' in rel.parts:continue
 b=p.read_bytes()
 if rel.parts[:2]==(N.name,'vendor'):
  meta=json.loads((N/'NVBIT_DOWNLOAD.json').read_text(encoding='utf-8'))
  assert sha(b)==meta['sha256'] and len(b)==meta['bytes']
  excluded.append(dict(path=str(p.resolve()),size=len(b),sha256=sha(b),reason='Third-party NVBit binary excluded from redistribution; public URL/SHA preserved'))
  continue
 assert not p.is_symlink()
 assert not re.search(rb'eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}',b),('Credential pattern',str(rel))
 assert not re.search(rb'gh[pousr]_[A-Za-z0-9]{30,}',b),('Credential pattern',str(rel))
 assert not re.search(rb'-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----',b)
 name='project/'+rel.as_posix();entries[name]=b
 records.append(dict(path=str(p.resolve()),archive_path=name,size=len(b),sha256=sha(b)))
for name in ['CURRENT_STATUS.md','WORK_LOG.md']:entries['handoff/'+name]=(ROOT/name).read_bytes()
manifest=dict(scope='This Gaussian Fluids source/evidence project only; arrays stay cloud-side',files=[dict(path=k,size=len(v),sha256=sha(v)) for k,v in sorted(entries.items())],third_party_excluded=excluded)
mb=json.dumps(manifest,ensure_ascii=False,indent=2).encode();entries['MANIFEST.json']=mb
archive=A/'RK4_本机源码与证据恢复包.zip'
assert not archive.exists(),'Reconcile previous package/upload before retry'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=7) as z:
 for k,v in entries.items():z.writestr(k,v)
(A/'MANIFEST.json').write_bytes(mb)
with zipfile.ZipFile(archive) as z:
 assert set(z.namelist())==set(entries)
 for k,v in entries.items():assert z.read(k)==v
token=subprocess.run(['D:/Tools/GitHubCLI/bin/gh.exe','auth','token'],capture_output=True,text=True,check=True).stdout.strip()
def api(path,body=None,method=None):
 req=urllib.request.Request(('https://api.github.com/repos/'+REPO+'/'+path).rstrip('/'),data=None if body is None else json.dumps(body).encode(),method=method,headers={'Authorization':'Bearer '+token,'Content-Type':'application/json','Accept':'application/vnd.github+json'})
 with urllib.request.urlopen(req,timeout=120) as h:return json.load(h)
files=[archive,A/'MANIFEST.json']
for name in ['GaussianFluids_RK4系统可行性与完整步验证.pdf','RK4_组会结论卡.txt','RK4_汇报资料包.zip','报告数据回读索引.json','云端Git回读.json','云端关机确认.json','PDF_QA.json']:
 p=O/name;assert p.is_file(),name;files.append(p)
payload=[]
for p in files:
 b=p.read_bytes();assert len(b)<90*1024*1024
 obj=api('git/blobs',dict(content=base64.b64encode(b).decode(),encoding='base64'))
 expected=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest();assert obj['sha']==expected
 payload.append(dict(path=PREFIX+'/'+p.name,mode='100644',type='blob',sha=obj['sha'],size=len(b),sha256=sha(b)))
repo=api('');branch=repo['default_branch'];assert branch in ['main','master']
for attempt in range(4):
 parent=api('git/ref/heads/'+branch)['object']['sha'];treebase=api('git/commits/'+parent)['tree']['sha']
 tree=api('git/trees',dict(base_tree=treebase,tree=[{k:x[k] for k in ['path','mode','type','sha']} for x in payload]))['sha']
 commit=api('git/commits',dict(message='Gaussian Fluids RK4: verified complete steps, CUDA twin audit, SRAM/system feasibility and explicit gaps',tree=tree,parents=[parent]))['sha']
 (O/'本机Git上传意图.json').write_text(json.dumps(dict(commit=commit,parent=parent,branch=branch,payload=payload),ensure_ascii=False,indent=2),encoding='utf-8')
 try:api('git/refs/heads/'+branch,dict(sha=commit,force=False),method='PATCH');break
 except urllib.error.HTTPError as e:
  if e.code!=422 or attempt==3:raise
  if api('git/ref/heads/'+branch)['object']['sha']==commit:break
else:raise RuntimeError('Concurrent ref changes; reconcile intent')
tree=api('git/trees/'+commit+'?recursive=1');assert not tree.get('truncated')
nodes={x['path']:x['sha'] for x in tree['tree'] if x['type']=='blob'}
for x in payload:
 assert nodes[x['path']]==x['sha'];b=base64.b64decode(api('git/blobs/'+x['sha'])['content'])
 assert len(b)==x['size'] and sha(b)==x['sha256']
 if x['path'].endswith(archive.name):
  with zipfile.ZipFile(io.BytesIO(b)) as z:
   assert set(z.namelist())==set(entries)
   for k,v in entries.items():assert z.read(k)==v
receipt=dict(status='VERIFIED_FULL_FIXED_COMMIT_READBACK',repo=REPO,commit=commit,url='https://github.com/'+REPO+'/tree/'+commit+'/'+PREFIX,verified_blobs=len(payload),verified_zip_members=len(entries),source_files=len(records),source_zip_sha256=sha(archive.read_bytes()),files=payload,cloud_commit=cloud['commit'],power_state=power['status'],original_arrays_local_disk=False)
(O/'GitHub归档与核验.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
for p in [archive,A/'MANIFEST.json']:records.append(dict(path=str(p.resolve()),archive_path=PREFIX+'/'+p.name,size=p.stat().st_size,sha256=sha(p.read_bytes())))
plan=dict(status='VERIFIED_PLAN_ONLY_NO_DELETE',allowed_root=str(R.resolve()),source_archive_commit=commit,files=records,excluded_recreatable_vendor=excluded)
(O/'已核验临时文件清单.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')
print('LOCAL_ARCHIVE_VERIFIED',commit,len(payload),len(entries))
