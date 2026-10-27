"""Full GitHub asset readback in bounded workstation RAM, never raw disk."""
from pathlib import Path
import argparse,base64,concurrent.futures,hashlib,json,subprocess,sys,time,threading,urllib.request,urllib.error,urllib.parse

REPO='Epigone-of-Hestia/embodied-rl-reproductions'
META_PREFIX='PhysGaussianP2G_20261026/continuous_archive_20261027/'
METADATA=['MANIFEST.json','PARTS.json','SHA256SUMS','CLOUD_ARCHIVE_AUDIT.json','README.md','RESTORE.py','preservation_engine.py','archive_numerical_repair.py']

def validate(folder):
 raw=(folder/'MANIFEST.json').read_bytes();manifest=json.loads(raw);parts=json.loads((folder/'PARTS.json').read_text())
 if hashlib.sha256(raw).hexdigest()!=parts['manifest_sha256']:raise ValueError('manifest identity mismatch')
 rows=parts['parts'];names=[p['name'] for p in rows]
 if not rows or len(set(names))!=len(names):raise ValueError('empty or duplicate parts')
 for p in rows:
  if Path(p['name']).name!=p['name'] or p['bytes']<=0 or len(p['sha256'])!=64:raise ValueError('unsafe part identity')
 audit=json.loads((folder/'CLOUD_ARCHIVE_AUDIT.json').read_text())
 if audit['status']!='VERIFIED_LOCAL_ARCHIVE_ONLY':raise ValueError('cloud audit missing')
 if audit['verification']['file_entries_verified']!=manifest['regular_files'] or audit['verification']['source_bytes_verified']!=manifest['source_bytes']:raise ValueError('audit counts differ')
 return manifest,parts,audit

def safe_redirect(url):
 u=urllib.parse.urlsplit(url);host=u.hostname or ''
 return u.scheme=='https' and (host.endswith('.githubusercontent.com') or host.endswith('.github.com'))

class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None

class GhResponse:
 """Official CLI transport, pipe only, bounded RAM and per-asset lifetime."""
 def __init__(self,asset):
  self.p=subprocess.Popen(['gh','api',f'repos/{REPO}/releases/assets/{asset["id"]}?download=1&nonce={time.time_ns()}','-H','Accept: application/octet-stream'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=1024*1024)
  self.timer=threading.Timer(1200,self.p.kill);self.timer.start()
 def read(self,n):return self.p.stdout.read(n)
 def __enter__(self):return self
 def __exit__(self,kind,value,trace):
  if kind is not None and self.p.poll() is None:self.p.kill()
  self.p.stdout.close()
  try:code=self.p.wait(timeout=15)
  except subprocess.TimeoutExpired:self.p.kill();self.p.wait();code=-1
  finally:self.timer.cancel()
  if kind is None and code:raise RuntimeError('official CLI stream ended unsuccessfully')

def main():
 p=argparse.ArgumentParser();p.add_argument('--metadata',type=Path,required=True);p.add_argument('--release',type=int,required=True);p.add_argument('--metadata-commit',required=True);p.add_argument('--wait-upload',action='store_true');p.add_argument('--transport',choices=['gh','urllib'],default='gh');a=p.parse_args()
 manifest,parts,audit=validate(a.metadata)
 sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'数值分析_20261027'))
 import archive_publish as gh
 if not gh.api('')['private']:raise RuntimeError('private repository required')
 tree=gh.tree(a.metadata_commit);proofs={}
 for name in METADATA:
  expected=(a.metadata/name).read_bytes();entry=tree[META_PREFIX+name]
  blob=base64.b64decode(gh.api('git/blobs/'+entry['sha'])['content'])
  if blob!=expected:raise RuntimeError('fixed metadata Git bytes differ '+name)
  proofs[name]=dict(bytes=len(expected),sha256=hashlib.sha256(expected).hexdigest(),git_blob=entry['sha'])
 assets_list=gh.api(f'releases/{a.release}/assets?per_page=100');assets={v['name']:v for v in assets_list}
 if len(assets)!=len(assets_list):raise RuntimeError('duplicate assets')
 secret=subprocess.check_output(['gh','auth','token'],stderr=subprocess.DEVNULL,timeout=15).decode().strip() if a.transport=='urllib' else None
 def download(asset):
  if a.transport=='gh':return GhResponse(asset)
  req=urllib.request.Request(f'https://api.github.com/repos/{REPO}/releases/assets/{asset["id"]}?download=1&nonce={time.time_ns()}',headers={'Authorization':'Bearer '+secret,'Accept':'application/octet-stream','User-Agent':'PhysGaussian-continuous-readback'})
  try:return urllib.request.build_opener(NoRedirect).open(req,timeout=45)
  except urllib.error.HTTPError as error:
   if error.code not in [301,302,303,307,308]:raise RuntimeError('asset HTTP failure '+str(error.code)) from None
   location=error.headers.get('Location','');error.close()
   if not safe_redirect(location):raise RuntimeError('unapproved redirect domain')
   return urllib.request.urlopen(location,timeout=60)
 proofdir=a.metadata/'part_readback';proofdir.mkdir(exist_ok=True)
 def asset_for(row):
  if not a.wait_upload:return assets[row['name']]
  deadline=time.monotonic()+1800
  while time.monotonic()<deadline:
   matches=[v for v in gh.api(f'releases/{a.release}/assets?per_page=100') if v['name']==row['name']]
   if len(matches)>1:raise RuntimeError('duplicate pending asset')
   if matches and matches[0]['state']=='uploaded':return matches[0]
   time.sleep(5)
  raise RuntimeError('bounded wait for uploaded part expired '+row['name'])
 def verify(row):
  asset=asset_for(row);dest=proofdir/(row['name']+'.json')
  if asset['size']!=row['bytes']:raise RuntimeError('asset size mismatch')
  if asset.get('digest') not in [None,'sha256:'+row['sha256']]:raise RuntimeError('asset server digest mismatch')
  if dest.exists():
   old=json.loads(dest.read_text())
   if old.get('verified') and old['asset_id']==asset['id'] and old['sha256']==row['sha256'] and old['bytes']==row['bytes']:return old
   raise RuntimeError('conflicting readback receipt')
  for attempt in range(3):
   try:
    h=hashlib.sha256();count=0;mark=64*1024*1024;start=time.monotonic()
    with download(asset) as response:
     for block in iter(lambda:response.read(1024*1024),b''):
      h.update(block);count+=len(block)
      if count>=mark:print('RAM_READBACK',row['name'],count,flush=True);mark+=64*1024*1024
    if count!=row['bytes'] or h.hexdigest()!=row['sha256']:raise RuntimeError('full readback SHA mismatch')
    proof=dict(**row,asset_id=asset['id'],verified=True,seconds=time.monotonic()-start,scope='full remote asset readback in bounded RAM; no raw payload file')
    dest.write_text(json.dumps(proof,indent=2));print('REMOTE_PART_VERIFIED',row['name'],flush=True);return proof
   except Exception as error:
    print('READBACK_RETRY',row['name'],attempt+1,type(error).__name__,flush=True)
    if attempt==2:raise RuntimeError('bounded part readback failed '+row['name']) from None
    time.sleep(2)
 with concurrent.futures.ThreadPoolExecutor(max_workers=min(6,len(parts['parts']))) as pool:partproof=list(pool.map(verify,parts['parts']))
 assets_list=gh.api(f'releases/{a.release}/assets?per_page=100');assets={v['name']:v for v in assets_list}
 if len(assets)!=len(assets_list):raise RuntimeError('duplicate assets after payload readback')
 small=[]
 for name in METADATA:
  expected=(a.metadata/name).read_bytes();asset=assets[name]
  with download(asset) as response:got=response.read(len(expected)+1)
  if got!=expected:raise RuntimeError('small asset byte mismatch '+name)
  small.append(dict(name=name,asset_id=asset['id'],bytes=len(got),sha256=hashlib.sha256(got).hexdigest()))
 receipt=dict(status='VERIFIED_REMOTE_PAYLOAD_AND_BOUND_FILE_AUDIT',release_id=a.release,metadata_commit=a.metadata_commit,
  manifest_sha256=parts['manifest_sha256'],cloud_audit_sha256=hashlib.sha256((a.metadata/'CLOUD_ARCHIVE_AUDIT.json').read_bytes()).hexdigest(),
  file_entries_verified=manifest['regular_files'],source_bytes_verified=manifest['source_bytes'],parts=partproof,small_assets=small,metadata_git=proofs,
  verification_method='Every remote part fully hashed; same ordered compressed bytes independently decompressed and every file hashed in cloud. Bound to immutable Git metadata.',
  raw_payload_saved_to_workstation=False,original_cloud_data_deleted=False,download_transport=a.transport,time_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))
 (a.metadata/'VERIFICATION.json').write_text(json.dumps(receipt,indent=2));print('CONTINUOUS_ARCHIVE_FULLY_VERIFIED',flush=True)

if __name__=='__main__':main()
