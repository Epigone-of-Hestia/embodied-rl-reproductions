"""Diagnostic adapter around the archived full trajectory driver.
State capture perturbs timing: these runs MUST NOT be used for speed claims.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import runpy
import sys
import ctypes
import numpy as np
from gpu_common import initialize,write_json

def original_kernel_required(name,original,ratio32):
    return name!='grid_normalization_and_gravity' or original or ratio32

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--frames',type=int,default=16);p.add_argument('--group',type=int,choices=[1,2,4,8],default=8)
    p.add_argument('--accumulation',choices=['fp32','fp64','compensated'],default='fp32')
    p.add_argument('--group-mass',action='store_true');p.add_argument('--reuse',type=int,choices=[1,16],default=1)
    p.add_argument('--save-replay',action='store_true');p.add_argument('--warmup',type=int,default=0)
    p.add_argument('--snapshots',default='');p.add_argument('--config',type=Path)
    p.add_argument('--backend',choices=['grouped','unrolled256','loop256','loop128'],default='grouped')
    p.add_argument('--order',choices=['sorted','original'],default='sorted')
    p.add_argument('--moving-camera',action='store_true')
    p.add_argument('--ratio32',action='store_true')
    p.add_argument('--direct',action='store_true');p.add_argument('--original',action='store_true')
    p.add_argument('--trace-steps',default='0,1,2,3,7,15,31');a=p.parse_args()
    if a.output.exists():raise ValueError('new trajectory output required')
    if (a.backend!='grouped' or a.order=='original') and (not a.direct or a.group_mass or a.accumulation!='fp32'):
        raise ValueError('alternate scheduling is direct FP32 only')
    wp,torch,mu,Base,ext,device=initialize(a.root)
    from global_backend import load_backend as load_global
    ext,global_digest=load_global(a.root);device['global64_source_sha256']=global_digest
    if a.backend!='grouped':
        from direct_backend import load_backend
        ext,digest=load_backend(a.root,a.backend);device['direct_backend_sha256']=digest
    from solver_import import pin_solver_package
    pin_solver_package(a.root/'project/PhysGaussianPrep/runtime/PhysGaussian')
    import p2g_optimization
    trace=a.output.parent/(a.output.name+'-phases');trace.mkdir(exist_ok=False)
    chosen={int(s) for s in a.trace_steps.split(',') if s};counter=[0];records=[]
    real=wp.launch;routing={'skipped_standard_normalization':0,'ran_standard_normalization':0}
    fields={
        'stress':['particle_F','particle_stress'],
        'p2g_input':['particle_x','particle_v','particle_C','particle_stress'],
        'p2g':['grid_m','grid_v_in'],
        'normalize':['grid_v_out'],
        'g2p':['particle_x','particle_v','particle_C','particle_F_trial']}
    def capture(phase,state,step,model=None,dt=None):
        if step not in chosen:return
        wp.synchronize()
        n=len(state.particle_x);ids=np.linspace(0,n-1,min(8192,n),dtype=np.int64)
        arrays={}
        for name in fields[phase]:
            value=getattr(state,name).numpy()
            arrays[name]=value[ids].copy() if name.startswith('particle_') else value.copy()
        arrays['particle_ids']=ids
        dest=trace/f'{step:06}_{phase}.npz';np.savez(dest,**arrays)
        records.append(dict(substep=step,phase=phase,file=dest.name,sha256=hashlib.sha256(dest.read_bytes()).hexdigest()))
        write_json(trace/'index.json',dict(records=records,scope='sampled particle IDs, full grids; selected substeps only',
            performance_valid=False,first_missing_substep_is_unknown=True))
        if a.save_replay and phase=='p2g_input':
            if model is None or dt is None:raise RuntimeError('full replay missing model/dt')
            replay=trace/f'replay_{step:06}';replay.mkdir(exist_ok=False);full={};scalars={}
            for group,obj in [('state',state),('model',model)]:
                for name in obj._cls.vars:
                    key=group+'.'+name;value=getattr(obj,name)
                    if hasattr(value,'numpy'):full[key]=value.numpy().copy()
                    elif isinstance(value,ctypes.Array):scalars[key]=list(value)
                    else:scalars[key]=getattr(value,'value',value)
            np.savez(replay/'input.npz',**full)
            write_json(replay/'micro.json',dict(dim=len(state.particle_x),dt=float(dt),scalars=scalars,
                input_sha256=hashlib.sha256((replay/'input.npz').read_bytes()).hexdigest(),
                substep=step,scope='complete state/model at P2G entry; BC params are outside this isolated replay'))
    def observer(*args,**kwargs):
        kernel=kwargs.get('kernel',args[0] if args else None)
        name=getattr(kernel,'key','').split('.')[-1]
        inputs=kwargs.get('inputs',args[2] if len(args)>2 else [])
        phase={'compute_stress_from_F_trial':'stress','grid_normalization_and_gravity':'normalize','g2p':'g2p'}.get(name)
        step=counter[0]
        if name=='p2g_apic_with_stress':capture('p2g_input',inputs[0],step,inputs[1],inputs[2])
        use_original=original_kernel_required(name,a.original,a.ratio32)
        if name=='grid_normalization_and_gravity':routing['ran_standard_normalization' if use_original else 'skipped_standard_normalization']+=1
        result=real(*args,**kwargs) if use_original else None
        if phase:
            # For normalization/G2P, the last P2G incremented the step counter.
            capture(phase,inputs[0],step if phase=='stress' else step-1)
        if name=='p2g_apic_with_stress':
            capture('p2g',inputs[0],step);counter[0]+=1
        return result
    class DiagnosticOptimization(Base):
        def __init__(self,source,variant,real_launch=None,extension=None,group_size=8):
            super().__init__(source,'G2' if a.reuse==16 else 'G1',real_launch=observer,extension=ext,group_size=a.group)
        def bind(self,state,model):
            super().bind(state,model)
            with torch.cuda.stream(self.external):
                self.md=torch.zeros_like(self.tensors[-2],dtype=torch.float64)
                self.qd=torch.zeros_like(self.tensors[-1],dtype=torch.float64)
                self.u=wp.to_torch(state.grid_v_out)
        def sorted_order(self,state,model):
            if a.order=='sorted':return super().sorted_order(state,model)
            if self.state is not state:self.bind(state,model)
            self.real(self.mod.make_keys,dim=self.n,inputs=[state,model,self.keys,self.valid,self.errors],device=state.particle_x.device)
            if not hasattr(self,'order'):
                with torch.cuda.stream(self.external):
                    self.order=torch.arange(self.n,device=self.keys_t.device,dtype=torch.int64)
                    self.sorted_keys=self.keys_t
        def run_sorted(self,state,model,dt):
            step=counter[0];capture('p2g_input',state,step,model,dt)
            x,v,C,s,vol,m,sel,gm,gv=self.tensors
            with torch.cuda.stream(self.external):
                ext.p2g(x,v,C,s,vol,m,sel,self.order,self.sorted_keys,self.md,self.qd,float(model.dx),float(model.inv_dx),
                    float(model.rpic_damping),float(dt),int(model.n_grid),not a.direct,a.group,
                    ['fp32','fp64','compensated'].index(a.accumulation),a.group_mass)
                gravity=model.gravitational_accelaration
                ext.finish(self.md,self.qd,gm,gv,self.u,float(gravity[0]),float(gravity[1]),float(gravity[2]),float(dt),not a.ratio32)
            capture('p2g',state,step);counter[0]+=1
    # The normalization route is required even when trace capture is disabled.
    wp.launch=observer;p2g_optimization.Optimization=DiagnosticOptimization
    cfg=json.loads((a.config or a.root/'baseline-fixtures-3080ti-v2/config.json').read_text());cfg['frame_num']=a.frames
    cfgpath=trace/'config.json';write_json(cfgpath,cfg)
    project=a.root/'project/PhysGaussianPrep';driver=project/'scripts/optimization_entry.py'
    sys.argv=[str(driver),'--source',str(project/'runtime/PhysGaussian'),'--model',str(project/'runtime/assets/ficus_whitebg-trained'),
        '--config',str(cfgpath),'--output',str(a.output),'--mode','minimal','--variant','diagnostics-off',
        '--optimization','B0' if a.original else 'C0' if a.direct else 'G1','--group-size',str(a.group),'--warmup',str(a.warmup)]
    if not a.moving_camera:sys.argv+=['--fixed-camera']
    if a.snapshots:sys.argv+=['--snapshots',a.snapshots]
    try:runpy.run_path(str(driver),run_name='__main__')
    finally:
        wp.launch=real
        write_json(trace/'diagnostic_identity.json',dict(device=device,args={k:str(v) if isinstance(v,Path) else v for k,v in vars(a).items()},
            driver_sha256=hashlib.sha256(driver.read_bytes()).hexdigest(),performance_valid=False,
            adapter_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            routing_counters=routing,
            complete_trajectory_uses_official_BC=True,scope='diagnostic wrapper; not a formal acceptance run'))


if __name__=='__main__':main()
