"""Project-scoped Git Data API archive. Credentials remain in gh keyring.
No force update; immutable-commit full blob readback before any cleanup.
"""
from pathlib import Path,PurePosixPath
import os,json,hashlib,zipfile,io,subprocess,base64,time
H=Path(__file__).resolve().parent;P=H.parents[1];O=P/'会议与计划/20261102_MPM双设计/展示文件';A=H/'归档暂存';A.mkdir(exist_ok=True)
REPO='Epigone-of-Hestia/embodied-rl-reproductions';PREFIX='PhysGaussianP2G_20261026/dual_design_20261102'
sha=lambda b:hashlib.sha256(b).hexdigest()
gitsha=lambda b:hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
def api(endpoint,data=None,method=None):
 args=['gh','api',endpoint]
 if data is not None:args+=['--method',method or 'POST','--input','-']
 r=subprocess.run(args,input=json.dumps(data).encode() if data is not None else None,capture_output=True,timeout=180)
 if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace')[:1800])
 return json.loads(r.stdout)
def safe(name):
 p=PurePosixPath(name);assert not p.is_absolute() and '..' not in p.parts and '\\' not in name;return name
def package():
 qa=json.loads((H/'文档/DELIVERY_QA.json').read_text());assert qa['status']=='PASSED'
 files={};allowed={'.py','.mjs','.v','.hex','.txt','.md','.json','.log','.rpt','.summary','.qsf','.qpf','.sdc','.tcl','.pdf','.png','.pptx','.ndjson','.js','.html'}
 for root,dirs,names in os.walk(H,followlinks=False):
  root=Path(root);dirs[:]=[d for d in dirs if d not in {'node_modules','__pycache__','db','incremental_db','归档暂存','runtime'} and not (root/d).is_junction()]
  for name in names:
   p=root/name
   if p.suffix.lower() in allowed or name.endswith('.qsf_parse_failed'):files[safe('project/'+p.relative_to(H).as_posix())]=p.read_bytes()
 for p in O.rglob('*'):
  if p.is_file():files[safe('presentation/'+p.relative_to(O).as_posix())]=p.read_bytes()
 for p in (P/'论文PDF/MPM双设计_20261102').glob('*.pdf'):files['papers/'+p.name]=p.read_bytes()
 for name in ['PhysGaussian.pdf','PIC_FPGA_2024.pdf','FPGA_MD_SC20.pdf']:files['papers/reference_'+name]=(P/'论文PDF'/name).read_bytes()
 standard=Path('D:/豆包工作区/MPM加速设计标准规范/算法复现与加速设计_标准要求.md');files['standard/算法复现与加速设计_标准要求.md']=standard.read_bytes()
 state=json.loads((H/'云端监控/runtime/state.json').read_text())
 # Sanitized persistent transaction, not raw account instance response.
 keep={k:state.get(k) for k in ['job_id','phase','created_instance_uuid','updated_at','candidate','instance_name','attempt_at','last_error_code']}
 files['handoff/租机不确定交易_脱敏.json']=json.dumps(keep,ensure_ascii=False,indent=2).encode()
 manifest={k:dict(bytes=len(v),sha256=sha(v)) for k,v in files.items()};meta=dict(schema='mpm-archive-v1',members=manifest,excluded=['credentials and raw account responses','node_modules/app dependencies','Quartus db/incremental_db and programming/cache binaries','VVP regenerable executables'],task_limitations=qa['scope_limits'])
 data=json.dumps(meta,ensure_ascii=False,indent=2).encode();files['MANIFEST_SHA256.json']=data
 zpath=A/'MPM双设计_完整实验资料_20261102.zip'
 with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for name,b in files.items():z.writestr(name,b)
 # Independent ZIP read path and per-file SHA, no extraction into existing dirs.
 with zipfile.ZipFile(zpath) as z:
  assert z.testzip() is None and len(z.namelist())==len(files) and len(set(z.namelist()))==len(files)
  for name,x in manifest.items():assert sha(z.read(name))==x['sha256'] and len(z.read(name))==x['bytes']
 (A/'MANIFEST_SHA256.json').write_bytes(data)
 print('VERIFIED_LOCAL_ZIP',len(files),zpath.stat().st_size,flush=True)
 return zpath,manifest
def publish():
 zpath,manifest=package();tracked={'README.txt':H/'README.txt',zpath.name:zpath,'MANIFEST_SHA256.json':A/'MANIFEST_SHA256.json','TASK_LOG.txt':H/'TASK_LOG.txt','evidence/DELIVERY_QA.json':H/'文档/DELIVERY_QA.json','evidence/最终事实.json':H/'文档/最终事实.json','evidence/FINAL_REMOTE_CHECK.json':H/'云端结果/FINAL_REMOTE_CHECK.json','spec/04_SPEC.txt':H/'文档/04_SPEC.txt','references/参考资料笔记.json':H/'文档/参考资料笔记.json'}
 for p in O.iterdir():
  if p.is_file():tracked['presentation/'+p.name]=p
 critical=['server_model.py','server_window_model.py','run_rtl.py','run_window_rtl.py','run_edge_tests.py','run_window_edges.py','run_quartus.py','run_window_quartus.py','summarize.py','check_lifetime.py','verify_artifacts.py','build_report.py','build_slides.mjs','render_slides.mjs','render_pdf.py','package_and_archive.py']
 for name in critical:tracked['source/'+name]=H/name
 for d in ['rtl','vendor']:
  for p in (H/d).iterdir():
   if p.is_file():tracked['source/'+d+'/'+p.name]=p
 intent=A/'ARCHIVE_INTENT.json'
 if intent.exists():raise RuntimeError('Existing archive intent: reconcile before creating another commit')
 (A/'TRACKED_FILES.json').write_text(json.dumps({k:str(v) for k,v in tracked.items()},ensure_ascii=False,indent=2))
 blobs={};evidence={}
 for i,(name,p) in enumerate(tracked.items(),1):
  b=p.read_bytes();want=gitsha(b);got=api(f'repos/{REPO}/git/blobs',dict(content=base64.b64encode(b).decode(),encoding='base64'))['sha'];assert got==want
  blobs[name]=got;evidence[name]=dict(bytes=len(b),sha256=sha(b),git_blob=got)
  if i%5==0:print('UPLOADED_BLOBS',i,'/',len(tracked),flush=True)
 # Advance only from the current parent; foreign commits are always preserved.
 for attempt in range(3):
  parent=api(f'repos/{REPO}/git/ref/heads/main')['object']['sha'];base=api(f'repos/{REPO}/git/commits/{parent}')['tree']['sha']
  tree=api(f'repos/{REPO}/git/trees',dict(base_tree=base,tree=[dict(path=PREFIX+'/'+name,mode='100644',type='blob',sha=v) for name,v in blobs.items()]))['sha']
  commit=api(f'repos/{REPO}/git/commits',dict(message='Archive MPM ordered-cache and bounded-script experiments with negative results',tree=tree,parents=[parent]))['sha']
  intent.write_text(json.dumps(dict(parent=parent,tree=tree,commit=commit,prefix=PREFIX),indent=2))
  try:api(f'repos/{REPO}/git/refs/heads/main',dict(sha=commit,force=False),method='PATCH');break
  except RuntimeError:
   current=api(f'repos/{REPO}/git/ref/heads/main')['object']['sha']
   if current==commit:break
   if attempt==2:raise
 else:raise AssertionError('ref did not advance')
 fixed=api(f'repos/{REPO}/git/commits/{commit}');assert fixed['tree']['sha']==tree
 # Full immutable blob readback of every tracked member, including binary ZIP.
 for i,(name,blob) in enumerate(blobs.items(),1):
  got=api(f'repos/{REPO}/git/blobs/{blob}');assert got['encoding']=='base64';b=base64.b64decode(got['content']);assert len(b)==evidence[name]['bytes'] and sha(b)==evidence[name]['sha256'] and gitsha(b)==blob
  if name==zpath.name:
   with zipfile.ZipFile(io.BytesIO(b)) as z:
    assert z.testzip() is None
    for n,x in manifest.items():assert sha(z.read(n))==x['sha256']
  if i%5==0:print('READBACK_VERIFIED',i,'/',len(blobs),flush=True)
 # Resolve the actual committed path tree, rather than just trusting blob uploads.
 subtree=tree
 for part in PREFIX.split('/'):
  entries=api(f'repos/{REPO}/git/trees/{subtree}')['tree'];subtree=next(x['sha'] for x in entries if x['path']==part and x['type']=='tree')
 listing=api(f'repos/{REPO}/git/trees/{subtree}?recursive=1');assert not listing.get('truncated')
 remote={x['path']:x['sha'] for x in listing['tree'] if x['type']=='blob'}
 for name,blob in blobs.items():assert remote[name]==blob
 receipt=dict(status='VERIFIED_REMOTE_ALL_BLOBS_AND_ZIP_MEMBERS',repo=REPO,prefix=PREFIX,commit=commit,tree=tree,tracked_files=evidence,zip_member_count=len(manifest)+1,zip_sha256=sha(zpath.read_bytes()),zip_bytes=zpath.stat().st_size,url=f'https://github.com/{REPO}/tree/{commit}/{PREFIX}',server='User-supplied instance left running; both model jobs exit 0; no GPU compute process at final read-only check',cleanup='NOT_YET_EXECUTED')
 target=P/'会议与计划/20261102_MPM双设计/归档核验.json';target.write_text(json.dumps(receipt,ensure_ascii=False,indent=2));print('VERIFIED_ARCHIVE',commit,len(blobs),flush=True)
if __name__=='__main__':publish()
