from pathlib import Path
import subprocess,json,base64,hashlib,sys
W=Path(__file__).resolve().parent;P=W.parents[1];H=P/'复现与代码/MPM双设计_20261102'
REPO='Epigone-of-Hestia/embodied-rl-reproductions';PREFIX='PhysGaussianP2G_20261026/dual_design_20261102'
def api(e,d=None,method='POST'):
 a=['gh','api',e]
 if d is not None:a+=['--method',method,'--input','-']
 r=subprocess.run(a,input=json.dumps(d).encode() if d is not None else None,capture_output=True,timeout=180)
 if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace')[:1200])
 return json.loads(r.stdout)
def own_entry(text,marker):
 at=text.rindex(marker);begin=text.rfind('\n## ',0,at)+1
 return text[begin:].split('\n## ',1)[0]
def publish(files,tag):
 blobs={}
 for n,b in files.items():
  r=api(f'repos/{REPO}/git/blobs',dict(content=base64.b64encode(b).decode(),encoding='base64'))
  assert r['sha']==hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest();blobs[n]=r['sha']
 for attempt in range(3):
  parent=api(f'repos/{REPO}/git/ref/heads/main')['object']['sha'];bt=api(f'repos/{REPO}/git/commits/{parent}')['tree']['sha']
  tr=api(f'repos/{REPO}/git/trees',dict(base_tree=bt,tree=[dict(path=PREFIX+'/'+n,mode='100644',type='blob',sha=v) for n,v in blobs.items()]))['sha']
  commit=api(f'repos/{REPO}/git/commits',dict(message=f'MPM experiment {tag}: verified archive and scoped cleanup',tree=tr,parents=[parent]))['sha']
  (W/f'{tag}_INTENT.json').write_text(json.dumps(dict(parent=parent,tree=tr,commit=commit),indent=2))
  try:api(f'repos/{REPO}/git/refs/heads/main',dict(sha=commit,force=False),'PATCH');break
  except RuntimeError:
   if api(f'repos/{REPO}/git/ref/heads/main')['object']['sha']==commit:break
   if attempt==2:raise
 for n,s in blobs.items():assert base64.b64decode(api(f'repos/{REPO}/git/blobs/{s}')['content'])==files[n]
 # Confirm all files are referenced by the actual immutable commit tree.
 t=api(f'repos/{REPO}/git/commits/{commit}')['tree']['sha']
 for component in PREFIX.split('/'):
  t=next(x['sha'] for x in api(f'repos/{REPO}/git/trees/{t}')['tree'] if x['path']==component)
 all_=api(f'repos/{REPO}/git/trees/{t}?recursive=1');assert not all_.get('truncated');tree={x['path']:x['sha'] for x in all_['tree'] if x['type']=='blob'}
 for n,s in blobs.items():assert tree[n]==s
 out=dict(status='VERIFIED_IMMUTABLE_COMMIT_BYTES_AND_TREE',commit=commit,files={n:dict(git_blob=blobs[n],sha256=hashlib.sha256(b).hexdigest(),bytes=len(b)) for n,b in files.items()})
 (W/f'{tag}_核验.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print(tag,commit,len(files),flush=True)
if '--cleanup-proof' not in sys.argv:
 receipt=json.loads((W/'归档核验.json').read_text());assert receipt['status']=='VERIFIED_REMOTE_ALL_BLOBS_AND_ZIP_MEMBERS'
 inv=json.loads((H/'云端监控/runtime/inventory.json').read_text());own=next(x for x in inv['instances'] if x['uuid']=='7c04469055-843e232f')
 cloud=dict(read_only_time=inv['time'],user_assigned_instance={k:own.get(k) for k in ['uuid','name','status','snapshot_gpu_alias_name']},job_id='7ccb698eb2ec',ambiguous_candidate_currently_matched=any(x.get('machine_id')=='47aew94xy8' or x.get('name')=='MPM-AB-20261102-7ccb698eb2ec' for x in inv['instances']),transaction_not_retried=True,power_operations_performed=False,raw_account_response_archived=False)
 log=own_entry((P/'WORK_LOG.md').read_text(),'18:05 - MPM双设计')
 snap='MPM本轮内容归档已核验。B全球机制创新未通过；无板级/功耗/物理长轨迹0.001或完整前端集成。展示文件保留，临时清理待执行。实例保持运行。\n'
 publish({'verification/内容归档核验.json':(W/'归档核验.json').read_bytes(),'verification/云端最终状态.json':json.dumps(cloud,ensure_ascii=False,indent=2).encode(),'verification/收尾脚本.py':Path(__file__).read_bytes(),'verification/执行记录_18点05.txt':log.encode(),'verification/任务状态_18点05.txt':snap.encode()},'proof')
else:
 receipt=json.loads((W/'清理记录.json').read_text());assert receipt['status']=='COMPLETED_SCOPED_CLEANUP' and not H.exists()
 log=own_entry((P/'WORK_LOG.md').read_text(),' - MPM双设计归档清理完成')
 publish({'verification/清理记录.json':(W/'清理记录.json').read_bytes(),'verification/收尾记录_最终.txt':log.encode(),'verification/清理脚本.ps1':(W/'cleanup.ps1').read_bytes(),'verification/删除前检查.py':(W/'check_before_cleanup.py').read_bytes(),'verification/收尾脚本.py':Path(__file__).read_bytes()},'cleanup')
