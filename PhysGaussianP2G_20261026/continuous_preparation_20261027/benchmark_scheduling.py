"""Bounded isolated scheduling screen; same FP32 contributions, no new physics."""
from pathlib import Path
import argparse,sys,json
import numpy as np
from gpu_common import initialize,load_fixture,construct,write_json
from direct_backend import load_backend

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(exist_ok=False)
 wp,torch,mu,Base,ext,device=initialize(a.root)
 extensions={'unrolled256':load_backend(a.root,'unrolled256')[0],'loop256':load_backend(a.root,'loop256')[0],'loop128':load_backend(a.root,'loop128')[0]}
 specs=[('B0',None,False),('C0_sorted',ext,True),('direct_unrolled',extensions['unrolled256'],False),('direct_loop256',extensions['loop256'],False),('direct_loop128',extensions['loop128'],False),('matched8',ext,True)]
 report=dict(status='RUNNING',device=device,rows=[],formal_acceptance=False,scope='fixed-state hot-cache isolated P2G interval incl key/sort; not completed frame')
 write_json(a.output/'result.json',report)
 source=a.root/'project/PhysGaussianPrep/runtime/PhysGaussian'
 for index in range(3):
  initial,meta,origin=load_fixture(a.root,index);state,model,arrays=construct(wp,mu,initial,meta)
  saved={k:wp.clone(v) for k,v in arrays.items()};wp.synchronize();stream=wp.get_stream('cuda:0');external=torch.cuda.ExternalStream(stream.cuda_stream,device=0)
  reference=None
  for name,extension,sorted_order in specs:
   op=None if name=='B0' else Base(source,'C0',extension=extension,group_size=8)
   samples=[]
   for i in range(25):
    for k,v in arrays.items():wp.copy(v,saved[k],stream=stream)
    wp.synchronize()
    begin=torch.cuda.Event(enable_timing=True);end=torch.cuda.Event(enable_timing=True);begin.record(external)
    if op is None:wp.launch(mu.p2g_apic_with_stress,dim=meta['dim'],inputs=[state,model,meta['dt']],device='cuda:0')
    else:
     if sorted_order:op.sorted_order(state,model)
     else:
      if op.state is not state:op.bind(state,model)
      op.real(op.mod.make_keys,dim=op.n,inputs=[state,model,op.keys,op.valid,op.errors],device='cuda:0')
      if not hasattr(op,'order'):
       with torch.cuda.stream(op.external):op.order=torch.arange(op.n,device=op.keys_t.device,dtype=torch.int64);op.sorted_keys=op.keys_t
     x,v,C,s,vol,m,sel,gm,gv=op.tensors
     with torch.cuda.stream(op.external):
      extension.p2g(x,v,C,s,vol,m,sel,op.order,op.sorted_keys,gm,gv,model.dx,model.inv_dx,model.rpic_damping,meta['dt'],model.n_grid,name=='matched8',8,0,name=='matched8')
    end.record(external);end.synchronize()
    if op:op.check()
    if i>=5:samples.append(begin.elapsed_time(end))
   got={n:getattr(state,n).numpy().copy() for n in ['grid_m','grid_v_in']}
   if reference is None:reference=got
   passed=all(np.allclose(got[k],reference[k],atol=1e-6,rtol=1e-4) and np.isfinite(got[k]).all() for k in got)
   row=dict(input=origin,candidate=name,median_ms=float(np.median(samples)),samples_ms=samples,single_step_tolerance_pass=bool(passed));report['rows'].append(row)
   write_json(a.output/'result.json',report);print(index,name,row['median_ms'],passed,flush=True)
   if not passed:raise RuntimeError('scheduling replay mismatch '+name)
 report['status']='COMPLETED_ISOLATED_SCHEDULING_SCREEN';write_json(a.output/'result.json',report)

if __name__=='__main__':main()
