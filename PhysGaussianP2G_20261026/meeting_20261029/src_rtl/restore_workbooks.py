"""Preserve ORIGINAL chart XML/workbooks; materialize only the newly authored literal chart later."""
from pathlib import Path
import zipfile,xml.etree.ElementTree as E,json,hashlib
ROOT=Path(__file__).resolve().parent
C='http://schemas.openxmlformats.org/drawingml/2006/chart'
CT='http://schemas.openxmlformats.org/package/2006/content-types'
with zipfile.ZipFile(ROOT/'source.pptx') as z:src={n:z.read(n) for n in z.namelist()}
with zipfile.ZipFile(ROOT/'candidate.pptx') as z:dst={n:z.read(n) for n in z.namelist()}
old='580B核内载荷。原SPEC用32位编号，预算640B。'.encode()
new='当前580B。原SPEC按32位编号，预算640B。'.encode()
assert dst['ppt/slides/slide11.xml'].count(old)==1
dst['ppt/slides/slide11.xml']=dst['ppt/slides/slide11.xml'].replace(old,new)
proof=[]
for old,new in [(1,1),(2,2),(3,4),(4,5)]:
    a=f'ppt/slides/charts/chart{old}.xml';b=f'ppt/slides/charts/chart{new}.xml'
    # Match full series values before restoring exact original formatting and provenance.
    sig=lambda data:[[v.text for v in s.findall('.//{'+C+'}v')] for s in E.fromstring(data).findall('.//{'+C+'}ser')]
    assert sig(src[a])==sig(dst[b]),(a,b)
    dst[b]=src[a]
    ar=f'ppt/slides/charts/_rels/chart{old}.xml.rels';br=f'ppt/slides/charts/_rels/chart{new}.xml.rels'
    dst[br]=src[ar];proof.append(dict(source_chart=a,final_chart=b,chart_xml_sha256=hashlib.sha256(src[a]).hexdigest()))
for n,data in src.items():
    if n.endswith('.xlsx'):dst[n]=data
# Only the new RTL comparison has no source workbook. Its data were authored as literals.
n='ppt/slides/charts/chart3.xml';root=E.fromstring(dst[n])
for parent in root.iter():
    for child in list(parent):
        local=child.tag.split('}')[-1]
        if local in ['numRef','strRef']:
            cache=child.find('{'+C+'}'+('numCache' if local=='numRef' else 'strCache'))
            assert cache is not None
            literal=E.Element('{'+C+'}'+('numLit' if local=='numRef' else 'strLit'))
            for item in list(cache):literal.append(item)
            if local=='numRef':
                for v in literal.findall('.//{'+C+'}pt/{'+C+'}v'):
                    v.text=str(round(float(v.text),6))
            pos=list(parent).index(child);parent.remove(child);parent.insert(pos,literal)
for literal in root.findall('.//{'+C+'}numLit'):
    for v in literal.findall('.//{'+C+'}pt/{'+C+'}v'):v.text=str(round(float(v.text),6))
dst[n]=E.tostring(root,encoding='utf-8',xml_declaration=True)
cts=E.fromstring(dst['[Content_Types].xml']);scts=E.fromstring(src['[Content_Types].xml'])
keys={(n.tag,n.get('Extension'),n.get('PartName')) for n in cts}
for n in scts:
    if n.get('Extension')=='xlsx' or (n.get('PartName') or '').endswith('.xlsx'):
        key=(n.tag,n.get('Extension'),n.get('PartName'))
        if key not in keys:cts.append(n);keys.add(key)
E.register_namespace('',CT)
dst['[Content_Types].xml']=E.tostring(cts,encoding='utf-8',xml_declaration=True)
with zipfile.ZipFile(ROOT/'candidate-repaired.pptx','w',zipfile.ZIP_DEFLATED) as z:
    for n,data in dst.items():z.writestr(n,data)
(ROOT/'WORKBOOK_PRESERVATION.json').write_text(json.dumps(dict(status='PRESERVED_ORIGINAL_4_CHARTS_AND_WORKBOOKS',charts=proof,workbooks={n:hashlib.sha256(b).hexdigest() for n,b in src.items() if n.endswith('.xlsx')},new_chart_literal_snapshot=True),indent=2))
print('RESTORED_ORIGINAL_WORKBOOKS_AND_CHART_XML')
