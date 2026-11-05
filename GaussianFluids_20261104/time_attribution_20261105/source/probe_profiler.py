import json,os,sys
from pathlib import Path
N=Path(__file__).resolve().parent;H=N.parent;sys.path.insert(0,str(H/'official/3D'));sys.argv=['probe','--device','0','--dir',str(N/'profiler_smoke')]
import torch,taichi as ti,numpy as np
init=ti.init
def patched(*a,**kw):kw['kernel_profiler']=True;return init(*a,**kw)
ti.init=patched
import GSR
from timing_support import TimingLedger
g=GSR.GaussianSplatting3DFast(0.,1.,0.,1.,0.,1.,np.zeros((1,3)),dim=3,load_file=str(H/'results/ring_collide_wall/gaussian_velocity_0.pt'))
x=torch.tensor([[.4,.5,.5],[.6,.5,.5]],dtype=torch.float32,device='cuda');ledger=TimingLedger('attribution')
for _ in range(2):
 with ledger.scope('GSR.get_losses.physics_gradient'):
  val,j=g.get_losses(x,ref_vor=torch.zeros_like(x),weight_vor=1.,ref_hel=torch.zeros(2,device='cuda'),weight_hel=1.,weight_div=1.)
 assert bool(torch.isfinite(val).all()) and bool(torch.isfinite(j).all())
rows=[r for r in ledger.kernels.values() if r['context']=='GSR.get_losses.physics_gradient'];assert rows and all(r['calls']==2 for r in rows),rows
before=ledger.kernel_event_count;ledger.collect('must_be_empty');assert ledger.kernel_event_count==before,'Backend clear did not clear records'
report=dict(status='PASSED',rows=rows,role_proof='get_losses_ti source: first outer Q loop produces val/J; after scalar Q=0 gate second outer Q loop computes derivatives and atomic updates. Native kernel_1_range_for / kernel_3_range_for correspondence audited separately.',**ledger.result());(N/'PROFILER_SMOKE.json').write_text(json.dumps(report,indent=2));print(json.dumps(dict(status=report['status'],kernel_names=[r['name'] for r in rows],events=before)),flush=True)
