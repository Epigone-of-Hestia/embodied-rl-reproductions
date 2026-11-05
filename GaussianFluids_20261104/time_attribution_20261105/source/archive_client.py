"""Scoped non-force Git archive; all credentials RAM only. No workspace git staging."""
import base64,hashlib,io,json,subprocess,time,urllib.request,urllib.error,zipfile
from pathlib import Path
N=Path(__file__).resolve().parent;R=N.parent;ROOT=R.parents[1]
O=ROOT/'会议与计划/20261105_GaussianFluids双设计/耗时重审'
REPO='Epigone-of-Hestia/embodied-rl-reproductions';PREFIX='GaussianFluids_20261104/time_attribution_20261105'
token=subprocess.run(['D:/Tools/GitHubCLI/bin/gh.exe','auth','token'],capture_output=True,text=True,check=True).stdout.strip()
def api(path,data=None,method=None):
    req=urllib.request.Request('https://api.github.com/repos/'+REPO+('/'+path if path else ''),
        data=None if data is None else json.dumps(data).encode(),
        headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','Content-Type':'application/json'},method=method)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req,timeout=120) as res:return json.load(res)
        except urllib.error.HTTPError as e:
            if e.code<500:raise
            if attempt==2:raise
            time.sleep(2**attempt)
        except (TimeoutError,urllib.error.URLError):
            if attempt==2:raise
            time.sleep(2**attempt)
def sha(b):return hashlib.sha256(b).hexdigest()
archive=N/'LOCAL_RECOVERY.zip';members=[]
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in sorted(R.rglob('*')):
        if not p.is_file() or p==archive or '__pycache__' in p.parts or p.name in ['process.lock']:continue
        b=p.read_bytes()
        assert (b'eyJhbGciOiJFUzI1'+b'NiIsImtpZCI6') not in b, 'Credential detected; no upload'
        name=p.relative_to(R).as_posix();z.writestr(name,b)
        members.append(dict(path=name,bytes=len(b),sha256=sha(b)))
payload={PREFIX+'/local/LOCAL_RECOVERY.zip':archive.read_bytes(),
 PREFIX+'/local/MANIFEST.json':json.dumps(members,ensure_ascii=False,indent=2).encode()}
for p in O.iterdir():
    if p.is_file():payload[PREFIX+'/display/'+p.name]=p.read_bytes()
for p in N.glob('*.py'):payload[PREFIX+'/source/'+p.name]=p.read_bytes()
for name in ['CLOUD_GITHUB_READBACK.json','FINAL_CLOUD_STATUS.json','DELIVERY_QA.json','READBACK_RESULTS.json','SOURCE_CHECK.json','REPORT_MANIFEST.json']:
    payload[PREFIX+'/verification/'+name]=(N/name).read_bytes()
overview=ROOT/'会议与计划/20261105_GaussianFluids双设计/展示文件/00_阅读顺序与结论.txt'
payload[PREFIX+'/display/旧资料阅读指引_已加重审入口.txt']=overview.read_bytes()
readme='''Gaussian Fluids original complete-step timing re-audit, 2026-11-05.
Read display/GaussianFluids_完整耗时重审与选题排序.pdf first.
cloud/: 94 original server files split into 7 parts; PACKAGE/MANIFEST and verification/CLOUD_GITHUB_READBACK.json document full fixed-commit readback. Original arrays never saved locally.
local/LOCAL_RECOVERY.zip: source, public adapter dependencies, drivers, small results, report generation, QA and execution records. Verify ZIP against local/MANIFEST.json and extract into a NEW directory; reject absolute paths and '..'. No authentication is stored. Original MIT license is retained under official/LICENSE. Old start/rent intents are historical evidence: NEVER replay them.
source/: current Python sources separately accessible. ReportLab build uses Windows Microsoft Yahei; verify_delivery uses PyMuPDF.
Timing scope: 5 independent one-step original runs from same checkpoint, not a 5-step trajectory. Excludes initial fitting; original convergence, validation and output retained. Diagnostic synchronization perturbs execution; see report and JSON. Atomic instruction counts are not atomic time. No long-trajectory or A/B mechanism/FP32/DDR hardware acceptance.
Task-owned instance shut down; data retained. No new hardware design authorized by timing report.
'''
payload[PREFIX+'/README.txt']=readme.encode()
blobs=[]
for path,b in payload.items():
    x=api('git/blobs',dict(content=base64.b64encode(b).decode(),encoding='base64'))
    blobs.append(dict(path=path,mode='100644',type='blob',sha=x['sha'],bytes=len(b),sha256=sha(b)))
    print('UPLOADED',path.split('/')[-1],flush=True)
branch=api('')['default_branch']
for attempt in range(4):
    parent=api('git/ref/heads/'+branch)['object']['sha'];base=api('git/commits/'+parent)['tree']['sha']
    tree=api('git/trees',dict(base_tree=base,tree=[{k:x[k] for k in ['path','mode','type','sha']} for x in blobs]))
    commit=api('git/commits',dict(message='Gaussian Fluids: complete original timing audit, evidence and report',tree=tree['sha'],parents=[parent]))['sha']
    try:
        api('git/refs/heads/'+branch,dict(sha=commit,force=False),method='PATCH');break
    except urllib.error.HTTPError as e:
        if e.code not in [409,422] or attempt==3:raise
tree=api('git/trees/'+commit+'?recursive=1');assert not tree.get('truncated')
fixed={x['path']:x['sha'] for x in tree['tree'] if x['type']=='blob'}
zipread=None
for x in blobs:
    assert fixed[x['path']]==x['sha'];j=api('git/blobs/'+x['sha']);b=base64.b64decode(j['content'])
    assert len(b)==x['bytes'] and sha(b)==x['sha256']
    if x['path'].endswith('LOCAL_RECOVERY.zip'):zipread=b
    print('VERIFIED',x['path'].split('/')[-1],flush=True)
with zipfile.ZipFile(io.BytesIO(zipread)) as z:
    assert len(z.namelist())==len(members) and len(set(z.namelist()))==len(members)
    for x in members:
        p=Path(x['path']);assert not p.is_absolute() and '..' not in p.parts
        b=z.read(x['path']);assert sha(b)==x['sha256'] and len(b)==x['bytes']
receipt=dict(status='VERIFIED_FIXED_COMMIT_FULL_READBACK',repo=REPO,commit=commit,
 url='https://github.com/'+REPO+'/tree/'+commit+'/'+PREFIX,
 verified_blobs=len(blobs),zip_members_verified=len(members),zip_bytes=len(zipread),zip_sha256=sha(zipread),
 files=blobs,cloud_receipt=json.loads((N/'CLOUD_GITHUB_READBACK.json').read_text('utf8')),
 cloud_final_status=json.loads((N/'FINAL_CLOUD_STATUS.json').read_text('utf8')))
for p in [N/'LOCAL_ARCHIVE_READBACK.json',O/'GitHub归档与核验.json']:
    p.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8')
print('ALL_VERIFIED',commit,len(blobs),len(members),flush=True)
