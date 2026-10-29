from pathlib import Path
import json,hashlib,zipfile,re,xml.etree.ElementTree as E,shutil
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from pypdf import PdfReader
from PIL import Image
B=Path(__file__).resolve().parent;W=B.parent;OUT=W/'交付';ST=B/'staged'
PPT=ST/'PhysGaussian_P2G_组会汇报_20261029_RTL更新_v3.pptx';PDF=ST/'PhysGaussian_P2G_组会汇报_20261029.pdf'
sha=lambda b:hashlib.sha256(b).hexdigest()
proof=json.loads((B/'PPTX_VALIDATION_v2.json').read_text(encoding='utf-8'))
assert proof['finalSha256']==sha(PPT.read_bytes())
assert proof['packageIntegrity']['status']=='pass' and proof['presentationLayout']['finding_count']==0 and proof['firstPartyImport']['passed']
NS={'a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
with zipfile.ZipFile(PPT) as z,zipfile.ZipFile(B/'source.pptx') as original:
    assert z.testzip() is None
    hidden=[];texts=[]
    for n in range(1,12):
        slide=E.fromstring(z.read(f'ppt/slides/slide{n}.xml'))
        if slide.get('show') in ['0','false']:hidden.append(n)
        texts.append('\n'.join(x.text or '' for x in slide.findall('.//a:t',NS)))
        nt=E.fromstring(z.read(f'ppt/notesSlides/notesSlide{n}.xml'))
        note='\n'.join(x.text or '' for x in nt.findall('.//a:t',NS))
        assert 'https://' in note and 'D:\\' not in note and 'C:\\' not in note
    assert hidden==[10,11]
    assert '0.017615' in texts[5] and '0.002366' in texts[5]
    assert '11,837' in texts[7] and '-1.935' in texts[7] and '50.42' in texts[7]
    assert '0.074%' in texts[6] and '3.06' in texts[6]
    assert not any('RTL、综合和 PPA 均待完成' in t or 'RTL、综合与芯片 PPA 尚未完成' in t for t in texts)
    originals={n:original.read(n) for n in original.namelist() if n.endswith('.xlsx')}
    for n,data in originals.items():assert z.read(n)==data
    assert len([n for n in z.namelist() if n.endswith('.xlsx')])==5
    for a,b in [(1,1),(2,2),(3,4),(4,5)]:assert z.read(f'ppt/slides/charts/chart{b}.xml')==original.read(f'ppt/slides/charts/chart{a}.xml')
    assert sum(len(E.fromstring(z.read(f'ppt/slides/slide{i}.xml')).findall('.//{http://schemas.openxmlformats.org/drawingml/2006/main}tbl')) for i in range(1,12))==4
notes=json.loads((B/'speaker_notes.json').read_text(encoding='utf-8'))
c=canvas.Canvas(str(PDF),pagesize=(960,540),pageCompression=1);c.setTitle('PhysGaussian P2G组会汇报 RTL更新')
for n in range(1,12):
    img=B/'final_previews'/f'slide-{n:02}.png'
    c.drawImage(ImageReader(str(img)),0,0,960,540,preserveAspectRatio=True,mask='auto')
    key=f'slide{n}';c.bookmarkPage(key);c.addOutlineEntry(notes[n-1]['title'],key,level=0);c.showPage()
c.save()
pdf=PdfReader(PDF);assert len(pdf.pages)==11
for n,page in enumerate(pdf.pages,1):
    assert abs(float(page.mediabox.width)/float(page.mediabox.height)-16/9)<1e-8
    assert len(page.images)==1
    got=page.images[0].image.convert('RGB');expected=Image.open(B/'final_previews'/f'slide-{n:02}.png').convert('RGB')
    assert got.size==expected.size and got.tobytes()==expected.tobytes()
    assert len(page.get_contents().get_data())<200
guide=(ST/'逐页讲稿与问答_20261029.md').read_text(encoding='utf-8');assert '当前是功能SPEC和候选路径' not in guide and '9页' in guide and 'Hold为负' in guide
# Copy checked final bytes back into the existing user deliverable paths.
pdf_name='PhysGaussian_P2G_组会汇报_20261029_RTL更新.pdf'
usage=ST/'00_使用说明.md'
u=usage.read_text(encoding='utf-8')
if '原同名PDF' not in u:usage.write_text(u+'\n原同名PDF当前无法写入，因此本次新版另存为 `'+pdf_name+'`。PPT已原位更新，请投屏使用带RTL更新后缀的11页PDF。\n',encoding='utf-8')
names=['PhysGaussian_P2G_组会汇报_20261029.pptx',pdf_name,'逐页讲稿与问答_20261029.md','00_使用说明.md']
for src,name in [(PPT,names[0]),(PDF,pdf_name),(ST/names[2],names[2]),(usage,names[3])]:
    shutil.copyfile(src,OUT/name);assert sha(src.read_bytes())==sha((OUT/name).read_bytes())
manifest={name:dict(bytes=(OUT/name).stat().st_size,sha256=sha((OUT/name).read_bytes())) for name in names}
(W/'交付清单_SHA256.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
result=dict(status='VERIFIED_RTL_UPDATE_DELIVERED',main_slides=9,slides=11,hidden_slides=hidden,native_charts=5,native_tables=4,preserved_original_workbooks=4,preserved_original_chart_xml=4,pdf_pages=11,pdf_all_image_pixels_match_reviewed_final_pptx=True,powerpoint_application_tested=False,files=manifest)
(B/'DELIVERY_CHECKS.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=True))
