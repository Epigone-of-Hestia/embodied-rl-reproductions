"""Only prepare an auditable exact-file plan after cloud/local verification."""
from pathlib import Path
import hashlib,json,re
import archive_publish as archive
ROOT=archive.ROOT;WATCH=archive.WATCH;OUT=archive.OUT
cloud=json.loads((OUT/'CLOUD_VERIFICATION.json').read_text(encoding='utf-8'))
if cloud['status']!='VERIFIED_REMOTE_PAYLOAD_AND_MANIFEST':raise RuntimeError('cloud full verification required')
local=json.loads((OUT/'LOCAL_REMOTE_VERIFICATION.json').read_text(encoding='utf-8'))
if local['status']!='VERIFIED_REMOTE_ZIP_AND_ALL_FILES':raise RuntimeError('local-stage readback required')
manifest=json.loads((OUT/'LOCAL_MANIFEST.json').read_text(encoding='utf-8'))['files']
images={ROOT/m for m in re.findall(r'!\[[^]]*\]\(([^)]+)\)',(ROOT/'PhysGaussian_P2G优化实测报告_20261026.md').read_text(encoding='utf-8'))}
rows=[]
for prefix,base in [('p2g/',ROOT),('watcher/',WATCH)]:
    for key,entry in manifest.items():
        if not key.startswith(prefix):continue
        rel=Path(key[len(prefix):]);p=base/rel
        if not p.exists():continue
        selected=(rel.parts[0] in ['实测证据','制作核验','云端脚本快照','验收','工具'] or p.suffix in ['.gz']) if base==ROOT else rel.parts[0]=='public_reference'
        if not selected or p in images:continue
        if p.is_symlink() or not p.resolve().is_relative_to(base.resolve()):raise RuntimeError('unsafe cleanup source')
        raw=p.read_bytes()
        if len(raw)!=entry['bytes'] or hashlib.sha256(raw).hexdigest()!=entry['sha256']:raise RuntimeError('changed since verified backup '+key)
        rows.append({'path':str(p.resolve()),'bytes':entry['bytes'],'sha256':entry['sha256'],'proof':'verified Release local-stage ZIP member '+key,'kind':'verified_backup'})
archive_file=OUT/local['asset']
if archive_file.exists():rows.append({'path':str(archive_file.resolve()),'bytes':local['bytes'],'sha256':local['sha256'],'proof':'verified Release asset '+str(local['asset_id']),'kind':'verified_backup'})
for base in [ROOT,WATCH]:
    for p in base.rglob('*.pyc'):
        if '__pycache__' in p.parts and p.is_file() and not p.is_symlink():
            rows.append({'path':str(p.resolve()),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'proof':'rebuildable Python bytecode cache, intentionally excluded from archive','kind':'rebuildable_cache'})
reference=ROOT/'数值分析_20261027/mpm_utils_pinned.py'
if reference.exists():rows.append({'path':str(reference.resolve()),'bytes':reference.stat().st_size,'sha256':hashlib.sha256(reference.read_bytes()).hexdigest(),'proof':'rebuildable official source cache at fixed 8339ed6aa2cd5d50e1001a254a3d95aea678a956; source/model retained in prior release','kind':'rebuildable_cache'})
paths=[r['path'] for r in rows]
if len(paths)!=len(set(paths)):raise RuntimeError('duplicate cleanup target')
plan={'status':'PREPARED_VERIFIED_EXACT_FILE_PLAN','allowed_roots':[str(ROOT.resolve()),str(WATCH.resolve())],'files':rows,
 'bytes':sum(r['bytes'] for r in rows),'count':len(rows),'preserved':['final report PDF/MD/ZIP','numerical explanation','six referenced PNGs','small source/test/control scripts','GitHub proof/recovery index','watcher core and private transaction state','all papers/notes/other projects']}
archive.write('CLEANUP_PLAN.json',plan);print(json.dumps({'files':plan['count'],'bytes':plan['bytes']}))
