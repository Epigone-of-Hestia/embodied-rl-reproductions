from pathlib import Path
import hashlib,json,re,sys,zipfile,datetime
B=Path(__file__).resolve().parent;W=B.parent;F=W.parent;ROOT=F.parent.parent;R=ROOT/'复现与代码/P2G_RTL_20261029'
E=F/'证据';E.mkdir(exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
files={}
def add(p):
 if p.is_file():files[p.relative_to(ROOT).as_posix()]=p
for p in (W/'交付').iterdir():
 if p.name!='PhysGaussian_MPM组会展示_20261030.pdf':add(p)
for p in F.iterdir():
 if p.is_file()and p.suffix in['.md','.pdf']:add(p)
add(R/'保序并行_复现实验说明.md')
for name in ['core.sdc']:add(R/'quartus'/name)
for name in ['make_vectors.py','prepare_ordered_batch.py','make_batch_tb.py']:add(R/'scripts'/name)
add(R/'sim/tb_p2g.v')
for name in ['ordered_batch_20261030','footprint_pipeline_20261030','generic_vs_footprint_20261030']:
 v=R/'variants'/name
 for d in ['rtl','vendor','sim','scripts','results']:
  for p in (v/d).iterdir():
   if p.is_file()and p.suffix.lower()in['.v','.vh','.hex','.py','.json','.txt','.md']:add(p)
 for p in(v/'quartus').iterdir():
  if p.is_file()and p.suffix in['.qsf','.qpf','.sdc','.tcl','.hex']:add(p)
  if p.is_dir()and p.name.startswith('output_'):
   for f in p.iterdir():
    if f.suffix in['.rpt','.summary']:add(f)
for p in B.iterdir():
 if p.is_file()and(p.suffix in['.py','.mjs']or p.name in['source.pptx','FACTS.json','notes.json','geometry.json','DELIVERY_CHECKS.json','PPTX_VALIDATION_r4.json','preservation_r4.json','PDF_COUNTS.json']):add(p)
for p in(B/'previews_r4').glob('*.png'):add(p)
add(W/'.build_accel/notes.json');add(W/'交付清单_SHA256.json')
papers={}
for name,url in [('PhysGaussian.pdf','https://arxiv.org/pdf/2311.12198'),('PIC_FPGA_2024.pdf','https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0302578'),('FPGA_MD_SC20.pdf','https://www.bu.edu/caadlab/SC20A.pdf')]:
 p=ROOT/'论文PDF'/name;papers[name]={'official_url':url,'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())}
(E/'保序并行_原文来源.json').write_text(json.dumps(papers,ensure_ascii=False,indent=2),encoding='utf-8');add(E/'保序并行_原文来源.json')
manifest={}
for n,p in files.items():
 b=p.read_bytes()
 if p.suffix in['.py','.mjs','.json','.md','.txt']:
  assert not re.search(rb'gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{25,}|-----BEGIN (RSA |OPENSSH |EC )?PRIVATE KEY-----',b),n
 manifest[n]={'bytes':len(b),'sha256':sha(b)}
obj={'status':'VERIFIED_ZIP_MEMBER_BYTES','files':manifest,'excluded':['runtime/node_modules','compiled VVP and Quartus databases','open historical PDF','whole copyrighted paper PDFs (official URL/hash retained)'],'scope':'Local RTL core evidence, not GPU/board/field-first validation'}
mp=E/'保序并行_资料包清单.json';mp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
package=F/'MPM保序并行_完整交付_20261030.zip'
with zipfile.ZipFile(package,'w',zipfile.ZIP_DEFLATED,compresslevel=6)as z:
 for n,p in sorted(files.items()):
  b=p.read_bytes();assert sha(b)==manifest[n]['sha256'];z.writestr(n,b)
 z.write(mp,'MANIFEST.json')
with zipfile.ZipFile(package)as z:
 assert z.testzip()is None
 for n,row in manifest.items():
  b=z.read(n);assert len(b)==row['bytes']and sha(b)==row['sha256'],n
summary={'status':'VERIFIED_PACKAGE_FULL_MEMBER_READBACK','members':len(manifest)+1,'bytes':package.stat().st_size,'sha256':sha(package.read_bytes()),'file':package.name}
(E/'保序并行_资料包核验.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False))
if '--publish'in sys.argv:
 sys.path.insert(0,str(ROOT/'复现与代码/PhysGaussian_P2G优化_20261026/数值分析_20261027'))
 from finalize_archive import put
 prefix='PhysGaussianP2G_20261026/ordered_footprint_20261030/'
 payload={prefix+'MPM保序并行_完整交付_20261030.zip':package.read_bytes(),prefix+'MANIFEST.json':mp.read_bytes(),prefix+'PACKAGE_VERIFICATION.json':(E/'保序并行_资料包核验.json').read_bytes()}
 for n,p in files.items():
  if (p.parent==F or p.parent==W/'交付' or p.name in['FACTS.json','DELIVERY_CHECKS.json','保序并行_复现实验说明.md']):payload[prefix+n]=p.read_bytes()
 proof=put(payload,'Archive ordered P2G footprint pipeline RTL, independent tests, PPA and group meeting delivery')
 (E/'保序并行_Git归档核验.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({'status':proof['status'],'commit':proof['commit'],'files':len(proof['files'])}))
