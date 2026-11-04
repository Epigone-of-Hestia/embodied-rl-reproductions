"""Archive only this Gaussian-Fluids task and its deliverables; never stage parent Git changes."""
import hashlib,json,os,re,tarfile,zipfile
from pathlib import Path
R=Path(__file__).resolve().parent;A=R.parent;O=R.parents[2]/'会议与计划/20261105_GaussianFluids双设计/展示文件';D=R/'archive_local';D.mkdir(exist_ok=True)
assert not (D/'PACKAGE.json').exists(),'Immutable package exists; reconcile before retry'
assert json.loads((R/'FINAL_CLOUD_STATUS.json').read_text())['status']=='shutdown'
assert json.loads((R/'CLOUD_GITHUB_READBACK.json').read_text())['status']=='VERIFIED_FULL_READBACK'
def digest(b):return hashlib.sha256(b).hexdigest()
# Avoid duplicating large historical extracts; their exact bytes are in these preserved packages.
bundled={}
packages=[A/'audit_results.zip',A/'五步设计执行/design_screening_verified.tar.gz',A/'五步设计执行/native_capture.tar.gz']
for p in packages:
 assert p.exists()
 if p.suffix=='.zip':
  with zipfile.ZipFile(p) as z:
   for v in z.infolist():
    if not v.is_dir():bundled.setdefault(digest(z.read(v)),dict(package=p.relative_to(A).as_posix(),member=v.filename))
 else:
  with tarfile.open(p,'r:gz') as z:
   for v in z:
    if v.isfile():bundled.setdefault(digest(z.extractfile(v).read()),dict(package=p.relative_to(A).as_posix(),member=v.name))
files=[];reuse=[];excluded=[];snapshot=[]
skipdirs={'node_modules','__pycache__','.git','archive_local','db','incremental_db','output_files.tmp'}
token=re.compile(rb'(?:eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})')
def visit(base,prefix):
 for directory,dirs,names in os.walk(base,followlinks=False):
  folder=Path(directory)
  dirs[:]=[n for n in dirs if n not in skipdirs and not (folder/n).is_symlink() and not (folder/n).is_junction()]
  for name in sorted(names):
   p=folder/name
   if p.is_symlink() or p.name=='process.lock':excluded.append(str(p.relative_to(base)));continue
   rel=p.relative_to(base);arc=prefix+'/'+rel.as_posix();b=p.read_bytes();sha=digest(b)
   if p.suffix.lower() in ['.py','.js','.mjs','.json','.txt','.log','.md'] and len(b)<10*1024*1024:
    assert not token.search(b),'Possible credential in '+str(rel)
   row=dict(path=arc,size=len(b),sha256=sha)
   if base==A and any(x in rel.parts for x in ['measured','native_readback','screening_readback']) and sha in bundled:
    reuse.append(dict(**row,bundled_in=bundled[sha]));continue
   files.append(row);snapshot.append((p,arc,sha))
visit(A,'reproduction');visit(O,'display')
manifest=dict(scope='This Gaussian-Fluids audit, screening, overnight sources/RTL/PPA/evidence, prior verified raw-data packages, current display files. Quartus rebuild databases, Python caches, dependency junction and runtime locks excluded; historical extracts deduplicated only by exact SHA into included bundles. Cloud 322MB package stays GitHub/server only.',files=files,reused_exact_members=reuse,excluded_rebuild_directories=sorted(skipdirs),excluded_runtime=excluded)
mb=json.dumps(manifest,ensure_ascii=False,indent=2).encode();archive=D/'GaussianFluids_local_reproduction.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p,arc,sha in snapshot:
  b=p.read_bytes();assert digest(b)==sha,'File changed while archiving: '+str(p);z.writestr(arc,b)
 z.writestr('MANIFEST.json',mb)
parts=[]
with archive.open('rb') as f:
 while True:
  b=f.read(16*1024*1024)
  if not b:break
  name=f'local_reproduction.part{len(parts):03}';(D/name).write_bytes(b);parts.append(dict(name=name,size=len(b),sha256=digest(b)))
pkg=dict(status='PACKED',archive=archive.name,archive_size=archive.stat().st_size,archive_sha256=digest(archive.read_bytes()),manifest_sha256=digest(mb),files=len(files),reused_exact_members=len(reuse),parts=parts)
(D/'PACKAGE.json').write_text(json.dumps(pkg,indent=2));(D/'MANIFEST.json').write_bytes(mb);print(json.dumps({k:v for k,v in pkg.items() if k!='parts'}))
