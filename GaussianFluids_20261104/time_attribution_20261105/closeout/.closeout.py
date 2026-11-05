import base64,hashlib,json,subprocess,urllib.request
from pathlib import Path
O=Path(__file__).resolve().parent;ROOT=O.parents[2]
REPO='Epigone-of-Hestia/embodied-rl-reproductions';PREFIX='GaussianFluids_20261104/time_attribution_20261105/closeout'
token=subprocess.run(['D:/Tools/GitHubCLI/bin/gh.exe','auth','token'],capture_output=True,text=True,check=True).stdout.strip()
def api(p,data=None,method=None):
 r=urllib.request.Request('https://api.github.com/repos/'+REPO+'/'+p,data=None if data is None else json.dumps(data).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'},method=method)
 with urllib.request.urlopen(r,timeout=120) as x:return json.load(x)
files=[O/'GitHub归档与核验.json',O/'清理核验.json',O/'已核验清理清单.json',O/'清理已核验文件.ps1',Path(__file__),ROOT/'CURRENT_STATUS.md',ROOT/'WORK_LOG.md']
blobs=[]
for p in files:
 b=p.read_bytes();x=api('git/blobs',dict(content=base64.b64encode(b).decode(),encoding='base64'))
 blobs.append(dict(path=PREFIX+'/'+p.name,mode='100644',type='blob',sha=x['sha'],sha256=hashlib.sha256(b).hexdigest(),bytes=len(b)))
parent=api('git/ref/heads/main')['object']['sha'];base=api('git/commits/'+parent)['tree']['sha']
tree=api('git/trees',dict(base_tree=base,tree=[{k:x[k] for k in ['path','mode','type','sha']} for x in blobs]))['sha']
commit=api('git/commits',dict(message='Gaussian Fluids timing audit: archive, shutdown and scoped cleanup receipts',tree=tree,parents=[parent]))['sha']
api('git/refs/heads/main',dict(sha=commit,force=False),method='PATCH')
fixed=api('git/trees/'+commit+'?recursive=1');assert not fixed.get('truncated')
mapping={x['path']:x['sha'] for x in fixed['tree'] if x['type']=='blob'}
for x in blobs:
 assert mapping[x['path']]==x['sha'];b=base64.b64decode(api('git/blobs/'+x['sha'])['content'])
 assert len(b)==x['bytes'] and hashlib.sha256(b).hexdigest()==x['sha256']
receipt=dict(status='VERIFIED',commit=commit,url='https://github.com/'+REPO+'/tree/'+commit+'/'+PREFIX,verified_files=len(blobs),files=blobs)
(O/'收尾Git核验.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8')
print('CLOSEOUT_VERIFIED',commit,len(blobs))
