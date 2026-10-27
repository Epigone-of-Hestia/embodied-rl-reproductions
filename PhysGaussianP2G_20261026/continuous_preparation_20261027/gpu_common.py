"""Lazy GPU imports: importing this module is safe on a CPU-only machine."""
from pathlib import Path
import hashlib
import json
import sys
import os

HERE = Path(__file__).resolve().parent


def identity(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def initialize(root):
    import warp as wp
    import torch
    source=Path(root)/'project/PhysGaussianPrep/runtime/PhysGaussian'
    sys.path[:0]=[str(source/'mpm_solver_warp'),str(Path(root)/'optimization')]
    import mpm_utils as mu
    from p2g_optimization import Optimization
    wp.init();wp.config.verify_cuda=False;wp.ScopedTimer.enabled=False
    if not torch.cuda.is_available():raise RuntimeError('GPU is required')
    cap=torch.cuda.get_device_capability()
    os.environ['TORCH_CUDA_ARCH_LIST']=f'{cap[0]}.{cap[1]}'
    os.environ['MAX_JOBS']='2'
    from prepare_cuda import generate
    dest=HERE/'p2g_diagnostic.cu'
    digest=generate(Path(root)/'optimization/p2g_cuda.cu',dest)
    from torch.utils.cpp_extension import load
    ext=load(name='p2g_diagnosis_'+digest[:12]+'_'+str(cap[0])+str(cap[1]),sources=[str(dest)],
        extra_cuda_cflags=['-O3','--fmad=false','-lineinfo'],extra_cflags=['-O3'],verbose=False)
    return wp,torch,mu,Optimization,ext,dict(gpu=torch.cuda.get_device_name(),capability=list(cap),
        torch=torch.__version__,python=sys.version,cuda_source_sha256=digest,
        frozen_cuda_sha256=identity(Path(root)/'optimization/p2g_cuda.cu'))


def load_fixture(root, index=0):
    import numpy as np
    dataset=Path(root)/'baseline-fixtures-3080ti-v2'
    manifest=json.loads((dataset/'INPUT_MANIFEST.json').read_text())
    entry=manifest['inputs'][index];path=dataset/entry['path']
    if identity(path)!=entry['sha256']:raise RuntimeError('fixture identity mismatch')
    with np.load(path,allow_pickle=False) as z:values={k:z[k].copy() for k in z.files}
    meta=json.loads((path.parent/'micro.json').read_text())
    return values,meta,dict(path=str(path),sha256=entry['sha256'])


def construct(wp,mu,values,meta):
    objects={'state':mu.MPMStateStruct(),'model':mu.MPMModelStruct()};arrays={}
    for group,obj in objects.items():
        for name,var in obj._cls.vars.items():
            key=group+'.'+name
            if key in values:
                arr=wp.array(values[key],dtype=var.type.dtype,device='cuda:0')
                setattr(obj,name,arr);arrays[key]=arr
            elif key in meta['scalars']:
                value=meta['scalars'][key]
                setattr(obj,name,var.type(*value) if isinstance(value,list) else value)
            else:raise RuntimeError('missing complete fixture field '+key)
    return objects['state'],objects['model'],arrays


def candidate_specs():
    return [dict(name='B0',original=True,group=1,mode=0,group_mass=False),
            dict(name='C0',original=False,group=1,mode=0,group_mass=False)]+[
        dict(name=f'G_s{s}',original=False,group=s,mode=0,group_mass=False) for s in [1,2,4,8]]+[
        dict(name=f'G_s8_{mode}_m{int(mass)}',original=False,group=8,mode=i,group_mass=mass)
        for mode,i,mass in [('fp64',1,False),('compensated',2,False),('matched',0,True),('fp64',1,True)]]


def scatter(wp,torch,mu,Optimization,ext,source,state,model,dt,spec):
    if spec['original']:
        wp.launch(mu.p2g_apic_with_stress,dim=len(state.particle_x),inputs=[state,model,dt],device='cuda:0')
        return
    # Reuse tested key construction/stable sort; fresh object => fresh current order.
    op=Optimization(source,'C0',extension=ext,group_size=spec['group'])
    op.sorted_order(state,model)
    x,v,C,s,vol,m,sel,gm,gv=op.tensors
    with torch.cuda.stream(op.external):
        ext.p2g(x,v,C,s,vol,m,sel,op.order,op.sorted_keys,gm,gv,
            float(model.dx),float(model.inv_dx),float(model.rpic_damping),float(dt),int(model.n_grid),
            spec['name']!='C0',spec['group'],spec['mode'],spec['group_mass'])
    op.check()


def write_json(path, value):
    path=Path(path);tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value,indent=2,allow_nan=False),encoding='utf-8');tmp.replace(path)
