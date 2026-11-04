import base64,hashlib,json,subprocess,time,urllib.request,urllib.error
from pathlib import Path
R=Path(__file__).resolve().parent;O=R.parents[2]/'会议与计划/20261105_GaussianFluids双设计/展示文件';BASE='GaussianFluids_20261104/overnight_20261105';REPO='Epigone-of-Hestia/embodied-rl-reproductions';API='https://api.github.com/repos/'+REPO
token=subprocess.run(['D:/Tools/GitHubCLI/bin/gh.exe','auth','token'],capture_output=True,text=True,check=True).stdout.strip();assert token
def api(method,path,body=None):
 req=urllib.request.Request(API+path,data=None if body is None else json.dumps(body).encode(),method=method,headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','Content-Type':'application/json','User-Agent':'GF-display-verifier'})
 with urllib.request.urlopen(req,timeout=90) as f:return json.load(f)
def sha(b):return hashlib.sha256(b).hexdigest()
main=json.loads((R/'archive_local/LOCAL_GITHUB_READBACK.json').read_text());assert main['status']=='VERIFIED_FULL_READBACK'
payload={BASE+'/display/'+p.name:p.read_bytes() for p in O.iterdir() if p.is_file() and not p.name.startswith(('08_','09_'))}
evidence=['ACCEPTANCE.json','DELIVERY_QA.json','DERIVED_RESULTS.json','FINAL_CLOUD_STATUS.json','SMALL_READBACK_VERIFIED.json','CLOUD_GITHUB_READBACK.json','pack_local_results.py','upload_local_github.py','publish_deliverables.py','cleanup_verified.ps1','deck_build/FINAL_VALIDATION_v4.json']
for name in evidence:payload[BASE+'/verification/'+name.replace('/','__')]=(R/name).read_bytes()
payload[BASE+'/README.txt']=('Gaussian Fluids 2026-11-05\nScientific acceptance: INCOMPLETE. B novelty, global native FP32 retirement, full FP32/DDR system PPA and long trajectory remain open.\nDisplay files: ./display/\nFull local source/RTL/PPA and historical bundles: '+main['url']+'\nDirect server raw-data archive: '+main['cloud_archive']['url']+'\nDo not replay old rent/launch intents. All server work ended and instance is shutdown; retained data, no release.\n').encode()
rows=[]
for path,b in payload.items():
 v=api('POST','/git/blobs',dict(content=base64.b64encode(b).decode(),encoding='base64'));assert v['sha']==hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest();rows.append(dict(path=path,mode='100644',type='blob',sha=v['sha'],bytes=len(b),sha256=sha(b)))
branch=api('GET','')['default_branch']
for attempt in range(4):
 head=api('GET','/git/ref/heads/'+branch)['object']['sha'];tree=api('GET','/git/commits/'+head)['tree']['sha'];tr=api('POST','/git/trees',dict(base_tree=tree,tree=[{k:x[k] for k in ['path','mode','type','sha']} for x in rows]));commit=api('POST','/git/commits',dict(message='Publish Gaussian Fluids reviewable reports and explicit incomplete acceptance gates',tree=tr['sha'],parents=[head]))['sha'];(R/'DISPLAY_UPLOAD_INTENT.json').write_text(json.dumps(dict(commit=commit,parent=head),indent=2))
 try:api('PATCH','/git/refs/heads/'+branch,dict(sha=commit,force=False))
 except urllib.error.HTTPError:
  if api('GET','/git/ref/heads/'+branch)['object']['sha']!=commit:
   if attempt==3:raise
   continue
 break
nodes=api('GET','/git/trees/'+commit+'?recursive=1');assert not nodes.get('truncated');nodes={x['path']:x for x in nodes['tree']}
for row in rows:
 assert nodes[row['path']]['sha']==row['sha'];v=api('GET','/git/blobs/'+row['sha']);b=base64.b64decode(v['content']);assert len(b)==row['bytes'] and sha(b)==row['sha256']
proof=dict(status='VERIFIED_DISPLAY_AND_EVIDENCE',commit=commit,repo=REPO,url='https://github.com/'+REPO+'/tree/'+commit+'/'+BASE,files=rows,all_bytes_read_back=True,main_archive_commit=main['commit'],cloud_archive_commit=main['cloud_archive']['commit'],scientific_acceptance='INCOMPLETE_RESEARCH_ACCEPTANCE',local_temp_cleanup_authorized_only_after_hash_recheck=True,time=time.time())
(R/'DISPLAY_READBACK.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf8');(O/'08_交付归档核验.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf8');print('VERIFIED',commit,len(rows),'display/evidence files')
