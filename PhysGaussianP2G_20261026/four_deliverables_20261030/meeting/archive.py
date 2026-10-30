from pathlib import Path
import json,zipfile,hashlib,sys
W=Path(__file__).resolve().parents[1];B=W/'.build';OUT=W/'交付';SOURCE=W.parent;ROOT=SOURCE.parent.parent
def sha(b):return hashlib.sha256(b).hexdigest()
checked={}
seen={'v1':list(range(1,20)),'v2':[3,5,7,8,10,11,13,14,15,18],'v3':[3,7,13,15],'v4':[9]}
for i in range(1,20):
    f=B/'previews_v4'/f'slide-{i:02}.png';data=f.read_bytes()
    versions=[v for v,ids in seen.items()if i in ids and (B/f'previews_{v}'/f.name).read_bytes()==data]
    assert versions,(i,'Final render not reviewed')
    checked[str(i)]={'sha256':sha(data),'matches_individually_reviewed':versions[-1]}
qa=json.loads((B/'DELIVERY_CHECKS.json').read_text(encoding='utf-8'))
qa['visual_review']='PASS_ALL_19_FINAL_SLIDES_INDIVIDUALLY_REVIEWED_OR_IDENTICAL_TO_REVIEWED'
qa['slide_render_evidence']=checked
qa['pdf_poppler_rendered_pages']=len(list((B/'pdf_check').glob('page-*.png')))
assert qa['pdf_poppler_rendered_pages']==19
qa['renderer_cli_note']='Renderer exited 1 after RENDERED_ALL_19; all 19 PNG files, package validation, numerical data and matching PDF image pixels independently verified.'
(B/'DELIVERY_CHECKS.json').write_text(json.dumps(qa,ensure_ascii=False,indent=2),encoding='utf-8')
# Protect the older deliverables and original teaching reference.
old=ROOT/'会议与计划/20261029_MPM组会实测汇报/交付/PhysGaussian_P2G_组会汇报_20261029.pptx'
assert sha(old.read_bytes())=='d981578b1d40694363d813d943da3bd5366efe3aefd772bacaede9a0c9ad89e1'
teaching=ROOT/'算法分析/MPM_完整计算与硬件数据流_20261025/MPM机制讲解_两张表与一次往返_20261029.pdf'
assert sha(teaching.read_bytes())=='a43dc546e8fe0b05426523e1759b03d3a2dce7d7e8c34196612fa748c8d94355'
paths={f'交付/{p.name}':p for p in OUT.iterdir()if p.is_file()}
paths['交付清单_SHA256.json']=W/'交付清单_SHA256.json'
for p in B.iterdir():
    if p.is_file()and (p.suffix in ['.mjs','.py']or p.name in ['speaker_notes.json','geometry.json','facts_ledger.json','PPTX_VALIDATION_v4.json','DELIVERY_CHECKS.json','inspection_v4.ndjson']):paths['制作/'+p.name]=p
for p in (B/'previews_v4').glob('*.png'):paths['最终预览/'+p.name]=p
for name in ['实验汇总.json','M0_pow.rpt','P2_pow.rpt','M0_pow.summary','P2_pow.summary','REFERENCES.json']:paths['冻结依据/'+name]=SOURCE/'证据'/name
ledger=json.loads((B/'facts_ledger.json').read_text(encoding='utf-8'))
for file,record in ledger['images'].items():
    p=Path(file);assert sha(p.read_bytes())==record['sha256'];paths['原始输出帧/'+p.name]=p
manifest={name:{'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())}for name,p in paths.items()}
zp=W/'组会展示资料包_20261030.zip'
with zipfile.ZipFile(zp,'w',zipfile.ZIP_DEFLATED,compresslevel=7)as z:
    for name,p in paths.items():z.writestr(name,p.read_bytes())
    z.writestr('PACKAGE_MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2))
with zipfile.ZipFile(zp)as z:
    for name,row in manifest.items():assert sha(z.read(name))==row['sha256']
proof={'status':'VERIFIED_ALL_PACKAGE_MEMBERS','members':len(manifest)+1,'bytes':zp.stat().st_size,'sha256':sha(zp.read_bytes()),'files':manifest}
(W/'PACKAGE_VERIFICATION.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in proof.items()if k!='files'}),flush=True)
if '--publish'in sys.argv:
    sys.path.insert(0,str(ROOT/'复现与代码/PhysGaussian_P2G优化_20261026/数值分析_20261027'))
    from finalize_archive import put
    prefix='PhysGaussianP2G_20261026/four_deliverables_20261030/meeting/'
    contents={prefix+'deliverables/'+p.name:p.read_bytes()for p in OUT.iterdir()if p.is_file()}
    for p in [zp,W/'交付清单_SHA256.json',W/'PACKAGE_VERIFICATION.json',B/'DELIVERY_CHECKS.json',B/'PPTX_VALIDATION_v4.json',B/'facts_ledger.json',B/'speaker_notes.json',B/'build_deck.mjs',B/'deliver.py',B/'archive.py']:
        contents[prefix+p.name]=p.read_bytes()
    git=put(contents,'Create new MPM group meeting presentation with four deliverables, editable evidence and corrected power activity coverage')
    (W/'归档核验.json').write_text(json.dumps(git,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'status':git['status'],'commit':git['commit'],'files':len(git['files'])}),flush=True)
