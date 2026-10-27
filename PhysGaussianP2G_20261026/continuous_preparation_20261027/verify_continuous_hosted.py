"""One previously authorized manual hosted check, hard-capped at 15 minutes."""
from pathlib import Path
import base64,hashlib,json,os
import preservation_engine as e

RELEASE_ID=425219548;TAG='physgaussian-p2g-numerical-repair-20261027'
COMMIT='b7b05381a763c583df4f083275ec3c615fc62974'
PREFIX='PhysGaussianP2G_20261026/continuous_archive_20261027/'
NAMES=['MANIFEST.json','PARTS.json','SHA256SUMS','CLOUD_ARCHIVE_AUDIT.json','README.md','RESTORE.py','preservation_engine.py','archive_numerical_repair.py']

def main():
 if os.environ.get('GITHUB_ACTIONS')!='true' or os.environ.get('GITHUB_REPOSITORY')!=e.REPO:raise RuntimeError('expected GitHub-hosted repository runner')
 gh=e.GitHub(os.environ.pop('GH_TOKEN'));e.TAG=TAG;e.META_PATH=PREFIX.rstrip('/')
 if not gh.api('GET','/repos/'+e.REPO)['private']:raise RuntimeError('private repository required')
 release=gh.api('GET','/repos/'+e.REPO+'/releases/'+str(RELEASE_ID))
 if release['tag_name']!=TAG or not release['draft']:raise RuntimeError('expected draft identity')
 work=Path(os.environ['RUNNER_TEMP'])/'continuous-p2g-verification';work.mkdir(exist_ok=False)
 assets=gh.assets(RELEASE_ID);by_name={v['name']:v for v in assets}
 if len(by_name)!=len(assets):raise RuntimeError('duplicate asset')
 tree=gh.api('GET','/repos/'+e.REPO+'/git/trees/'+COMMIT+'?recursive=1')
 if tree.get('truncated'):raise RuntimeError('truncated fixed tree')
 mapping={v['path']:v for v in tree['tree'] if v['type']=='blob'};metadata=[];git_proofs={}
 for name in NAMES:
  with gh.download(by_name[name]) as response:data=response.content
  entry=mapping[PREFIX+name];fixed=base64.b64decode(gh.api('GET','/repos/'+e.REPO+'/git/blobs/'+entry['sha'])['content'])
  if data!=fixed:raise RuntimeError('immutable metadata mismatch')
  (work/name).write_bytes(data);identity=dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest());metadata.append(dict(name=name,asset_id=by_name[name]['id'],**identity));git_proofs[name]=dict(git_blob=entry['sha'],**identity)
 manifest=json.loads((work/'MANIFEST.json').read_bytes());parts=json.loads((work/'PARTS.json').read_bytes());audit=json.loads((work/'CLOUD_ARCHIVE_AUDIT.json').read_bytes())
 if hashlib.sha256((work/'MANIFEST.json').read_bytes()).hexdigest()!=parts['manifest_sha256']:raise RuntimeError('manifest binding mismatch')
 if audit['status']!='VERIFIED_LOCAL_ARCHIVE_ONLY' or audit['verification']['file_entries_verified']!=manifest['regular_files']:raise RuntimeError('cloud audit binding differs')
 proof=e.verify_payload(gh,work,assets)
 if proof['file_entries_verified']!=manifest['regular_files'] or proof['source_bytes_verified']!=manifest['source_bytes']:raise RuntimeError('remote restored scope differs')
 receipt=dict(status='VERIFIED_REMOTE_PAYLOAD_AND_BOUND_FILE_AUDIT',release_id=RELEASE_ID,metadata_commit=COMMIT,
  manifest_sha256=parts['manifest_sha256'],cloud_audit_sha256=hashlib.sha256((work/'CLOUD_ARCHIVE_AUDIT.json').read_bytes()).hexdigest(),
  file_entries_verified=proof['file_entries_verified'],source_bytes_verified=proof['source_bytes_verified'],parts=proof['parts'],small_assets=metadata,metadata_git=git_proofs,
  verification_method='Every GitHub part fully downloaded and hashed; ordered remote stream independently decompressed and every file hashed on GitHub-hosted runner; bound to immutable Git metadata and cloud audit.',
  verification_location='GitHub-hosted standard ubuntu-24.04 runner',actions_run_url='https://github.com/'+e.REPO+'/actions/runs/'+os.environ['GITHUB_RUN_ID'],actions_run_id=int(os.environ['GITHUB_RUN_ID']),actions_head_sha=os.environ['GITHUB_SHA'],timeout_minutes=15,
  raw_payload_saved_to_workstation=False,original_cloud_data_deleted=False,new_GPU_runs=0,time_utc=e.stamp())
 raw=e.dump(work/'VERIFICATION.json',receipt);asset=gh.upload(release,work/'VERIFICATION.json')
 with gh.download(asset) as response:
  if response.content!=raw:raise RuntimeError('verification receipt readback differs')
 print(json.dumps(dict(status='VERIFIED',files=proof['file_entries_verified'],source_bytes=proof['source_bytes_verified'],verification_asset_id=asset['id'])),flush=True)

if __name__=='__main__':
 try:main()
 except BaseException as error:print(json.dumps(dict(status='FAILED',type=type(error).__name__)),flush=True);raise SystemExit(1)
