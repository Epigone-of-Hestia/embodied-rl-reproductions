from pathlib import Path
import hashlib,json,gzip,os,subprocess
OUT=Path(__file__).resolve().parents[1];ROOT=OUT.parent.parent;BASE=ROOT/'复现与代码/P2G_RTL_20261029'
proof=json.loads((OUT/'证据/归档核验.json').read_text(encoding='utf-8'))
assert proof['status']=='VERIFIED_REMOTE_FINAL_FILES'
results=json.loads((OUT/'证据/实验汇总.json').read_text(encoding='utf-8'))
records=[];maps=[]
def sha(b):return hashlib.sha256(b).hexdigest()
def remove(p,allowed,reason):
    if not p.exists():return
    resolved=p.resolve();assert resolved.is_relative_to(allowed.resolve()) and p.is_file() and not p.is_symlink()
    b=p.read_bytes();records.append({'path':str(resolved),'bytes':len(b),'sha256':sha(b),'reason':reason});p.unlink()
for n,src in [('M0',BASE),('P2',BASE/'variants/separable_reuse_20261030')]:
    raw=gzip.decompress((OUT/f'证据/{n}_power_activity.vcd.gz').read_bytes())
    assert sha(raw)==results['variants'][n]['activity']['vcd_sha256']
    p=src/'results/power_activity.vcd'
    if p.exists():assert p.read_bytes()==raw
    remove(p,src,'Exact uncompressed activity retained in verified ZIP as matching .vcd.gz')
    remove(src/'sim/power_raw.vcd',src,'Generated untrimmed simulation dump; final trimmed activity and generator preserved')
for variant in ['coeff_reuse_20261030','separable_reuse_20261030']:
    src=BASE/'variants'/variant
    for p in (src/'sim').glob('*.vvp'):remove(p,src,'Generated Icarus executable; verified source and golden fixtures preserved')
for p in (OUT/'制作').glob('*.vvp'):remove(p,OUT,'Generated Icarus executable; source and run logs preserved')
for n in ['M0','P2']:
    remove(OUT/f'制作/activity_{n}/power.vvp',OUT,'Generated Icarus executable; source and run logs preserved')
for letter,src in [('O',BASE),('P',BASE/'variants/coeff_reuse_20261030'),('Q',BASE/'variants/separable_reuse_20261030')]:
    check=Path(letter+':/rtl/p2g_top.v')
    if check.exists():
        assert os.path.samefile(check,src/'rtl/p2g_top.v')
        subprocess.run(['subst',letter+':','/d'],check=True,capture_output=True)
        maps.append(letter+':')
receipt={'status':'CLEANED_ONLY_GENERATED_TRANSIENTS','git_commit':proof['commit'],'files':records,'bytes':sum(r['bytes']for r in records),'removed_own_subst':maps,'preserved':'PDF/MD/ZIP/source/golden/raw reports/compressed activity/papers/old experiments'}
(OUT/'证据/清理核验.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'status':receipt['status'],'files':len(records),'bytes':receipt['bytes'],'subst_removed':maps}))
