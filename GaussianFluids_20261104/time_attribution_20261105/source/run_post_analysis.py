import hashlib,json,subprocess,time,traceback
from pathlib import Path
N=Path(__file__).resolve().parent;P='/root/miniconda3/bin/python';assert not (N/'POST_INTENT.json').exists();(N/'POST_INTENT.json').write_text(json.dumps(dict(start=time.time())))
while not (N/'queue.exit').exists():time.sleep(5)
assert (N/'queue.exit').read_text().strip()=='0'
try:
 with (N/'analysis.log').open('w') as f:p=subprocess.run([P,'-u',str(N/'analyze_times.py')],stdout=f,stderr=subprocess.STDOUT)
 assert p.returncode==0
 import torch
 rows=[]
 for name in ['baseline_rep0','kernel_rep0','attribution_rep0','baseline_rep1','attribution_rep1']:
  p=N/name/'gaussian_velocity_1.pt';d=torch.load(p,map_location='cpu');fields={}
  for k in ['positions','scalings','rotations','values']:
   a=d[k];assert a.dtype==torch.float32 and bool(torch.isfinite(a).all());fields[k]=list(a.shape)
  rows.append(dict(name=name,checkpoint1_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),finite_FP32=True,shapes=fields))
 (N/'OUTPUT_SANITY.json').write_text(json.dumps(dict(status='PASSED',scope='Finite original outputs, not optimization correctness or long trajectory',runs=rows),indent=2));(N/'post.exit').write_text('0\n');print('ANALYSIS_AND_SANITY_COMPLETE',flush=True)
except BaseException:
 (N/'post.exit').write_text('1\n');traceback.print_exc();raise
