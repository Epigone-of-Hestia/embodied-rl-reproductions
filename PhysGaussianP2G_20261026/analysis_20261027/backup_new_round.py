"""Reuse the verified historical preservation engine; new selected source only."""
from pathlib import Path
import importlib.util,sys,os,json,gzip,tarfile,hashlib,shutil,subprocess,re
ROOT=Path('/root/autodl-tmp/physgaussian-p2g-20261026')
OUT=Path('/root/autodl-tmp/PhysGaussianReleaseBackup_20261027_P2G')
TAG='physgaussian-p2g-tests-20261026'
old=ROOT/'project/PhysGaussianPrep/results/release_backup_20261015/cloud_release_backup.py'
spec=importlib.util.spec_from_file_location('preservation_engine',old);engine=importlib.util.module_from_spec(spec);spec.loader.exec_module(engine)
engine.TAG=TAG;engine.META_PATH='PhysGaussianP2G_20261026/archive'
OUT.mkdir(exist_ok=True);stage=OUT/'selected_source';stage.mkdir(exist_ok=True)
def progress(name,**extra):engine.dump(OUT/'progress.json',{'stage':name,'time':engine.stamp(),**extra})
def selected():
    prefixes=['logs','optimization','handoff','historical-H15']
    prefixes += [p.name for p in ROOT.iterdir() if p.is_dir() and p.name.startswith(('baseline-fixtures','calibration-','validation-','campaign-v4')) and not p.name.endswith('-evidence')]
    result=[]
    for name in prefixes:
        for p in (ROOT/name).rglob('*'):
            if p.is_file() and not p.is_symlink() and '__pycache__' not in p.parts:result.append(p)
    for p in ROOT.iterdir():
        if p.is_file() and p.suffix in ['.py','.sh']:result.append(p)
    for parent in [ROOT/'project/PhysGaussianPrep/scripts',ROOT/'project/PhysGaussianPrep/runtime/runs']:
        for p in parent.rglob('*'):
            if p.is_file() and not p.is_symlink() and '__pycache__' not in p.parts:result.append(p)
    return sorted(set(result))
def build():
    progress('inventory')
    paths=selected();excluded=[]
    for p in paths:
        rel=p.relative_to(ROOT)
        if p.suffix in ['.py','.sh','.json','.jsonl','.txt','.log'] and p.stat().st_size<25_000_000:
            text=p.read_text(errors='replace')
            if re.search(r'gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{25,}|https?://[^\s/]+:[^\s/]+@|[?&](?:X-Amz-Signature|X-Goog-Signature)=',text):
                excluded.append({'path':rel.as_posix(),'reason':'credential/signed URL pattern; original retained, not archived'});continue
        dest=stage/rel;dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.exists():os.link(p,dest)
    # Snapshot small logs rather than leaving a changing hardlink during upload.
    for p in (stage/'logs').glob('*'):
        if p.is_file():
            data=p.read_bytes();p.unlink();p.write_bytes(data)
    meta=OUT/'environment';meta.mkdir(exist_ok=True)
    prefix=Path('/root/autodl-tmp/conda-envs/physgaussian')
    for name,args in [('conda-explicit',['/root/miniconda3/bin/conda','list','-p',str(prefix),'--explicit']),
                     ('conda-environment',['/root/miniconda3/bin/conda','env','export','-p',str(prefix)]),
                     ('pip-freeze',[str(prefix/'bin/python'),'-m','pip','freeze','--all'])]:
        p=subprocess.run(args,capture_output=True,text=True,timeout=120)
        if p.returncode:raise RuntimeError('environment export failed '+name)
        (meta/(name+'.txt')).write_text(p.stdout)
    engine.dump(meta/'DEPENDENCIES.json',{'official_source_commit':'8339ed6aa2cd5d50e1001a254a3d95aea678a956','prep_commit':'dc28e1a0b505cc95e7cc0bec87b4516e053638e2',
      'prior_release':'https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/releases/tag/physgaussian-cloud-preservation-20261015',
      'old_source_and_model':'verified historical release, not redundantly included','excluded':['conda binaries','download wheels','partially downloaded old archive','reproducible caches','duplicate evidence export'],
      'selected_top_level_roots':sorted({p.relative_to(ROOT).parts[0] for p in paths}),'sensitive_files_excluded':excluded,'power_mode':'CPU-only; no GPU tests in this archival run'})
    entries=engine.inventory(stage,'PhysGaussianP2GRuntime')+engine.inventory(meta,'backup_environment')
    manifest={'schema':1,'created':engine.stamp(),'entries':entries,'regular_files':len(entries),'source_bytes':sum(x['bytes'] for x in entries)}
    engine.dump(OUT/'MANIFEST.json',manifest);progress('packing',files=len(entries),source_bytes=manifest['source_bytes'])
    writer=engine.SplitWriter(OUT,limit=1024**3)
    with gzip.GzipFile(fileobj=writer,mode='wb',compresslevel=1,mtime=0) as compressed:
        with tarfile.open(fileobj=compressed,mode='w|') as tar:
            for i,e in enumerate(entries):
                base=stage if e['path'].startswith('PhysGaussianP2GRuntime/') else meta
                p=base/e['path'].split('/',1)[1];st=p.stat()
                if st.st_size!=e['bytes'] or st.st_mtime_ns!=e['mtime_ns']:raise RuntimeError('file changed before archive '+e['path'])
                tar.add(p,arcname=e['path'],recursive=False)
                if i%250==0:print(json.dumps({'event':'packing','done':i,'total':len(entries)}),flush=True)
    writer.finish_part();engine.dump(OUT/'PARTS.json',{'schema':1,'format':'concatenated gzip tar stream','parts':writer.parts,'manifest_sha256':engine.digest_file(OUT/'MANIFEST.json')})
    (OUT/'SHA256SUMS').write_text(''.join(x['sha256']+'  '+x['name']+'\n' for x in writer.parts))
    shutil.copyfile(old,OUT/'preservation_engine_20261015.py');shutil.copyfile(__file__,OUT/'backup_new_round.py')
    (OUT/'README.md').write_text('# PhysGaussian P2G raw experiment preservation\n\nJoin every payload.tar.gz.partNNN in PARTS.json order, verify part SHA256, then extract into a NEW directory with path checks and verify every MANIFEST entry.\n\nThis release contains the complete selected new experiment outputs, including failed trials, N15/H15, calibration, trajectories and CUPTI traces. Pinned upstream/source/model dependencies remain in the verified 20261015 release. Conda binaries, wheels and partial download caches are excluded; exact environment exports are present. No payload was saved to the control workstation.\n')
def main():
    import requests
    response=requests.get('http://127.0.0.1:18767/credential-once',timeout=20);response.raise_for_status();token=response.text.strip()
    gh=engine.GitHub(token);del token;response.close()
    repo=gh.api('GET','/repos/'+engine.REPO)
    if not repo['private']:raise RuntimeError('expected private repository')
    if not (OUT/'PARTS.json').exists():build()
    names=['MANIFEST.json','PARTS.json','SHA256SUMS','README.md','RESTORE.py','backup_new_round.py','preservation_engine_20261015.py']
    files={n:(OUT/n).read_bytes() for n in names}
    files.update({'environment/'+p.name:p.read_bytes() for p in (OUT/'environment').iterdir() if p.is_file()})
    commit=gh.metadata_commit(files,'Preserve complete P2G experiment manifests and environment (2026-10-26)')
    found=gh.s.get('https://api.github.com/repos/'+engine.REPO+'/releases/424506868',timeout=60)
    if found.status_code==404:release=gh.api('POST','/repos/'+engine.REPO+'/releases',json={'tag_name':TAG,'target_commitish':commit,'name':'PhysGaussian P2G tests 2026-10-26','draft':True,'body':'Uploading raw experiment and local evidence; verification pending.'})
    else:found.raise_for_status();release=found.json()
    engine.dump(OUT/'release.json',{'id':release['id'],'tag':TAG,'metadata_commit':commit})
    parts=json.loads((OUT/'PARTS.json').read_text())['parts'];progress('uploading',release_id=release['id'])
    for row in parts:gh.upload(release,OUT/row['name'])
    for name in names:gh.upload(release,OUT/name)
    progress('full_readback',release_id=release['id'])
    # GitHub/CDN -> local RAM relay -> SSH -> cloud verifier. Never local disk.
    def relay_download(asset):
        response=requests.get('http://127.0.0.1:18767/asset/'+str(asset['id']),stream=True,timeout=(30,180))
        response.raise_for_status();return response
    gh.download=relay_download
    proof=engine.verify_payload(gh,OUT,gh.assets(release['id']))
    receipt={'status':'VERIFIED_REMOTE_PAYLOAD_AND_MANIFEST','release_id':release['id'],'tag':TAG,'metadata_commit':commit,
      'finished':engine.stamp(),'verification':proof,'payload_on_control_workstation':False,'original_cloud_data_deleted':False,'mode':'CPU-only'}
    raw=engine.dump(OUT/'VERIFICATION.json',receipt);asset=gh.upload(release,OUT/'VERIFICATION.json')
    with gh.download(asset) as r:
        if r.content!=raw:raise RuntimeError('receipt readback mismatch')
    final=gh.metadata_commit({'VERIFICATION.json':raw},'Record full raw P2G archive readback verification')
    progress('VERIFIED',receipt_commit=final,files=proof['file_entries_verified'],source_bytes=proof['source_bytes_verified'],release_id=release['id'])
    print(json.dumps({'status':'VERIFIED','receipt_commit':final,'release_id':release['id']}),flush=True)
if __name__=='__main__':
    try:main()
    except Exception as e:
        progress('FAILED',error_type=type(e).__name__);print(json.dumps({'status':'FAILED','error_type':type(e).__name__}),flush=True);raise SystemExit(1)
