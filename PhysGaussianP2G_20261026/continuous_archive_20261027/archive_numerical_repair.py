"""Cloud-only preservation of new diagnosis/formal records. No power actions.
Pack/audit requires no token. Upload reads a one-use process environment secret.
"""
from pathlib import Path
import argparse,gzip,hashlib,importlib.util,json,os,re,shutil,subprocess,tarfile

def main():
 p=argparse.ArgumentParser();p.add_argument('phase',choices=['pack','upload']);p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--release',type=int);a=p.parse_args()
 source=a.root/'numerical-repair-20261027';out=a.output;out.mkdir(exist_ok=True)
 engine_path=a.root/'project/PhysGaussianPrep/results/release_backup_20261015/cloud_release_backup.py'
 spec=importlib.util.spec_from_file_location('preservation_engine',engine_path);e=importlib.util.module_from_spec(spec);spec.loader.exec_module(e)
 def progress(status,**kwargs):e.dump(out/'progress.json',dict(status=status,time=e.stamp(),**kwargs))
 if a.phase=='pack':
  formal=json.loads((source/'formal-v1/status.json').read_text())
  if formal['status']!='COMPLETED_FORMAL_FOLLOWUP':raise RuntimeError('formal GPU work not complete')
  global_state=json.loads((source/'global-precision-v2/status.json').read_text())
  if global_state['status']!='COMPLETED_GLOBAL_PRECISION_FOLLOWUP':raise RuntimeError('global precision follow-up incomplete')
  apps=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,process_name,used_gpu_memory','--format=csv'],text=True)
  if len(apps.strip().splitlines())>1:raise RuntimeError('GPU process still active; no stable closeout point')
  if not (out/'PARTS.json').exists():
   progress('INVENTORY')
   entries=e.inventory(source,'NumericalRepairRuntime')
   entries=[v for v in entries if '__pycache__' not in Path(v['path']).parts and not v['path'].endswith('.pyc')]
   for entry in entries:
    path=source/entry['path'].split('/',1)[1]
    if path.is_symlink():raise RuntimeError('unexpected symlink in new raw selection')
    if path.suffix in ['.py','.json','.log','.jsonl','.md','.txt'] and path.stat().st_size<25_000_000:
     if re.search(rb'gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{25,}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----',path.read_bytes()):raise RuntimeError('credential-like source refused')
   manifest=dict(schema=1,created=e.stamp(),entries=entries,regular_files=len(entries),source_bytes=sum(v['bytes'] for v in entries),
    dependencies='Pinned official source/model in verified 20261015 release; N15 fixtures and base trajectory driver in verified physgaussian-p2g-tests-20261026 release',
    original_cloud_data_deleted=False,payload_on_control_workstation=False)
   e.dump(out/'MANIFEST.json',manifest);progress('PACKING',files=len(entries),source_bytes=manifest['source_bytes'])
   writer=e.SplitWriter(out,limit=1024**3)
   with gzip.GzipFile(fileobj=writer,mode='wb',compresslevel=1,mtime=0) as gz:
    with tarfile.open(fileobj=gz,mode='w|') as tar:
     for i,entry in enumerate(entries):
      path=source/entry['path'].split('/',1)[1];st=path.stat()
      if st.st_size!=entry['bytes'] or st.st_mtime_ns!=entry['mtime_ns']:raise RuntimeError('source changed before packing')
      tar.add(path,arcname=entry['path'],recursive=False)
      if i%250==0:print('PACKING',i,len(entries),flush=True)
   writer.finish_part();e.dump(out/'PARTS.json',dict(schema=1,format='concatenated gzip tar stream',parts=writer.parts,manifest_sha256=e.digest_file(out/'MANIFEST.json')))
   (out/'SHA256SUMS').write_text(''.join(v['sha256']+'  '+v['name']+'\n' for v in writer.parts))
  shutil.copyfile(engine_path,out/'preservation_engine.py');shutil.copyfile(__file__,out/'archive_numerical_repair.py')
  shutil.copyfile(a.root.parent/'PhysGaussianReleaseBackup_20261027_P2G/RESTORE.py',out/'RESTORE.py')
  (out/'README.md').write_text('# PhysGaussian numerical repair and formal follow-up\n\nFull new cloud records, including failed trials, early/late phase states, same-input replays, finite candidate screens, fresh controls and formal quality/timing. Join ALL payload parts in PARTS.json order, verify SHA256, restore with RESTORE.py to a new empty directory, then verify every manifest entry. Clone alone does not fetch Release attachments.\n\nDependencies: source/model in physgaussian-cloud-preservation-20261015; base driver and N15 in physgaussian-p2g-tests-20261026. Conda binaries and rebuildable Python caches excluded. Original cloud files retained. No raw payload on the control workstation. See separate final report for outcome; do not assume an optimization passed.\n')
  class FileResponse:
   def __init__(self,path):self.f=path.open('rb')
   def iter_content(self,n):return iter(lambda:self.f.read(n),b'')
   def close(self):self.f.close()
  class LocalReader:
   def download(self,asset):return FileResponse(out/asset['name'])
  parts=json.loads((out/'PARTS.json').read_text())['parts'];assets=[dict(name=v['name'],size=v['bytes'],id=None) for v in parts]
  progress('AUDITING_FULL_LOCAL_ARCHIVE')
  proof=e.verify_payload(LocalReader(),out,assets)
  e.dump(out/'CLOUD_ARCHIVE_AUDIT.json',dict(status='VERIFIED_LOCAL_ARCHIVE_ONLY',verification=proof,not_GitHub_readback=True))
  progress('AUDITED_UPLOAD_PENDING',files=json.loads((out/'MANIFEST.json').read_text())['regular_files'])
  print('PACK_AND_ALL_FILE_SHA_AUDIT_COMPLETE',flush=True)
 else:
  if not a.release:raise ValueError('explicit release ID required')
  if json.loads((out/'CLOUD_ARCHIVE_AUDIT.json').read_text())['status']!='VERIFIED_LOCAL_ARCHIVE_ONLY':raise RuntimeError('cloud audit incomplete')
  token=os.environ.pop('P2G_ARCHIVE_TOKEN');gh=e.GitHub(token);del token
  repo=gh.api('GET','/repos/'+e.REPO)
  if not repo['private']:raise RuntimeError('expected private repository')
  release=gh.api('GET','/repos/'+e.REPO+'/releases/'+str(a.release))
  if release['tag_name']!='physgaussian-p2g-numerical-repair-20261027':raise RuntimeError('unexpected release')
  progress('UPLOADING',release_id=a.release)
  files=[out/v['name'] for v in json.loads((out/'PARTS.json').read_text())['parts']]
  files += [out/n for n in ['MANIFEST.json','PARTS.json','SHA256SUMS','CLOUD_ARCHIVE_AUDIT.json','README.md','RESTORE.py','preservation_engine.py','archive_numerical_repair.py']]
  records=[]
  for path in files:
   asset=gh.upload(release,path);records.append(dict(name=path.name,asset_id=asset['id'],bytes=path.stat().st_size,sha256=e.digest_file(path)))
   e.dump(out/'UPLOAD_RECEIPT.json',dict(status='UPLOADING_NOT_READBACK_VERIFIED',release_id=a.release,assets=records))
  e.dump(out/'UPLOAD_RECEIPT.json',dict(status='UPLOADED_AWAITING_READBACK',release_id=a.release,assets=records))
  progress('UPLOADED_AWAITING_READBACK',release_id=a.release,assets=len(records))
  print('ALL_FILES_UPLOADED_READBACK_STILL_REQUIRED',flush=True)

if __name__=='__main__':main()
