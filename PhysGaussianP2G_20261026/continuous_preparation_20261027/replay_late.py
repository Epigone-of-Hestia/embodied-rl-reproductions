"""Freeze late C0 inputs and compare single-step propagation; no boundary replay."""
from pathlib import Path
import argparse,hashlib,json,os
os.environ['OMP_NUM_THREADS']='1';os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from gpu_common import initialize,construct,scatter,write_json
from diagnostic_metrics import grid_diagnosis,distance

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--inputs',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(exist_ok=False)
 wp,torch,mu,Base,ext,device=initialize(a.root);source=a.root/'project/PhysGaussianPrep/runtime/PhysGaussian'
 specs=[dict(name='C0',original=False,group=1,mode=0,group_mass=False),dict(name='G8',original=False,group=8,mode=0,group_mass=False)]
 specs += [dict(name=f'M{s}',original=False,group=s,mode=0,group_mass=True) for s in [2,4,8]]
 specs += [dict(name='M8_fp64',original=False,group=8,mode=1,group_mass=True),dict(name='M8_comp',original=False,group=8,mode=2,group_mass=True)]
 report=dict(status='RUNNING',device=device,rows=[],formal_acceptance=False);write_json(a.output/'result.json',report)
 for folder in sorted(a.inputs.glob('replay_*')):
  meta=json.loads((folder/'micro.json').read_text());file=folder/'input.npz'
  if hashlib.sha256(file.read_bytes()).hexdigest()!=meta['input_sha256']:raise RuntimeError('replay identity mismatch')
  with np.load(file,allow_pickle=False) as z:initial={k:z[k].copy() for k in z.files}
  x=initial['state.particle_x'];g=meta['scalars']['model.n_grid'];inv=meta['scalars']['model.inv_dx'];base=np.trunc(x*inv-.5).astype(np.int64)
  valid=(initial['state.particle_selection']==0)&(base>=0).all(1)&(base+2<g).all(1);b=base[valid]
  counts=np.zeros(g**3,dtype=np.int64)
  for i in range(3):
   for j in range(3):
    for k in range(3):counts+=np.bincount(((b[:,0]+i)*g+b[:,1]+j)*g+b[:,2]+k,minlength=g**3)
  reference=None
  for spec in specs:
   for repeat in range(3):
    state,model,arrays=construct(wp,mu,initial,meta);wp.synchronize()
    if any(not np.array_equal(v.numpy(),initial[key]) for key,v in arrays.items()):raise RuntimeError('full-state restoration differs')
    scatter(wp,torch,mu,Base,ext,source,state,model,meta['dt'],spec);wp.synchronize()
    mass=state.grid_m.numpy().copy();q=state.grid_v_in.numpy().copy()
    wp.launch(mu.grid_normalization_and_gravity,dim=(g,g,g),inputs=[state,model,meta['dt']],device='cuda:0');wp.synchronize();u=state.grid_v_out.numpy().copy()
    wp.launch(mu.g2p,dim=meta['dim'],inputs=[state,model,meta['dt']],device='cuda:0');wp.synchronize()
    vals={n:getattr(state,n).numpy().copy() for n in ['particle_C','particle_v','particle_F_trial']}
    wp.launch(mu.compute_stress_from_F_trial,dim=meta['dim'],inputs=[state,model,meta['dt']],device='cuda:0');wp.synchronize();vals['particle_stress']=state.particle_stress.numpy().copy()
    if reference is None:reference=dict(m=mass,q=q,u=u,**vals)
    grid=grid_diagnosis(mass,q,reference['m'],reference['q'])
    for node in grid['worst_nodes']:node['contribution_count']=int(counts[node['node']])
    row=dict(substep=meta['substep'],input_sha256=meta['input_sha256'],candidate=spec['name'],repeat=repeat,
     grid=grid,phases={'grid_out':distance(u,reference['u']),**{n:distance(v,reference[n]) for n,v in vals.items()}},
     node_counts=dict(active_nodes=int((counts>0).sum()),maximum=int(counts.max()),total=int(counts.sum())))
    report['rows'].append(row);print(meta['substep'],spec['name'],repeat,row['phases']['particle_stress']['rmse'],flush=True)
    del state,model,arrays
   write_json(a.output/'result.json',report)
 report['status']='COMPLETED_LATE_SAME_INPUT_REPLAY';write_json(a.output/'result.json',report)

if __name__=='__main__':main()
