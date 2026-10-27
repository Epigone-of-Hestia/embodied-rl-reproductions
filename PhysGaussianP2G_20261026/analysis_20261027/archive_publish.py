"""Private Git archive + complete local-stage asset; verify before any cleanup."""
from pathlib import Path
import argparse,base64,concurrent.futures,datetime,hashlib,io,json,re,subprocess,time,zipfile
ROOT=Path(__file__).resolve().parents[1];WATCH=ROOT.parent/'AutoDL_单实例监控_20261026'
OUT=ROOT/'归档与核验_20261027';OUT.mkdir(exist_ok=True)
REPO='Epigone-of-Hestia/embodied-rl-reproductions';PREFIX='PhysGaussianP2G_20261026/'
RELEASE=424506868;TAG='physgaussian-p2g-tests-20261026'
def api(path,body=None,method=None,raw=False):
    cmd=['gh','api',f'repos/{REPO}/{path}'.rstrip('/')];data=None
    if raw:cmd+=['-H','Accept: application/octet-stream']
    if body is not None:cmd+=['--method',method or 'POST','--input','-'];data=json.dumps(body,ensure_ascii=False).encode()
    safe_retry=body is None or path in ['git/blobs','git/trees']
    for attempt in range(3 if safe_retry else 1):
        try:p=subprocess.run(cmd,input=data,capture_output=True,timeout=60)
        except subprocess.TimeoutExpired:
            if safe_retry and attempt<2:continue
            raise RuntimeError('bounded GitHub timeout '+path.split('?')[0]) from None
        if p.returncode==0:break
        if safe_retry and attempt<2:time.sleep(1+attempt)
    if p.returncode:raise RuntimeError('GitHub API failed '+path.split('?')[0])
    return p.stdout if raw else json.loads(p.stdout)
def sha(b):return hashlib.sha256(b).hexdigest()
def write(name,obj):(OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
def stage_files():
    files={}
    for p in ROOT.rglob('*'):
        if not p.is_file() or p.is_relative_to(OUT) or '__pycache__' in p.parts or p.name=='mpm_utils_pinned.py':continue
        files['p2g/'+p.relative_to(ROOT).as_posix()]=p
    for p in WATCH.rglob('*'):
        if not p.is_file() or p.is_relative_to(WATCH/'runtime') or '__pycache__' in p.parts:continue
        files['watcher/'+p.relative_to(WATCH).as_posix()]=p
    return files
def prepare():
    files=stage_files();manifest={}
    for name,p in files.items():
        b=p.read_bytes()
        if p.suffix in ['.py','.cu','.json','.md','.txt','.log','.jsonl']:
            text=b.decode('utf-8',errors='replace')
            if re.search(r'gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{25,}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----',text):raise RuntimeError('credential-like content '+name)
        manifest[name]={'bytes':len(b),'sha256':sha(b)}
    obj={'files':manifest,'excluded':['watcher/runtime (credentials/transactions)','__pycache__','rebuildable pinned upstream reference cache','archive output folder'],
      'policy':'entire selected local stage, including earlier failed/temporary evidence; large cloud payload never on workstation'}
    write('LOCAL_MANIFEST.json',obj);archive=OUT/'PhysGaussian_P2G_local_stage_20261027.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,p in sorted(files.items()):
            b=p.read_bytes()
            if sha(b)!=manifest[name]['sha256']:raise RuntimeError('local source changed during staging '+name)
            z.writestr(name,b)
        z.write(OUT/'LOCAL_MANIFEST.json','LOCAL_MANIFEST.json')
    with zipfile.ZipFile(archive) as z:
        if z.testzip():raise RuntimeError('local zip CRC failure')
        for n,r in manifest.items():
            b=z.read(n)
            if len(b)!=r['bytes'] or sha(b)!=r['sha256']:raise RuntimeError('local stage readback failed')
    write('LOCAL_STAGE.json',{'asset':archive.name,'bytes':archive.stat().st_size,'sha256':sha(archive.read_bytes()),'files':len(manifest)})
    print(json.dumps({'files':len(manifest),'zip_bytes':archive.stat().st_size},ensure_ascii=False))
def core_files():
    result={}
    def add(path,name):result[PREFIX+name]=path.read_bytes()
    for p in (ROOT/'优化实现').glob('*'):
        if p.is_file() and p.suffix in ['.py','.cu']:add(p,'src/'+p.name)
    for p in (ROOT/'数值分析_20261027').glob('*'):
        if p.is_file() and p.name!='mpm_utils_pinned.py' and p.suffix in ['.py','.json','.ps1','.md']:add(p,'analysis_20261027/'+p.name)
    for name in ['PhysGaussian_P2G优化实测报告_20261026.pdf','PhysGaussian_P2G优化实测报告_20261026.md','P2G数值偏差分析_20261027.md']:
        add(ROOT/name,'reports/'+name)
    for p in (ROOT/'实测证据/campaign-v4b-20261026-evidence').glob('campaign-v4b-20261026/quality_*_00/**/*.png'):
        add(p,'reports/'+p.relative_to(ROOT).as_posix())
    for name in ['autodl_watch.py','test_watcher.py','config.json','frontend_pins.json','启动监控.ps1']:
        add(WATCH/name,'monitor/'+name)
    for name in ['LOCAL_MANIFEST.json','LOCAL_STAGE.json']:add(OUT/name,'local_archive/'+name)
    add(ROOT/'关机回执_20261026.json','archive/GPU_SHUTDOWN_20261026.json')
    readme='''# PhysGaussian P2G experiment archive 2026-10-26

Full-frame G2 speedup is about 1.134x, but G1/G2 fail the predeclared stress/C noninferiority gate. No candidate qualifies as both faster and quality-accepted. Numerical diagnosis added 2026-10-27 is CPU-only and does not change the gates.

Read reports/ for the measured report and follow-up numerical explanation, src/ for implementation/tests, analysis_20261027/ for CPU diagnostics, monitor/ for the single-instance tool. The monitor config is read-only; no token/runtime state is archived.

Release: https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/releases/tag/physgaussian-p2g-tests-20261026

The release contains all selected raw cloud experiment files in split archives and the complete local-stage ZIP. See archive/MANIFEST.json, PARTS.json, RESTORE.py, VERIFICATION.json and local_archive/ for exact inventories and hashes. Clone alone does not fetch Release assets. Pinned upstream code/model dependencies are retained in the verified 20261015 preservation release. No conda binaries or download caches are required.

The prior GPU was shut down by user authorization. A CPU-only instance is temporarily used for archive/readback, then will be shut down after verification; check latest verification/power receipt rather than historical report status.
'''
    result[PREFIX+'README.md']=readme.encode()
    return result
def tree(commit):
    d=api('git/trees/'+commit+'?recursive=1')
    if d.get('truncated'):raise RuntimeError('truncated tree')
    return {x['path']:x for x in d['tree'] if x['type']=='blob'}
def commit_entries(entries,message):
    for _ in range(3):
        parent=api('git/ref/heads/main')['object']['sha'];before=tree(parent)
        base=api('git/commits/'+parent)['tree']['sha']
        created=api('git/trees',{'base_tree':base,'tree':entries})
        commit=api('git/commits',{'message':message,'tree':created['sha'],'parents':[parent]})['sha']
        if api('git/ref/heads/main')['object']['sha']!=parent:continue
        try:api('git/refs/heads/main',{'sha':commit,'force':False},'PATCH')
        except RuntimeError:
            # A dropped mutation response must be reconciled, never blindly replayed.
            if api('git/ref/heads/main')['object']['sha']!=commit:raise
        after=tree(commit);allowed={e['path'] for e in entries}
        if any(after.get(n,{}).get('sha')!=r['sha'] for n,r in before.items() if n not in allowed):raise RuntimeError('unrelated content changed')
        return commit,after
    raise RuntimeError('concurrent branch updates; no force applied')
def publish_core():
    if not api('')['private']:raise RuntimeError('private repository required')
    contents=core_files();blobs={};entries=[]
    for name,b in contents.items():
        identity=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
        if identity not in blobs:
            d=api('git/blobs',{'content':base64.b64encode(b).decode(),'encoding':'base64'})
            if d['sha']!=identity:raise RuntimeError('blob identity mismatch')
            blobs[identity]=b
        entries.append({'path':name,'mode':'100644','type':'blob','sha':identity})
    commit,remote=commit_entries(entries,'Archive P2G implementations, full-frame results and CPU numerical diagnosis')
    for identity,b in blobs.items():
        d=api('git/blobs/'+identity)
        if base64.b64decode(d['content'])!=b:raise RuntimeError('core blob full readback mismatch')
    write('GIT_CORE_VERIFICATION.json',{'status':'VERIFIED','commit':commit,'files':{n:{'bytes':len(b),'sha256':sha(b),'git_blob':remote[n]['sha']} for n,b in contents.items()},'private':True})
    print(json.dumps({'commit':commit,'core_files':len(contents),'unique_blobs_read_back':len(blobs)}))
def upload_local():
    archive=OUT/'PhysGaussian_P2G_local_stage_20261027.zip'
    assets=api(f'releases/{RELEASE}/assets?per_page=100')
    expected=json.loads((OUT/'LOCAL_STAGE.json').read_text(encoding='utf-8'))
    match=next((r for r in assets if r['name']==archive.name),None)
    if match is None:
        subprocess.run(['gh','release','upload',TAG,str(archive),str(OUT/'LOCAL_MANIFEST.json'),str(OUT/'LOCAL_STAGE.json'),'--repo',REPO],check=True)
        assets=api(f'releases/{RELEASE}/assets?per_page=100');match=next(r for r in assets if r['name']==archive.name)
    if match['size']!=expected['bytes']:raise RuntimeError('local-stage asset size mismatch')
    data=api(f'releases/assets/{match["id"]}?download=1&nonce={time.time_ns()}',raw=True)
    if len(data)!=expected['bytes'] or sha(data)!=expected['sha256']:raise RuntimeError('remote stage archive hash mismatch')
    manifest=json.loads((OUT/'LOCAL_MANIFEST.json').read_text(encoding='utf-8'))['files']
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if z.testzip():raise RuntimeError('remote CRC mismatch')
        if set(z.namelist())!=set(manifest)|{'LOCAL_MANIFEST.json'}:raise RuntimeError('remote archive member mismatch')
        for n,r in manifest.items():
            b=z.read(n)
            if len(b)!=r['bytes'] or sha(b)!=r['sha256']:raise RuntimeError('remote file hash mismatch '+n)
    write('LOCAL_REMOTE_VERIFICATION.json',{'status':'VERIFIED_REMOTE_ZIP_AND_ALL_FILES','release_id':RELEASE,'asset_id':match['id'],**expected,'all_files_read_back':len(manifest),'download_payload_policy':'small local-stage ZIP read into RAM only; raw cloud parts never local disk'})
    print(json.dumps({'status':'VERIFIED_REMOTE_ZIP_AND_ALL_FILES','asset_id':match['id'],'files':len(manifest)}))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('phase',choices=['prepare','core','local']);a=ap.parse_args()
    {'prepare':prepare,'core':publish_core,'local':upload_local}[a.phase]()
