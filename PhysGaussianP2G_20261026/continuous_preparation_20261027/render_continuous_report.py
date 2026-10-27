"""Render the final Chinese summary with full-width, undistorted evidence figures."""
from pathlib import Path
from html import escape
import argparse,hashlib,json,re
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate,Paragraph,Table,TableStyle,Spacer,Image,KeepTogether,PageBreak
from PIL import Image as PILImage
from pypdf import PdfReader

def main():
 p=argparse.ArgumentParser();p.add_argument('source',type=Path);a=p.parse_args();source=a.source.resolve();dest=source.with_suffix('.pdf')
 pdfmetrics.registerFont(TTFont('CN',r'C:\Windows\Fonts\msyh.ttc',subfontIndex=0));pdfmetrics.registerFont(TTFont('CNB',r'C:\Windows\Fonts\msyhbd.ttc',subfontIndex=0))
 pdfmetrics.registerFontFamily('CN',normal='CN',bold='CNB',italic='CN',boldItalic='CNB')
 ink=colors.HexColor('#173447');muted=colors.HexColor('#596D7A')
 styles={name:ParagraphStyle(name,fontName='CNB' if name in ['title','heading','th'] else 'CN',fontSize=size,leading=leading,textColor=ink,wordWrap='CJK',spaceAfter=7,keepWithNext=name in ['title','heading']) for name,size,leading in [('title',18,27),('heading',12.5,20),('body',10,16.5),('cell',8.8,13.5),('th',8.8,13.5),('caption',9,14)]}
 styles['heading'].spaceBefore=10;styles['caption'].textColor=muted
 def rich(text):
  text=escape(text);text=re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',text)
  text=re.sub(r'`(.+?)`',r'<font color="#245E8A">\1</font>',text)
  text=re.sub(r'\[([^\]]+)\]\((https?://[^)]+)\)',r'<link href="\2" color="#245E8A">\1</link>',text)
  # Bare public URLs in the appendix remain clickable and visibly wrap.
  if text.startswith('https://'):text='<link href="'+text+'" color="#245E8A">'+text.replace('/','/<wbr/>')+'</link>'
  return text
 def para(text,kind='body'):return Paragraph(rich(text),styles[kind])
 flow=[];lines=source.read_text(encoding='utf-8').splitlines();i=0;width=514
 while i<len(lines):
  line=lines[i].strip()
  if not line:i+=1;continue
  if line.startswith('|'):
   data=[]
   while i<len(lines) and lines[i].strip().startswith('|'):
    cells=[v.strip() for v in lines[i].strip().strip('|').split('|')]
    if not all(re.fullmatch(r'[-: ]+',v) for v in cells):data.append(cells)
    i+=1
   n=len(data[0]);widths={2:[106,408],3:[100,225,189],5:[90,76,98,148,102]}.get(n,[width/n]*n)
   table=Table([[para(c,'th' if r==0 else 'cell') for c in row] for r,row in enumerate(data)],colWidths=widths,repeatRows=1,hAlign='LEFT')
   table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#EAF2F7')),('GRID',(0,0),(-1,-1),.4,colors.HexColor('#CDDAE1')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
   flow.extend([table,Spacer(1,8)]);continue
  if line.startswith('!['):
   match=re.fullmatch(r'!\[([^]]*)\]\((.+)\)',line)
   if not match:raise RuntimeError('unsupported image syntax')
   path=source.parent/match[2]
   with PILImage.open(path) as image:w,h=image.size
   scale=min(width/w,560/h)
   image=Image(str(path),width=w*scale,height=h*scale,hAlign='CENTER')
   flow.append(KeepTogether([image,para(match[1],'caption')]));i+=1;continue
  kind='title' if line.startswith('# ') else 'heading' if line.startswith('## ') else 'body'
  if line=='## 实际输出图像':flow.append(PageBreak())
  flow.append(para(line[2:] if kind=='title' else line[3:] if kind=='heading' else line,kind));i+=1
 def footer(canvas,doc):
  canvas.setStrokeColor(colors.HexColor('#D5E1E8'));canvas.line(40,42,555,42);canvas.setFont('CN',8);canvas.setFillColor(muted)
  canvas.drawString(40,27,'PhysGaussian / P2G 连续优化验收 | RTX 3080 Ti | 2026-10-27');canvas.drawRightString(555,27,str(doc.page))
 doc=SimpleDocTemplate(str(dest),pagesize=(595.28,841.89),leftMargin=40,rightMargin=41,topMargin=35,bottomMargin=55,title='PhysGaussian P2G连续优化与正式验收总结',author='课题组实验记录')
 doc.build(flow,onFirstPage=footer,onLaterPages=footer)
 reader=PdfReader(dest);proof=dict(status='RENDERED_VISUAL_QA_STILL_REQUIRED',file=dest.name,pages=len(reader.pages),bytes=dest.stat().st_size,sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
 (source.parent/'数值修复准备_20261027/连续验收_20261027/PDF_BUILD_RECEIPT.json').write_text(json.dumps(proof,indent=2));print(json.dumps(proof))

if __name__=='__main__':main()
