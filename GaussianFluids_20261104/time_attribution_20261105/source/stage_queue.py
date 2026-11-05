import hashlib,json
from pathlib import Path
from rpc import rpc
N=Path(__file__).resolve().parent;D='/root/autodl-tmp/GaussianFluids_audit_20261104/time_attribution_20261105'
for name in ['timing_support.py','profile_complete.py','probe_profiler.py','run_profile_queue.py','DRIVER_MANIFEST.json']:
 print(rpc('put',local=str(N/name),remote=D+'/'+name))
assert not (N/'QUEUE_LAUNCH_INTENT.json').exists();(N/'QUEUE_LAUNCH_INTENT.json').write_text(json.dumps(dict(uuid='849b4f85da-06c8c36f',path=D),indent=2));out=rpc('exec',cmd=f'nohup /root/miniconda3/bin/python -u {D}/run_profile_queue.py > {D}/queue.log 2>&1 < /dev/null & echo $!');print(out);(N/'QUEUE_LAUNCH.json').write_text(json.dumps(out,indent=2))
