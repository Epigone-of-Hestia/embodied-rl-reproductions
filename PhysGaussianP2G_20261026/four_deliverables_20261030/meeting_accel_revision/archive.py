from pathlib import Path
import json,hashlib,zipfile,sys
B=Path(__file__).resolve().parent;W=B.parent;ROOT=W.parent.parent.parent
sha=lambda b:hashlib.sha256(b).hexdigest()
q=json.loads((B/'DELIVERY_CHECKS.json').read_text(encoding='utf-8'))
assert len(list((B/'pdf_check').glob('page-*.png')))==23
q['pdf_poppler_pages']=23;q['pdf_key_pages_visually_reviewed']=[6,10,13]
(B/'DELIVERY_CHECKS.json').write_text(json.dumps(q,ensure_ascii=False,indent=2),encoding='utf-8')
paths={'交付/'+p.name:p for p in (W/'交付').iterdir()if p.is_file()}
paths['交付清单_SHA256.json']=W/'交付清单_SHA256.json'
for p in B.iterdir():
 if p.is_file()and(p.suffix in ['.mjs','.py']or p.name in ['source.pptx','notes.json','STATIC_OPERATIONS.json','requirements.json','PPTX_VALIDATION_a3.json','DELIVERY_CHECKS.json','preservation_a3.json']):paths['制作/.build_accel/'+p.name]=p
paths['制作/.build/speaker_notes.json']=W/'.build/speaker_notes.json'
for p in (B/'previews_a3').glob('*.png'):paths['最终预览/'+p.name]=p
for n in ['实验汇总.json','M0_pow.rpt','P2_pow.rpt','REFERENCES.json']:paths['冻结依据/'+n]=W.parent/'证据'/n
manifest={n:{'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())}for n,p in paths.items()}
zp=W/'组会展示资料包_20261030.zip'
with zipfile.ZipFile(zp,'w',zipfile.ZIP_DEFLATED,compresslevel=7)as z:
 for n,p in paths.items():z.writestr(n,p.read_bytes())
 z.writestr('PACKAGE_MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2))
with zipfile.ZipFile(zp)as z:
 assert z.testzip() is None
 for n,v in manifest.items():assert sha(z.read(n))==v['sha256']
proof={'status':'VERIFIED_ALL_PACKAGE_MEMBERS','members':len(manifest)+1,'bytes':zp.stat().st_size,'sha256':sha(zp.read_bytes()),'files':manifest}
(W/'PACKAGE_VERIFICATION.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
sys.path.insert(0,str(ROOT/'复现与代码/PhysGaussian_P2G优化_20261026/数值分析_20261027'))
from finalize_archive import put
prefix='PhysGaussianP2G_20261026/four_deliverables_20261030/meeting_accel_revision/'
contents={prefix+'deliverables/'+p.name:p.read_bytes()for p in (W/'交付').iterdir()if p.is_file()}
for p in [zp,W/'交付清单_SHA256.json',W/'PACKAGE_VERIFICATION.json',B/'DELIVERY_CHECKS.json',B/'PPTX_VALIDATION_a3.json',B/'rewrite.mjs',B/'notes.json',B/'STATIC_OPERATIONS.json',B/'deliver.py',B/'archive.py']:
 contents[prefix+p.name]=p.read_bytes()
git=put(contents,'Rewrite P2G meeting report around actual acceleration design, arithmetic reuse and register lifetimes')
(W/'归档核验_加速设计重写.json').write_text(json.dumps(git,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'commit':git['commit'],'status':git['status'],'files':len(git['files']),'zip_bytes':zp.stat().st_size}),flush=True)
