from pathlib import Path
import hashlib,json,re,zipfile,xml.etree.ElementTree as ET
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parent.parent;BUILD=ROOT/'.build';OUT=ROOT/'交付'
PPTX=OUT/'PhysGaussian_P2G_组会汇报_20261029.pptx'
PDF=OUT/'PhysGaussian_P2G_组会汇报_20261029.pdf'
NS={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main','c':'http://schemas.openxmlformats.org/drawingml/2006/chart'}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
notes=json.loads((BUILD/'speaker_notes.json').read_text(encoding='utf-8'))
validation=json.loads((BUILD/'PPTX_VALIDATION.json').read_text(encoding='utf-8'))
assert validation['finalSha256']==sha(PPTX)
assert validation['packageIntegrity']['status']=='pass' and validation['presentationLayout']['finding_count']==0 and validation['firstPartyImport']['passed']
with zipfile.ZipFile(PPTX) as z:
 assert z.testzip() is None
 slides=[ET.fromstring(z.read(f'ppt/slides/slide{i}.xml')) for i in range(1,10)]
 hidden=[i+1 for i,s in enumerate(slides) if s.get('show') in ['0','false']]
 assert hidden==[8,9],hidden
 slide_text=['\n'.join(n.text or '' for n in s.findall('.//a:t',NS)) for s in slides]
 assert '0.017615' in slide_text[5] and '0.002366' in slide_text[5]
 for i in range(1,10):
  s=ET.fromstring(z.read(f'ppt/notesSlides/notesSlide{i}.xml'));text='\n'.join(n.text or '' for n in s.findall('.//a:t',NS))
  assert 'https://' in text and 'D:\\' not in text and 'C:\\' not in text
 xlsx=[n for n in z.namelist() if n.startswith('ppt/embeddings/') and n.endswith('.xlsx')]
 assert len(xlsx)==4,len(xlsx)
 assert len([n for n in z.namelist() if re.search(r'(^|/)chart\d+\.xml$',n)])==4

c=canvas.Canvas(str(PDF),pagesize=(960,540),pageCompression=1)
c.setTitle('PhysGaussian P2G组会汇报');c.setAuthor('课题组研究记录')
for i in range(1,10):
 p=BUILD/'final_previews'/f'slide-{i:02}.png';assert p.is_file()
 c.drawImage(ImageReader(str(p)),0,0,960,540,preserveAspectRatio=True,mask='auto')
 key=f'slide{i}';c.bookmarkPage(key);c.addOutlineEntry(notes[i-1]['title'],key,level=0);c.showPage()
c.save()
reader=PdfReader(PDF);assert len(reader.pages)==9
assert all(abs(float(p.mediabox.width)/float(p.mediabox.height)-16/9)<1e-6 for p in reader.pages)
proof=dict(status='VERIFIED_FINAL_PACKAGE_AND_PDF_BACKUP',slides=9,main_slides=7,hidden_appendices=hidden,editable_native_charts=4,embedded_chart_workbooks=len(xlsx),editable_native_tables=3,notes_have_public_or_private_https_sources=True,pdf_pages=9,pdf_method='Pixel-preserving high-resolution renders from imported finalized PPTX; native PDF exporter unavailable due to missing standard-font alias',powerpoint_application_tested=False,
 files={p.name:dict(bytes=p.stat().st_size,sha256=sha(p)) for p in OUT.iterdir() if p.is_file()})
(BUILD/'DELIVERY_CHECKS.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(proof,ensure_ascii=True))
