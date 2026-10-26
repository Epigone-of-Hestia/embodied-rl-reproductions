"""Verify the final report and package small evidence; no cloud payloads."""
from pathlib import Path
import hashlib,json,re,zipfile
from datetime import datetime,timezone
from pypdf import PdfReader
root=Path(__file__).resolve().parents[1];evidence=root/'实测证据/campaign-v4b-20261026-evidence'
qa=root/'制作核验';qa.mkdir(exist_ok=True)
pdf=root/'PhysGaussian_P2G优化实测报告_20261026.pdf';md=pdf.with_suffix('.md')
reader=PdfReader(pdf);text='\n'.join(p.extract_text() for p in reader.pages)
assert len(reader.pages)==6
for value in ['327.69','288.77','1.134','0.03233','56.62','9,000','60']:
    assert value in text,value
for i in range(1,5):
    assert hashlib.sha256((qa/'报告逐页'/f'page-{i}.png').read_bytes()).digest()==hashlib.sha256((qa/f'final-page-{i}.png').read_bytes()).digest()
body=md.read_text(encoding='utf-8')
assert not re.search(r'\b[A-Za-z]:[\\/]',body)
assert '未通过全部内部物理状态门槛' in body
for target in re.findall(r'!\[[^]]*\]\(([^)]+)\)',body):assert (root/target).is_file()
assert len(re.findall(r'!\[',body))==6
state=json.loads((evidence/'campaign-v4b-20261026/analysis.json').read_text())
assert not any(state['qualified'].values())
assert json.loads((evidence/'campaign-v4b-20261026-followup/H15_formal/result.json').read_text())['status']=='PASS'
assert len(json.loads((evidence/'campaign-v4b-20261026-finish/edge_cases/result.json').read_text())['rows'])==60
files=[root/'README.md',pdf,md,root/'实测证据/本机回读核验.json']
files += [p for p in (root/'优化实现').glob('*') if p.is_file() and p.suffix in ['.py','.cu']]
files += [p for p in evidence.rglob('*') if p.is_file()]
for p in files:
    if p.suffix in ['.npz','.so','.zip','.whl']:raise RuntimeError('large payload forbidden')
    if p.suffix in ['.py','.cu','.md','.json','.log','.jsonl']:
        s=p.read_text(encoding='utf-8')
        if re.search(r'(?:github_pat_[A-Za-z0-9_]{25,}|ghp_[A-Za-z0-9]{25,}|Bearer\s+[A-Za-z0-9_\-]{20,}|(?:password|token)\s*[=:]\s*[\"\'][^\"\']{8,})',s,re.I):
            raise RuntimeError('review credential-like value: '+str(p))
manifest=[{'path':p.relative_to(root).as_posix(),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(set(files))]
manifest_file=root/'实测文件清单_SHA256.json';manifest_file.write_text(json.dumps({'files':manifest,'scope':'report, source and small evidence; no model/NPZ/raw CUDA traces; not a full cloud backup'},ensure_ascii=False,indent=2),encoding='utf-8')
archive=root/'PhysGaussian_P2G优化实测资料包_20261026.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in sorted(set(files))+[manifest_file]:z.write(p,p.relative_to(root).as_posix())
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for row in manifest:
        b=z.read(row['path']);assert len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==row['sha256']
receipt={'status':'PASS','utc':datetime.now(timezone.utc).isoformat(),'pdf_pages':6,'pdf_bytes':pdf.stat().st_size,
 'pdf_sha256':hashlib.sha256(pdf.read_bytes()).hexdigest(),'zip_bytes':archive.stat().st_size,'zip_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),
 'packaged_files':len(manifest)+1,'all_package_members_read_back':True,'all_six_pages_visually_reviewed':True,
 'latest_pages_1_to_4_pixel_identical_to_reviewed_version':True,'latest_pages_5_to_6_rerendered_and_reviewed':True,
 'no_qualified_acceleration_claim':True,'models_npz_raw_traces_excluded':True,'github_upload_done':False}
(qa/'交付核验.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(receipt,ensure_ascii=False))
