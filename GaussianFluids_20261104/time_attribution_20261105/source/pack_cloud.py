import hashlib,io,json,shutil,tarfile,time
from pathlib import Path
N=Path(__file__).resolve().parent;H=N.parent;A=N/'archive';A.mkdir(exist_ok=True)
assert (N/'post.exit').read_text().strip()=='0';assert not (A/'PACKAGE.json').exists()
src=json.loads((N/'SOURCE_MANIFEST.json').read_text());checked=[]
for row in src['files']:
 p=H/'official'/row['path'];b=p.read_bytes();assert hashlib.sha256(b).hexdigest()==row['sha256'];q=N/'official_reference'/row['path'];q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b);checked.append(row)
(N/'SOURCE_CHECK.json').write_text(json.dumps(dict(status='VERIFIED',commit=src['commit'],files=checked),indent=2));e=N/'evidence';e.mkdir(exist_ok=True);shutil.copyfile(H/'design_native/taichi_kernel_nvptx_0005.ptx',e/'original_get_losses.ptx');shutil.copyfile(H/'overnight_20261105/profile_candidate.py',e/'actual_baseline_driver.py')
files=[]
for p in sorted(N.rglob('*')):
 rel=p.relative_to(N)
 if 'archive' in rel.parts or '__pycache__' in rel.parts:continue
 assert not p.is_symlink()
 if p.is_file():
  b=p.read_bytes();files.append(dict(path=rel.as_posix(),size=len(b),sha256=hashlib.sha256(b).hexdigest()))
manifest=json.dumps(dict(scope='Five complete original-algorithm timing runs, logs, outputs, profiler code, fixed official source, PTX role proof and analyses. No credentials. No new A/B hardware.',files=files),indent=2).encode();p=A/'GaussianFluids_time_attribution.tar.gz'
with tarfile.open(p,'w:gz') as z:
 for row in files:z.add(N/row['path'],arcname='evidence/'+row['path'],recursive=False)
 ti=tarfile.TarInfo('MANIFEST.json');ti.size=len(manifest);ti.mode=0o644;z.addfile(ti,io.BytesIO(manifest))
parts=[]
with p.open('rb') as f:
 while True:
  b=f.read(16*1024*1024)
  if not b:break
  name=f'cloud_results.part{len(parts):03}';(A/name).write_bytes(b);parts.append(dict(name=name,size=len(b),sha256=hashlib.sha256(b).hexdigest()))
pkg=dict(status='PACKED',archive=p.name,archive_size=p.stat().st_size,archive_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),manifest_sha256=hashlib.sha256(manifest).hexdigest(),files=len(files),parts=parts,build_time=time.time());(A/'PACKAGE.json').write_text(json.dumps(pkg,indent=2));(A/'MANIFEST.json').write_bytes(manifest);print(json.dumps(pkg))
