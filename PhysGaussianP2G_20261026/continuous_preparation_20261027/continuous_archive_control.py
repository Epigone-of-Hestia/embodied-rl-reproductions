"""Small-file Git/Release closeout. Raw payload never passes through this script."""
from pathlib import Path
import argparse,base64,datetime,hashlib,json,re,subprocess,sys

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;DATA=HERE/'连续验收_20261027';META=DATA/'metadata'
sys.path.insert(0,str(ROOT/'数值分析_20261027'))
import archive_publish as gh
from finalize_archive import put
TAG='physgaussian-p2g-numerical-repair-20261027'
METADATA=['MANIFEST.json','PARTS.json','SHA256SUMS','CLOUD_ARCHIVE_AUDIT.json','README.md','RESTORE.py','preservation_engine.py','archive_numerical_repair.py']
PREFIX=gh.PREFIX+'continuous_archive_20261027/'

def write(name,value):
 DATA.mkdir(exist_ok=True);(DATA/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')

def release():
 rows=gh.api('releases?per_page=100');found=[r for r in rows if r['tag_name']==TAG]
 if len(found)!=1:raise RuntimeError('unique expected release missing')
 return found[0]

def metadata():
 from verify_continuous_archive import validate
 validate(META)
 proof=put({PREFIX+n:(META/n).read_bytes() for n in METADATA},'Preserve immutable 20261027 continuous P2G raw archive identities')
 write('METADATA_GIT_VERIFICATION.json',proof)
 repo=gh.api('')
 if not repo['private']:raise RuntimeError('private repository required')
 found=[r for r in gh.api('releases?per_page=100') if r['tag_name']==TAG]
 if len(found)>1:raise RuntimeError('duplicate tag')
 if found:r=found[0]
 else:
  try:r=gh.api('releases',dict(tag_name=TAG,target_commitish=proof['commit'],name='PhysGaussian P2G numerical diagnosis and formal follow-up — 2026-10-27',draft=True,prerelease=False,make_latest='false',body='Full new cloud numerical diagnosis and formal follow-up. Draft pending complete payload readback. No raw arrays stored on the control workstation.'))
  except RuntimeError:
   found=[r for r in gh.api('releases?per_page=100') if r['tag_name']==TAG]
   if len(found)!=1:raise
   r=found[0]
 write('RELEASE_DRAFT.json',dict(release_id=r['id'],tag=TAG,draft=r['draft'],metadata_commit=proof['commit'],url=r['html_url']))
 print(json.dumps(dict(release_id=r['id'],metadata_commit=proof['commit'],draft=r['draft'])))

def publish():
 v=json.loads((META/'VERIFICATION.json').read_text())
 if v['status']!='VERIFIED_REMOTE_PAYLOAD_AND_BOUND_FILE_AUDIT':raise RuntimeError('full payload readback incomplete')
 r=release()
 if r['id']!=v['release_id']:raise RuntimeError('release identity differs')
 expected=(META/'VERIFICATION.json').read_bytes();assets=gh.api(f'releases/{r["id"]}/assets?per_page=100')
 existing=[x for x in assets if x['name']=='VERIFICATION.json']
 if len(existing)>1:raise RuntimeError('duplicate verification asset')
 if not existing:
  command=['gh','release','upload',TAG,str(META/'VERIFICATION.json'),'--repo',gh.REPO]
  result=subprocess.run(command,capture_output=True,timeout=120)
  existing=[x for x in gh.api(f'releases/{r["id"]}/assets?per_page=100') if x['name']=='VERIFICATION.json']
  if len(existing)!=1:raise RuntimeError('verification upload not reconciled')
 got=gh.api(f'releases/assets/{existing[0]["id"]}?download=1',raw=True)
 if got!=expected:raise RuntimeError('verification asset full readback differs')
 body=(f'Full new cloud records: {v["file_entries_verified"]:,} files; {v["source_bytes_verified"]:,} source bytes. '
       'Includes failed attempts, early/late complete replay states, finite candidate screens, independent baseline controls, formal five-trial quality tests and conditional timing. '
       'Every remote payload part fully read back and SHA256-verified in bounded RAM; the identical ordered compressed parts were independently decompressed and every file hashed in cloud. '
       'Raw payload never saved to the control workstation. See VERIFICATION.json, immutable metadata commit '+v['metadata_commit']+'. '
       'Restore ALL parts in PARTS.json order using RESTORE.py into a new empty directory. Git clone alone does not fetch Release assets. '
       'Dependencies: official source/model in physgaussian-cloud-preservation-20261015; original trajectory driver/N15 in physgaussian-p2g-tests-20261026. '
       'See final report for outcomes; archive availability does not imply any optimization passed.')
 try:gh.api('releases/'+str(r['id']),dict(draft=False,make_latest='false',body=body),'PATCH')
 except RuntimeError:
  if release()['draft']:raise
 current=release()
 if current['draft'] or current['body']!=body:raise RuntimeError('publication state differs')
 proof=dict(status='VERIFIED_PUBLISHED',release_id=r['id'],tag=TAG,url=current['html_url'],verification_sha256=hashlib.sha256(expected).hexdigest(),time_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
 (META/'RELEASE_PUBLICATION.json').write_text(json.dumps(proof,indent=2));print(json.dumps(proof))

def adopt_hosted():
 from verify_continuous_archive import validate
 manifest,parts,audit=validate(META);run=gh.api('actions/runs/40479391661')
 prepared=json.loads((DATA/'HOSTED_WORKFLOW_PREPARATION.json').read_text())
 if run['status']!='completed' or run['conclusion']!='success' or run['head_sha']!=prepared['commit']:raise RuntimeError('exact hosted verification run not successful')
 r=release();assets=gh.api(f'releases/{r["id"]}/assets?per_page=100');by_name={v['name']:v for v in assets}
 raw=gh.api(f'releases/assets/{by_name["VERIFICATION.json"]["id"]}?download=1',raw=True);v=json.loads(raw)
 if v['status']!='VERIFIED_REMOTE_PAYLOAD_AND_BOUND_FILE_AUDIT' or v['actions_run_id']!=run['id'] or v['actions_head_sha']!=run['head_sha'] or v['release_id']!=r['id']:raise RuntimeError('hosted proof identity differs')
 if v['manifest_sha256']!=parts['manifest_sha256'] or v['cloud_audit_sha256']!=hashlib.sha256((META/'CLOUD_ARCHIVE_AUDIT.json').read_bytes()).hexdigest():raise RuntimeError('hosted metadata binding differs')
 if v['file_entries_verified']!=manifest['regular_files'] or v['source_bytes_verified']!=manifest['source_bytes']:raise RuntimeError('hosted full-file counts differ')
 expected={p['name']:(p['bytes'],p['sha256'],by_name[p['name']]['id']) for p in parts['parts']}
 actual={p['name']:(p['bytes'],p['sha256'],p['asset_id']) for p in v['parts'] if p['verified']}
 if expected!=actual:raise RuntimeError('hosted part identities differ')
 for name in METADATA:
  local=(META/name).read_bytes();proof=v['metadata_git'][name]
  if proof['bytes']!=len(local) or proof['sha256']!=hashlib.sha256(local).hexdigest():raise RuntimeError('hosted small metadata differs')
 (META/'VERIFICATION.json').write_bytes(raw)
 write('HOSTED_VERIFICATION_ADOPTION.json',dict(status='VERIFIED_EXACT_SUCCESSFUL_HOSTED_RUN_AND_RECEIPT',run_id=run['id'],head_sha=run['head_sha'],run_url=run['html_url'],verification_asset_id=by_name['VERIFICATION.json']['id'],verification_sha256=hashlib.sha256(raw).hexdigest(),raw_payload_on_workstation=False))
 print(json.dumps(dict(status='ADOPTED_HOSTED_FULL_REMOTE_VERIFICATION',files=v['file_entries_verified'],run_url=run['html_url'])))

def final():
 contents={}
 for p in HERE.rglob('*'):
  if not p.is_file() or '__pycache__' in p.parts:continue
  if p.suffix not in ['.py','.cu','.json','.md','.log','.png','.svg'] and not p.name.endswith('.tar.gz'):continue
  if p.stat().st_size>8_000_000:raise RuntimeError('unexpected oversized small evidence '+p.name)
  if p.name in ['CONTINUOUS_FINAL_GIT_VERIFICATION.json','CONTINUOUS_RECEIPT_GIT_VERIFICATION.json']:continue
  b=p.read_bytes()
  if p.suffix in ['.py','.cu','.json','.md','.log'] and re.search(rb'gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{25,}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----',b):raise RuntimeError('credential-like content refused')
  contents[gh.PREFIX+'continuous_preparation_20261027/'+p.relative_to(HERE).as_posix()]=b
 for name in ['P2G连续优化与正式验收总结_20261027.md','P2G连续优化与正式验收总结_20261027.pdf','P2G连续优化汇报资料包_20261027.zip']:
  path=ROOT/name
  if path.is_file():contents[gh.PREFIX+'reports/'+name]=path.read_bytes()
 for name in ['CURRENT_STATUS.md','WORK_LOG.md']:contents[gh.PREFIX+'continuous_project/'+name]=(ROOT.parent.parent/name).read_bytes()
 proof=put(contents,'Archive final continuous P2G diagnosis, measured conclusions, reports and verified closeout')
 write('CONTINUOUS_FINAL_GIT_VERIFICATION.json',proof);print(json.dumps(dict(commit=proof['commit'],files=len(proof['files']))))

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('phase',choices=['metadata','adopt_hosted','publish','final']);a=p.parse_args();globals()[a.phase]()
