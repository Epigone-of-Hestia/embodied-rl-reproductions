"""Check final local prose references without reopening large raw data."""
from pathlib import Path
import re,json,hashlib
root=Path(__file__).resolve().parents[1];checks=[]
for name in ['PhysGaussian_P2G优化实测报告_20261026.md','P2G数值偏差分析_20261027.md','README.md']:
    p=root/name;text=p.read_text(encoding='utf-8');missing=[]
    for target in re.findall(r'\]\(([^)]+)\)',text):
        if '://' in target or target.startswith('#'):continue
        if not (p.parent/target).is_file():missing.append(target)
    if missing:raise RuntimeError('broken local file link '+name+' '+str(missing))
    checks.append({'file':name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'local_file_links':'PASS'})
receipt={'status':'PASS_RETAINED_LOCAL_DOCUMENT_LINKS','checks':checks}
(root/'归档与核验_20261027/PRESERVED_LINKS_VERIFICATION.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'status':receipt['status'],'documents':len(checks)}))
