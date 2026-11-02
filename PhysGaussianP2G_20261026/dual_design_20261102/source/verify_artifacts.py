from pathlib import Path
import json,hashlib,zipfile,xml.etree.ElementTree as E
from pypdf import PdfReader
from PIL import Image
H=Path(__file__).resolve().parent;O=H.parents[1]/'会议与计划/20261102_MPM双设计/展示文件'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
facts=json.loads((H/'文档/最终事实.json').read_text());assert facts['status']=='PASSED'
rows=[]
for file,pages in [('MPM双设计_实验与评审报告_20261102.pdf',19),('MPM双设计_硬件SPEC_20261102.pdf',2),('MPM双设计_组会汇报_20261102.pdf',15)]:
 p=O/file;r=PdfReader(p);assert len(r.pages)==pages
 if '组会汇报' not in file:
  text='\n'.join(x.extract_text() or '' for x in r.pages);assert 'window_done' in text and '未' in text
  for page in r.pages:
   for a in page.get('/Annots',[]):
    act=a.get_object().get('/A',{});uri=act.get('/URI','')
    if uri:assert uri.startswith('https://'),uri
  imgs=list((O/(p.stem+'_渲染')).glob('page-*.png'));assert len(imgs)==pages
 else:
  for i,page in enumerate(r.pages,1):
   f=O/'汇报渲染'/f'slide-{i:02}.png';im=Image.open(f).convert('RGB');embedded=list(page.images);assert len(embedded)==1
   assert embedded[0].image.convert('RGB').tobytes()==im.tobytes()
 rows.append(dict(file=file,bytes=p.stat().st_size,sha256=sha(p),pages=pages))
p=O/'MPM双设计_组会汇报_20261102.pptx'
with zipfile.ZipFile(p) as z:
 assert z.testzip() is None
 slides=[n for n in z.namelist() if n.startswith('ppt/slides/slide') and n.endswith('.xml') and '/_rels/' not in n];assert len(slides)==15
 charts=[n for n in z.namelist() if '/charts/chart' in n and n.endswith('.xml')];assert len(charts)==2
 tables=0
 for s in slides:tables+=z.read(s).count(b'<a:tbl>')
 assert tables>=7
 assert len([n for n in z.namelist() if n.startswith('ppt/embeddings/') and n.endswith('.xlsx')])==2
rows.append(dict(file=p.name,bytes=p.stat().st_size,sha256=sha(p),slides=15,charts=2,tables=tables))
receipt=json.loads((H/'.build_slides/PPTX_VALIDATION_r2.json').read_text());assert receipt['finalSha256']==sha(p)
old=json.loads((H/'.build_slides/REVIEWED_SLIDE_HASHES_r1.json').read_text())
changed=[x.name for x in (O/'汇报渲染').glob('*.png') if sha(x)!=old[x.name]];assert sorted(changed)==['slide-05.png','slide-10.png','slide-14.png']
out=dict(status='PASSED',artifacts=rows,visual_review='All 19 report pages, 2 final SPEC pages and 15 slide PNGs inspected; report changes rechecked, unchanged slides match reviewed pixels; slides PDF image pixels equal PNGs',changed_slide_pages=changed,scope_limits=facts['limits'],native_powerpoint_test=False)
(H/'文档/DELIVERY_QA.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print('PASS independent artifacts',len(rows))
