"""Export small evidence only. Models, NPZ and raw CUDA traces stay on server."""
from pathlib import Path
import hashlib,json,shutil,sys,tarfile

root=Path(sys.argv[1]).resolve();tag=sys.argv[2]
for suffix in ['', '-followup','-extra']:
    state=json.loads((root/(tag+suffix)/'status.json').read_text())
    if not state['status'].startswith('COMPLETED'):
        raise RuntimeError('review unfinished queue before export: '+suffix+' '+state['status'])
out=root/(tag+'-evidence');out.mkdir(exist_ok=False)
files=[]
def copy(p):
    if not p.is_file():return
    rel=p.relative_to(root)
    if p.suffix=='.npz' or 'trace_frame_' in p.name:raise RuntimeError('payload excluded')
    dest=out/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest);files.append(dest)

for suffix in ['', '-followup','-extra']:
    folder=root/(tag+suffix)
    for p in folder.rglob('*'):
        if p.suffix in ['.json','.log'] and 'trace_frame_' not in p.name:copy(p)
for p in (root/'optimization').glob('*'):
    if p.suffix in ['.py','.cu','.json']:copy(p)
for folder in root.glob('validation*'):
    copy(folder/'result.json')
for p in (root/'calibration-3080ti-20261026').glob('*/result.json'):copy(p)
copy(root/'project/PhysGaussianPrep/scripts/optimization_entry.py')
for p in [root/'logs/H15-restore-verification.json',root/'historical-H15/INPUT_MANIFEST.json',
          root/'baseline-fixtures-3080ti-v2/INPUT_MANIFEST.json',root/'logs/deployment-status.json',
          root/(tag+'-finish')/'edge_cases/result.json',root/(tag+'-finish')/'edge_cases.log',
          root/'logs'/('campaign-v4b-20261026-clocks.jsonl')]:copy(p)
for variant in ['B0','G2']:
    folder=root/tag/f'quality_{variant}_00'
    images=sorted(folder.rglob('*.png'))
    if len(images)!=125:raise RuntimeError('125 output PNG expected')
    for i in [0,64,124]:copy(images[i])

remote=[]
for folder in [root/tag,root/(tag+'-followup'),root/(tag+'-extra'),root/'calibration-3080ti-20261026']:
    for p in folder.rglob('*'):
        if p.is_file() and (p.suffix=='.npz' or 'trace_frame_' in p.name):
            h=hashlib.sha256()
            with p.open('rb') as f:
                for block in iter(lambda:f.read(4*1024*1024),b''):h.update(block)
            remote.append({'path':str(p.relative_to(root)),'bytes':p.stat().st_size,'sha256':h.hexdigest()})
(out/'CLOUD_ONLY_PAYLOAD_MANIFEST.json').write_text(json.dumps({'files':remote,'scope':'remains on current server; not uploaded to GitHub'},indent=2))
entries=[]
for p in sorted(out.rglob('*')):
    if p.is_file():entries.append({'path':p.relative_to(out).as_posix(),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
(out/'MANIFEST.json').write_text(json.dumps({'files':entries,'payload_policy':'small evidence, code and selected PNG only; no model/NPZ/raw traces'},indent=2))
archive=root/'archive'/(out.name+'.tar.gz')
with tarfile.open(archive,'w:gz') as tar:tar.add(out,arcname=out.name)
print(json.dumps({'file':str(archive),'bytes':archive.stat().st_size,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'files':len(entries)}),flush=True)
