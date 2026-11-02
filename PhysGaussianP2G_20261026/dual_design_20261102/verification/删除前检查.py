from pathlib import Path
import json,hashlib
W=Path(__file__).resolve().parent;P=W.parents[1];H=P/'复现与代码/MPM双设计_20261102';O=W/'展示文件'
r=json.loads((W/'归档核验.json').read_text());proof=json.loads((W/'proof_核验.json').read_text())
assert r['status']=='VERIFIED_REMOTE_ALL_BLOBS_AND_ZIP_MEMBERS' and proof['status']=='VERIFIED_IMMUTABLE_COMMIT_BYTES_AND_TREE'
z=H/'归档暂存/MPM双设计_完整实验资料_20261102.zip';assert hashlib.sha256(z.read_bytes()).hexdigest()==r['zip_sha256']
manifest=json.loads((H/'归档暂存/MANIFEST_SHA256.json').read_text())['members']
for n,x in manifest.items():
 if n.startswith('project/'):p=H/n.removeprefix('project/')
 elif n.startswith('presentation/'):p=O/n.removeprefix('presentation/')
 elif n.startswith('papers/reference_'):p=P/'论文PDF'/n.removeprefix('papers/reference_')
 elif n.startswith('papers/'):p=P/'论文PDF/MPM双设计_20261102'/n.removeprefix('papers/')
 else:continue
 b=p.read_bytes();assert len(b)==x['bytes'] and hashlib.sha256(b).hexdigest()==x['sha256'],n
print('PASS unchanged archived source, papers, presentation and ZIP before cleanup')
