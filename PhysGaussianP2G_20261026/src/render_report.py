"""Render the reviewed Markdown summary as a readable, searchable PDF."""
from pathlib import Path
import hashlib,json,re,sys
from html import escape
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate,Paragraph,Table,TableStyle,Spacer,Image,KeepTogether,PageBreak
from pypdf import PdfReader

source=Path(sys.argv[1]).resolve();dest=source.with_suffix('.pdf')
pdfmetrics.registerFont(TTFont('CN',r'C:\Windows\Fonts\msyh.ttc',subfontIndex=0))
pdfmetrics.registerFont(TTFont('CNB',r'C:\Windows\Fonts\msyhbd.ttc',subfontIndex=0))
pdfmetrics.registerFontFamily('CN',normal='CN',bold='CNB',italic='CN',boldItalic='CNB')
ink=colors.HexColor('#173447');blue=colors.HexColor('#245E8A');muted=colors.HexColor('#596D7A')
styles={name:ParagraphStyle(name,fontName='CNB' if name in ['title','heading','th'] else 'CN',
 fontSize=size,leading=leading,textColor=ink,wordWrap='CJK',spaceAfter=7,
 keepWithNext=name in ['title','heading']) for name,size,leading in
 [('title',19,28),('heading',13,21),('body',10.5,17),('cell',9.3,14),('th',9.3,14),('caption',9,14)]}
styles['heading'].spaceBefore=12;styles['caption'].textColor=muted
def rich(s):
    s=escape(s)
    s=re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',s)
    s=re.sub(r'`(.+?)`',r'<font color="#245E8A">\1</font>',s)
    s=re.sub(r'\[([^\]]+)\]\((https?://[^)]+)\)',r'<link href="\2" color="#245E8A">\1</link>',s)
    s=re.sub(r'\[([^\]]+)\]\(([^)]+)\)',r'\1',s)
    return s
def p(s,style='body'):return Paragraph(rich(s),styles[style])
flow=[];lines=source.read_text(encoding='utf-8').splitlines();i=0
while i<len(lines):
    line=lines[i].strip()
    if not line:i+=1;continue
    if line.startswith('|'):
        data=[]
        while i<len(lines) and lines[i].strip().startswith('|'):
            cells=[v.strip() for v in lines[i].strip().strip('|').split('|')]
            if not all(re.fullmatch(r'[-: ]+',v) for v in cells):data.append(cells)
            i+=1
        n=len(data[0]);widths={2:[125,389],3:[104,205,205],4:[80,135,115,184],5:[150,90,65,125,84],6:[54,72,90,108,68,122]}.get(n,[514/n]*n)
        t=Table([[p(c,'th' if j==0 else 'cell') for c in row] for j,row in enumerate(data)],colWidths=widths,repeatRows=1,hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#EAF2F7')),('GRID',(0,0),(-1,-1),.4,colors.HexColor('#CDDAE1')),
          ('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),
          ('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
        flow.extend([KeepTogether([t]) if '繁忙样本数' in data[0] else t,Spacer(1,8)]);continue
    if line.startswith('!['):
        pictures=[]
        while i<len(lines) and lines[i].strip().startswith('!['):
            match=re.fullmatch(r'!\[([^]]*)\]\((.+)\)',lines[i].strip())
            if not match:raise RuntimeError('unsupported image syntax')
            file=source.parent/match[2]
            pictures.append([Image(str(file),width=155,height=155,hAlign='CENTER'),p(match[1],'caption')]);i+=1
        blocks=[]
        for k in range(0,len(pictures),3):
            cells=pictures[k:k+3]+[[]]*(3-len(pictures[k:k+3]))
            blocks.append(Table([cells],colWidths=[171.3]*3,style=[('VALIGN',(0,0),(-1,-1),'TOP')]))
        flow.append(KeepTogether(blocks))
        continue
    elif line.startswith('# '):flow.append(p(line[2:],'title'))
    elif line.startswith('## '):flow.append(p(line[3:],'heading'))
    elif line.startswith('- '):flow.append(p('• '+line[2:]))
    else:
        body=p(line)
        if line.startswith('正式时间阶段另有'):flow.append(PageBreak())
        if i+1<len(lines) and lines[i+1].strip().startswith('!['):body.keepWithNext=True
        flow.append(body)
    i+=1
def footer(canvas,doc):
    canvas.setStrokeColor(colors.HexColor('#D5E1E8'));canvas.line(40,42,555,42)
    canvas.setFont('CN',8.2);canvas.setFillColor(muted)
    canvas.drawString(40,27,'PhysGaussian / P2G 实测 | 3080 Ti | 2026-10-26')
    canvas.drawRightString(555,27,str(doc.page))
doc=SimpleDocTemplate(str(dest),pagesize=(595.28,841.89),leftMargin=40,rightMargin=41,topMargin=35,bottomMargin=55,
 title='PhysGaussian P2G优化实测报告',author='课题组实验记录')
doc.build(flow,onFirstPage=footer,onLaterPages=footer)
reader=PdfReader(dest)
print(json.dumps({'file':str(dest),'pages':len(reader.pages),'bytes':dest.stat().st_size,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()},ensure_ascii=False))
