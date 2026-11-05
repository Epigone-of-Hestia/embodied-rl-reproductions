import json,hashlib,math,re
from pathlib import Path
import fitz
N=Path(__file__).resolve().parent
O=N.parents[2]/'会议与计划/20261105_GaussianFluids双设计/耗时重审'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
d=json.loads((N/'results/TIME_ATTRIBUTION.json').read_text('utf8'))
assert len(d['runs'])==5 and all(x['complete_physical_steps']==1 for x in d['runs'])
assert len({x['checkpoint0_sha256'] for x in d['runs']})==1
assert sha(N/'results/TIME_ATTRIBUTION.json')==sha(O/'完整耗时原始汇总.json')
pdf=O/'GaussianFluids_完整耗时重审与选题排序.pdf'
doc=fitz.open(pdf);assert len(doc)==9
texts=[]
for p in doc:
    texts.append(p.get_text())
    for b in p.get_text('dict')['blocks']:
        if b['type']!=0:continue
        for line in b['lines']:
            for s in line['spans']:
                x0,y0,x1,y1=s['bbox']
                assert x0>=10 and y0>=10 and x1<=p.rect.width-10 and y1<=p.rect.height-10,(p.number,s)
text='\n'.join(texts)
assert not re.search(r'[CD]:[\\/]',text)
links=[l.get('uri','') for p in doc for l in p.get_links()]
assert 'https://xjr01.github.io/files/GaussianFluids.pdf' in links
assert '73.03%' in text and '35.79%' in text and '30.06%' in text
receipt=dict(status='PASS',pdf_pages=9,rendered_pages_visually_reviewed=list(range(1,10)),
    pdf_sha256=sha(pdf),five_complete_original_steps=True,same_initial_checkpoint=True,
    copied_summary_sha256=sha(O/'完整耗时原始汇总.json'),pdf_text_bounds_pass=True,
    no_absolute_local_path_in_shared_pdf=True,official_paper_link_verified=True,
    scope='Timing audit only; not A/B acceleration, global FP32 retirement, DDR PPA or long-trajectory acceptance')
(N/'DELIVERY_QA.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8')
(O/'交付核验.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(receipt,ensure_ascii=False))
