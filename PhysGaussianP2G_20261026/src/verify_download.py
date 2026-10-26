from pathlib import Path
import hashlib,json,tarfile
root=Path(__file__).resolve().parents[1]/'实测证据'
archive=root/'campaign-v4b-20261026-evidence.tar.gz'
expected='919cdad2f8c24efaa839b2988c3421fb39944058decc77f4c0d1e25b895968f4'
if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected:raise RuntimeError('archive SHA mismatch')
seen=set()
with tarfile.open(archive,'r:gz') as tar:
    for m in tar.getmembers():
        path=(root/m.name).resolve()
        if not path.is_relative_to(root.resolve()) or m.name in seen or not (m.isdir() or m.isfile()):raise RuntimeError('unsafe archive member')
        seen.add(m.name)
    dest=root/'campaign-v4b-20261026-evidence'
    if dest.exists():raise RuntimeError('refuse overwriting old evidence')
    tar.extractall(root,filter='data')
manifest=json.loads((dest/'MANIFEST.json').read_text());checked=[]
for row in manifest['files']:
    p=dest/row['path']
    if p.stat().st_size!=row['bytes'] or hashlib.sha256(p.read_bytes()).hexdigest()!=row['sha256']:raise RuntimeError('file mismatch '+row['path'])
    checked.append(row['path'])
extras=[p.relative_to(dest).as_posix() for p in dest.rglob('*') if p.is_file() and p.relative_to(dest).as_posix() not in checked+['MANIFEST.json']]
if extras:raise RuntimeError('unexpected extras')
receipt={'status':'PASS','archive_sha256':expected,'archive_bytes':archive.stat().st_size,'files_checked':len(checked),'extras':extras,'scope':'small evidence only; model/NPZ/raw traces remain cloud, not a complete disaster recovery backup'}
(root/'本机回读核验.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(receipt,ensure_ascii=False))
