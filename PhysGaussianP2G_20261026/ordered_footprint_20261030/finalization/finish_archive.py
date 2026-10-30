from pathlib import Path
import hashlib,json,sys,zipfile
B=Path(__file__).resolve().parent;W=B.parent;F=W.parent;ROOT=F.parent.parent;E=F/'证据'
sha=lambda b:hashlib.sha256(b).hexdigest()
core=json.loads((E/'保序并行_Git归档核验.json').read_text(encoding='utf-8'))
clean=json.loads((E/'保序并行_本机清理核验.json').read_text(encoding='utf-8-sig'))
assert core['status']=='VERIFIED_REMOTE_FINAL_FILES'and clean['archive_commit']==core['commit']
package=F/'MPM保序并行_完整交付_20261030.zip'
assert sha(package.read_bytes())==clean['package_sha256']
with zipfile.ZipFile(package)as z:
 manifest=json.loads(z.read('MANIFEST.json'))
 for n,row in manifest['files'].items():
  b=z.read(n);assert sha(b)==row['sha256']and len(b)==row['bytes']
for n,row in json.loads((W/'交付清单_SHA256.json').read_text(encoding='utf-8')).items():assert sha((W/'交付'/n).read_bytes())==row['sha256']
for row in clean['targets']:assert not Path(row['path']).exists()
sys.path.insert(0,str(ROOT/'复现与代码/PhysGaussian_P2G优化_20261026/数值分析_20261027'))
from finalize_archive import put
prefix='PhysGaussianP2G_20261026/ordered_footprint_20261030/finalization/'
paths=[ROOT/'CURRENT_STATUS.md',ROOT/'WORK_LOG.md',B/'cleanup_verified.ps1',Path(__file__),B/'package_archive.py',W/'交付清单_SHA256.json']
paths+=list(E.glob('保序并行_*.json'))
paths=[p for p in paths if p.name!='保序并行_收尾Git核验.json']
proof=put({prefix+p.name:p.read_bytes()for p in paths},'Record P2G final delivery verification, bounded cache cleanup and project handoff')
(E/'保序并行_收尾Git核验.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'status':proof['status'],'commit':proof['commit'],'files':len(proof['files']),'cache_bytes_removed':clean['bytes']}))
