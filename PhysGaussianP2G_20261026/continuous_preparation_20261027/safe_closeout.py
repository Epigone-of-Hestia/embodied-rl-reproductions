"""Authorized final power-off core of AutoDL's shutdown procedure.
Preconditions: exact instance, all GPU work complete, published verified backup.
Does not run the stock helper's unrelated Trash cleanup. No scheduling/timer.
"""
from pathlib import Path
import argparse,datetime,hashlib,json,os,secrets,signal,subprocess

EXPECTED_HOST='autodl-container-rml149b1gp-8b0e78f7'

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path,value):path.write_text(json.dumps(value,indent=2))
def supervisors():
 rows=[]
 for p in Path('/proc').iterdir():
  if not p.name.isdigit():continue
  try:
   args=p.joinpath('cmdline').read_bytes().split(b'\0')
   if not any(Path(x.decode(errors='replace')).name=='supervisord' for x in args if x):continue
   if p.stat().st_uid!=0:raise RuntimeError('unexpected supervisor owner')
   start=p.joinpath('stat').read_text().rsplit(') ',1)[1].split()[19]
   rows.append(dict(pid=int(p.name),starttime=start))
  except (FileNotFoundError,ProcessLookupError,PermissionError):continue
 return rows

def check(root,out):
 if subprocess.check_output(['hostname'],text=True).strip()!=EXPECTED_HOST:raise RuntimeError('wrong instance')
 formal=json.loads((root/'numerical-repair-20261027/formal-v1/status.json').read_text())
 if formal['status']!='COMPLETED_FORMAL_FOLLOWUP':raise RuntimeError('formal task not complete')
 global_state=json.loads((root/'numerical-repair-20261027/global-precision-v2/status.json').read_text())
 if global_state['status']!='COMPLETED_GLOBAL_PRECISION_FOLLOWUP':raise RuntimeError('global precision task incomplete')
 apps=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,process_name,used_gpu_memory','--format=csv'],text=True)
 if len(apps.strip().splitlines())>1:raise RuntimeError('GPU still has a compute task')
 proof=json.loads((out/'VERIFICATION.json').read_text());pub=json.loads((out/'RELEASE_PUBLICATION.json').read_text())
 if proof['status']!='VERIFIED_REMOTE_PAYLOAD_AND_BOUND_FILE_AUDIT' or pub['status']!='VERIFIED_PUBLISHED':raise RuntimeError('backup not fully verified and published')
 if proof['release_id']!=pub['release_id']:raise RuntimeError('release identity mismatch')
 manifest=json.loads((out/'MANIFEST.json').read_text());parts=json.loads((out/'PARTS.json').read_text())['parts']
 if proof['manifest_sha256']!=digest(out/'MANIFEST.json') or proof['cloud_audit_sha256']!=digest(out/'CLOUD_ARCHIVE_AUDIT.json'):raise RuntimeError('archive proof hash mismatch')
 if manifest['regular_files']!=proof['file_entries_verified'] or manifest['source_bytes']!=proof['source_bytes_verified']:raise RuntimeError('archive scope mismatch')
 expected={p['name']:(p['bytes'],p['sha256']) for p in parts}
 actual={p['name']:(p['bytes'],p['sha256']) for p in proof['parts'] if p.get('verified')}
 if actual!=expected:raise RuntimeError('not all parts verified')
 rows=supervisors()
 if len(rows)!=1:raise RuntimeError('supervisor must be unique')
 return proof,rows[0]

def main():
 p=argparse.ArgumentParser();p.add_argument('phase',choices=['prepare','signal']);p.add_argument('--root',type=Path,required=True);p.add_argument('--archive',type=Path,required=True);p.add_argument('--nonce');a=p.parse_args()
 proof,supervisor=check(a.root,a.archive);path=a.archive/'SHUTDOWN_INTENT.json'
 if a.phase=='prepare':
  if path.exists():raise RuntimeError('existing shutdown intent must be reconciled')
  data=dict(status='AUTHORIZED_SIGNAL_PREPARED',host=EXPECTED_HOST,nonce=secrets.token_hex(16),supervisor=supervisor,
   authorization='User explicitly requested continuing all useful 3080Ti tasks, then shutting down this instance when GPU work is complete.',
   archive_release_id=proof['release_id'],archive_verification_sha256=digest(a.archive/'VERIFICATION.json'),
   time_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),instance_released=False,cloud_data_deleted=False)
  write(path,data);print('SHUTDOWN_PREPARED',data['nonce'],flush=True)
 else:
  data=json.loads(path.read_text())
  if data['status']!='AUTHORIZED_SIGNAL_PREPARED' or data['nonce']!=a.nonce or data['supervisor']!=supervisor:raise RuntimeError('intent identity mismatch')
  if data['archive_verification_sha256']!=digest(a.archive/'VERIFICATION.json'):raise RuntimeError('proof changed')
  # These are the two actual stop operations in the platform-provided helper.
  # Only the exact root-owned supervisor is signalled, after a second readiness check.
  message='['+datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')+'] user execute shutdown command in container!\n'
  with open('/proc/1/fd/1','w') as log:log.write(message);log.flush()
  os.kill(supervisor['pid'],signal.SIGTERM)
  data.update(status='SUPERVISOR_STOP_SIGNAL_ACCEPTED',signal_time_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
  write(path,data);print('OFFICIAL_STOP_CORE_SIGNAL_ACCEPTED',flush=True)

if __name__=='__main__':main()
