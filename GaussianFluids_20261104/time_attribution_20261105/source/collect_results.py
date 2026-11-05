import hashlib,json,shlex
from pathlib import Path
from rpc import rpc
N=Path(__file__).resolve().parent;D='/root/autodl-tmp/GaussianFluids_audit_20261104/time_attribution_20261105'
names=['TIME_ATTRIBUTION.json','OUTPUT_SANITY.json','QUEUE_STATUS.json','PROFILER_SMOKE.json','KERNEL_ROLE_AUDIT.json','SOURCE_MANIFEST.json','DRIVER_MANIFEST.json','queue.log','post.log']+[n+'/RUN.json' for n in ['baseline_rep0','kernel_rep0','attribution_rep0','baseline_rep1','attribution_rep1']]
code="import hashlib,json;from pathlib import Path;N=Path("+repr(D)+");names="+repr(names)+";print(json.dumps([dict(path=n,size=(N/n).stat().st_size,sha256=hashlib.sha256((N/n).read_bytes()).hexdigest()) for n in names]))"
rows=json.loads(rpc('exec',cmd='/root/miniconda3/bin/python -c '+shlex.quote(code))['stdout'])
for r in rows:
 p=N/'results'/r['path'];p.parent.mkdir(parents=True,exist_ok=True);rpc('get',local=str(p),remote=D+'/'+r['path']);assert p.stat().st_size==r['size'] and hashlib.sha256(p.read_bytes()).hexdigest()==r['sha256']
(N/'READBACK_RESULTS.json').write_text(json.dumps(dict(status='VERIFIED',files=rows),indent=2));print('Verified',len(rows),'results;',sum(x['size'] for x in rows),'bytes')
