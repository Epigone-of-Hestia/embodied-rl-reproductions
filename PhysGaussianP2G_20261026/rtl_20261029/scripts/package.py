from pathlib import Path
import json,hashlib,zipfile
ROOT=Path(__file__).resolve().parents[1]
def selected():
    files=[ROOT/'README.md',ROOT/'P2G_RTL_仿真与综合报告.md',ROOT/'.gitignore']
    for directory,extensions in [('rtl',{'.v','.hex'}),('vendor',{'.v','.txt','.json'}),('scripts',{'.py','.tcl'}),('sim',{'.v','.vh','.hex','.do'}),('results',{'.json','.txt','.rpt','.png','.svg'}),('quartus',{'.qsf','.qpf','.sdc','.tcl','.hex'})]:
        files += [p for p in (ROOT/directory).iterdir() if p.is_file() and p.suffix in extensions and not p.name.startswith(('exploratory_','ARCHIVE_','PACKAGE_'))]
    for name in ['serial','parallel']:
        files += [p for p in (ROOT/f'quartus/output_{name}').iterdir() if p.is_file() and p.suffix in {'.rpt','.summary'}]
    return sorted(set(files))
files=selected()
manifest={str(p.relative_to(ROOT)).replace('\\','/'):dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in files}
manifest_path=ROOT/'交付文件清单.json';manifest_path.write_text(json.dumps(dict(files=manifest),ensure_ascii=False,indent=2),encoding='utf-8')
bundle=ROOT/'P2G_RTL_源码工程与测试报告_20261029.zip'
with zipfile.ZipFile(bundle,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in [*files,manifest_path]:z.write(p,str(p.relative_to(ROOT)).replace('\\','/'))
with zipfile.ZipFile(bundle) as z:
    assert z.testzip() is None
    for name,row in manifest.items():
        data=z.read(name);assert len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256']
proof=dict(status='VERIFIED_PACKAGE_FULL_READBACK',files=len(manifest),zip_bytes=bundle.stat().st_size,zip_sha256=hashlib.sha256(bundle.read_bytes()).hexdigest())
(ROOT/'results/PACKAGE_VERIFICATION.json').write_text(json.dumps(proof,indent=2));print(json.dumps(proof))
