"""Selective ZIP recovery from immutable Git chunks, RAM cache only, no large local archive."""
import base64,collections,hashlib,io,json,subprocess,urllib.request,zipfile
from pathlib import Path,PurePosixPath
N=Path(__file__).resolve().parent;R=N.parent;W=R.parents[1]
O=W/'会议与计划/20261105_GaussianFluids双设计/展示文件'
receipt=json.loads((O/'07_GitHub归档与核验.json').read_text());commit=receipt['commit'];repo=receipt['repo'];pkg=receipt['package'];prefix='GaussianFluids_20261104/overnight_20261105/local/'
token=subprocess.run(['D:/Tools/GitHubCLI/bin/gh.exe','auth','token'],capture_output=True,text=True,check=True).stdout.strip()
def api(p):
 req=urllib.request.Request('https://api.github.com/repos/'+repo+p,headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','User-Agent':'GF-selective-recovery'})
 with urllib.request.urlopen(req,timeout=90) as f:return json.load(f)
tree=api('/git/trees/'+commit+'?recursive=1');assert not tree.get('truncated');nodes={x['path']:x for x in tree['tree']}
class Parts(io.RawIOBase):
 def __init__(self):self.pos=0;self.cache=collections.OrderedDict();self.fetches=0
 def seekable(self):return True
 def readable(self):return True
 def tell(self):return self.pos
 def seek(self,n,whence=0):self.pos=n if whence==0 else self.pos+n if whence==1 else pkg['archive_size']+n;return self.pos
 def part(self,i):
  if i not in self.cache:
   row=pkg['parts'][i];v=api('/git/blobs/'+nodes[prefix+row['name']]['sha']);b=base64.b64decode(v['content']);assert len(b)==row['size'] and hashlib.sha256(b).hexdigest()==row['sha256'];self.cache[i]=b;self.fetches+=1
   if len(self.cache)>4:self.cache.popitem(last=False)
  self.cache.move_to_end(i);return self.cache[i]
 def read(self,n=-1):
  if n<0:n=pkg['archive_size']-self.pos
  chunks=[];remaining=min(n,pkg['archive_size']-self.pos)
  while remaining>0:
   i,j=divmod(self.pos,16*1024*1024);b=self.part(i);count=min(remaining,len(b)-j);assert count>0;chunks.append(b[j:j+count]);self.pos+=count;remaining-=count
  return b''.join(chunks)
stream=Parts();rows=[]
with zipfile.ZipFile(stream) as z:
 manifest=json.loads(z.read('MANIFEST.json'));expected={x['path']:x for x in manifest['files']}
 for name in z.namelist():
  if not name.startswith('reproduction/'):continue
  rel=name[len('reproduction/'):];p=PurePosixPath(rel);assert not p.is_absolute() and '..' not in p.parts
  want=(rel.startswith(('official/','cloud_adapter/','cloud_runtime_overnight_20261105/')) and not rel.endswith('process.lock')) or rel in ['cloud_worker.py','profile_official.py','MEASURED_SUMMARY.json','SOURCE_MANIFEST.json','ring_collide_advance_stages.taichi.txt','五步闭环_20261105/profile_candidate.py'] or ('/' not in rel and rel.endswith(('_stages.taichi.txt','_stages.json')))
  if not want:continue
  b=z.read(name);row=expected[name];assert hashlib.sha256(b).hexdigest()==row['sha256'];target=R/rel;target.parent.mkdir(parents=True,exist_ok=True);assert not target.exists();target.write_bytes(b);rows.append(dict(path=rel,sha256=row['sha256'],bytes=len(b)))
(N/'RECOVERY.json').write_text(json.dumps(dict(status='VERIFIED_SELECTED_RECOVERY',commit=commit,parts_fetched_in_RAM=stream.fetches,big_archive_written_locally=False,files=rows),ensure_ascii=False,indent=2),encoding='utf8')
print('Recovered',len(rows),'verified source/metadata files;',stream.fetches,'RAM-only part fetches; no original experiment arrays downloaded')
