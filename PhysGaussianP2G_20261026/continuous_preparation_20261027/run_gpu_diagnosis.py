"""Same-input P2G -> normalization -> G2P -> next stress diagnostic.
No boundary replay, no renderer, no timing claim, no power APIs.
"""
from pathlib import Path
import argparse
import copy
import os
import time
os.environ['OMP_NUM_THREADS']='1';os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from diagnostic_metrics import distance,grid_diagnosis
from gpu_common import initialize,load_fixture,construct,candidate_specs,scatter,write_json,identity


def synthetic(values,meta,n,seed=42):
    rng=np.random.default_rng(seed);n0=meta['dim'];out={}
    for key,v in values.items():
        if key in ['state.particle_cov','state.particle_init_cov']:out[key]=v[:6*n].copy()
        elif v.ndim and v.shape[0]==n0:out[key]=v[:n].copy()
        else:out[key]=v.copy()
    dx=meta['scalars']['model.dx']
    out['state.particle_x'][:]=rng.uniform(8*dx,11*dx,(n,3))
    out['state.particle_mass'][:]=10**rng.uniform(-8,-3,n)
    out['state.particle_vol'][:]=1e-5
    out['state.particle_selection'][:]=0
    out['state.particle_C'][:]=0;out['state.particle_stress'][:]=0
    out['state.particle_F'][:]=np.eye(3);out['state.particle_F_trial'][:]=np.eye(3)
    for field in ['grid_m','grid_v_in','grid_v_out']:out['state.'+field][:]=0
    m=copy.deepcopy(meta);m['dim']=n;m['scalars']['model.gravitational_accelaration']=[0,0,0]
    return out,m


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--real-inputs',type=int,default=3);p.add_argument('--repeats',type=int,default=3)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    report=dict(status='RUNNING',gpu_executed=False,formal_acceptance=False,rows=[],
        scope='isolated same-input phases, no BC/collider/time modifiers replay; not complete trajectory')
    write_json(a.output/'result.json',report)
    try:
        wp,torch,mu,Optimization,ext,device=initialize(a.root);report['device']=device
        source=a.root/'project/PhysGaussianPrep/runtime/PhysGaussian'
        values,meta,origin=load_fixture(a.root)
        cases=[]
        for velocity in [[.125,-.25,.375],[.1,.3,-.2]]:
            v,m=synthetic(values,meta,4097);v['state.particle_v'][:]=velocity
            cases.append(('constant_'+str(len(cases)),v,m,dict(synthetic=True,seed=42,velocity=velocity),velocity))
        for i in range(a.real_inputs):
            v,m,origin=load_fixture(a.root,i)
            cases.append(('real_'+str(i),v,m,origin,None))
        for label,initial,m,origin,velocity in cases:
            # Zero-entry grid is mandatory: otherwise a previous scatter would contaminate q/m.
            if np.any(initial['state.grid_m']) or np.any(initial['state.grid_v_in']):
                raise RuntimeError('fixture must enter P2G with a zero grid')
            references={};control={}
            for spec in candidate_specs():
                for repeat in range(a.repeats):
                    state,model,arrays=construct(wp,mu,initial,m)
                    # Prove every uploaded array was restored before any kernel runs.
                    wp.synchronize()
                    if any(not np.array_equal(arr.numpy(),initial[k]) for k,arr in arrays.items()):
                        raise RuntimeError('same-input restore mismatch')
                    scatter(wp,torch,mu,Optimization,ext,source,state,model,m['dt'],spec);wp.synchronize()
                    mass=state.grid_m.numpy().copy();momentum=state.grid_v_in.numpy().copy()
                    wp.launch(mu.grid_normalization_and_gravity,dim=(model.n_grid,)*3,inputs=[state,model,m['dt']],device='cuda:0')
                    wp.synchronize();grid_out=state.grid_v_out.numpy().copy()
                    wp.launch(mu.g2p,dim=m['dim'],inputs=[state,model,m['dt']],device='cuda:0');wp.synchronize()
                    fields={n:getattr(state,n).numpy().copy() for n in ['particle_v','particle_C','particle_F_trial']}
                    if velocity is None:
                        wp.launch(mu.compute_stress_from_F_trial,dim=m['dim'],inputs=[state,model,m['dt']],device='cuda:0');wp.synchronize()
                        fields['particle_stress']=state.particle_stress.numpy().copy()
                        fields['particle_F']=state.particle_F.numpy().copy()
                    snapshot=dict(mass=mass,momentum=momentum,grid_out=grid_out,**fields)
                    if spec['name'] in ['B0','C0'] and repeat==0:references[spec['name']]=snapshot
                    reference=references['B0' if spec['name']=='B0' else 'C0']
                    row=dict(case=label,origin=origin,candidate=spec,repeat=repeat,
                        grid=grid_diagnosis(mass,momentum,reference['mass'],reference['momentum'],velocity),
                        phases={n:distance(val,reference[n]) for n,val in snapshot.items() if n not in ['mass','momentum']})
                    if spec['name']=='C0' and repeat:
                        for n,d in row['phases'].items():control[n]=max(control.get(n,0.),d['rmse'])
                    row['self_control_max_rmse_so_far']=control.copy()
                    if velocity is not None:
                        row['invariant']=dict(g2p_velocity=distance(fields['particle_v'],np.broadcast_to(velocity,fields['particle_v'].shape)),
                            C_zero=distance(fields['particle_C'],np.zeros_like(fields['particle_C'])),
                            F_trial_identity=distance(fields['particle_F_trial'],np.broadcast_to(np.eye(3),fields['particle_F_trial'].shape)))
                    report['rows'].append(row)
                    with (a.output/'samples.jsonl').open('a') as f:
                        import json;f.write(json.dumps(row,allow_nan=False)+'\n')
                    print(label,spec['name'],repeat,'grid_u_rmse',row['grid']['velocity_fp64_quotient']['rmse'],flush=True)
                    del arrays,state,model
                write_json(a.output/'result.json',report)
            # Only small JSON statistics are returned to the local PC; arrays stay in RAM here.
        report.update(status='COMPLETED_DIAGNOSTIC_NOT_FORMAL_PASS',gpu_executed=True,
            script_sha256=identity(__file__),elapsed_unix=time.time())
    except BaseException as exc:
        report.update(status='FAILED',error=repr(exc));raise
    finally:write_json(a.output/'result.json',report)


if __name__=='__main__':main()
