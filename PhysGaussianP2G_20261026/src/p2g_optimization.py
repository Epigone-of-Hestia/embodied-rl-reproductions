"""S1: sorted original Warp arithmetic. C0/G1: same CUDA backend, direct/grouped.
No particle array permutation, no approximation, no CPU sorting or grid transfers.
"""
from pathlib import Path
import ast
import hashlib
import importlib.util
import os
import sys
import warp as wp
import torch

ROOT=Path(__file__).resolve().parent

def prepare_sorted_module(source):
    path=Path(source)/'mpm_solver_warp/mpm_utils.py'
    tree=ast.parse(path.read_text())
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='p2g_apic_with_stress')
    node.name='p2g_sorted_original'
    node.args.args += [ast.arg(arg='order',annotation=ast.parse('wp.array(dtype=wp.int64)',mode='eval').body),
                       ast.arg(arg='valid',annotation=ast.parse('wp.array(dtype=wp.int32)',mode='eval').body)]
    replaced=0
    for statement in node.body:
        if isinstance(statement,ast.Assign) and ast.unparse(statement)=='p = wp.tid()':
            statement.value=ast.parse('wp.int(order[wp.tid()])',mode='eval').body;replaced+=1
        if isinstance(statement,ast.If) and ast.unparse(statement.test)=='state.particle_selection[p] == 0':
            statement.test=ast.parse('state.particle_selection[p] == 0 and valid[p] == 1',mode='eval').body
    if replaced!=1:raise RuntimeError('upstream P2G AST changed')
    ast.fix_missing_locations(node)
    prelude='import warp as wp\nfrom mpm_utils import MPMStateStruct, MPMModelStruct, compute_dweight\n'
    keys='''
@wp.kernel
def make_keys(state: MPMStateStruct, model: MPMModelStruct, keys: wp.array(dtype=wp.int64), valid: wp.array(dtype=wp.int32), errors: wp.array(dtype=wp.int32)):
    p=wp.tid()
    keys[p]=wp.int64(2147483647)
    valid[p]=0
    if state.particle_selection[p] == 0:
        z=state.particle_x[p]*model.inv_dx
        bx=wp.int(z[0]-0.5)
        by=wp.int(z[1]-0.5)
        bz=wp.int(z[2]-0.5)
        g=model.n_grid
        if bx>=0 and by>=0 and bz>=0 and bx+2<g and by+2<g and bz+2<g:
            keys[p]=wp.int64((bx*g+by)*g+bz)
            valid[p]=1
        else:
            wp.atomic_add(errors,0,1)
'''
    text=prelude+ast.unparse(node)+'\n'+keys
    dest=ROOT/'generated_sorted_kernel.py'
    if dest.exists() and dest.read_text()!=text:raise RuntimeError('generated sorted kernel changed; use a fresh build directory')
    dest.write_text(text)
    spec=importlib.util.spec_from_file_location('generated_sorted_kernel',dest)
    mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
    return mod

def load_cuda():
    from torch.utils.cpp_extension import load
    os.environ.setdefault('TORCH_CUDA_ARCH_LIST','8.6');os.environ.setdefault('MAX_JOBS','2')
    return load(name='p2g_grouped_sm86_v4_current_segments',sources=[str(ROOT/'p2g_cuda.cu')],
                extra_cuda_cflags=['-O3','--fmad=false','-lineinfo'],extra_cflags=['-O3'],verbose=False)

class Optimization:
    def __init__(self,source,variant,real_launch=None,extension=None,group_size=32):
        if variant not in ['S1','C0','G1','G2']:raise ValueError(variant)
        self.variant=variant;self.group_size=group_size;self.mod=prepare_sorted_module(source)
        self.ext=(extension or load_cuda()) if variant in ['C0','G1','G2'] else None
        self.real=real_launch or wp.launch;self.state=None;self.calls=0
    def bind(self,state,model):
        self.state=state;self.model=model;self.n=len(state.particle_x)
        device=state.particle_x.device
        self.keys=wp.empty(self.n,dtype=wp.int64,device=device)
        self.valid=wp.empty(self.n,dtype=wp.int32,device=device)
        self.errors=wp.zeros(1,dtype=wp.int32,device=device)
        self.keys_t=wp.to_torch(self.keys);self.error_t=wp.to_torch(self.errors)
        names=['particle_x','particle_v','particle_C','particle_stress','particle_vol','particle_mass','particle_selection','grid_m','grid_v_in']
        self.tensors=[wp.to_torch(getattr(state,n)) for n in names]
        self.external=torch.cuda.ExternalStream(wp.get_stream(device).cuda_stream,device=self.tensors[0].device)
    def sorted_order(self,state,model):
        if self.state is not state:self.bind(state,model)
        self.real(self.mod.make_keys,dim=self.n,inputs=[state,model,self.keys,self.valid,self.errors],device=state.particle_x.device)
        if self.variant!='G2' or self.calls%16==0:
            with torch.cuda.stream(self.external):
                self.sorted_keys,self.order=torch.sort(self.keys_t,stable=True)
                self.order_wp=wp.from_torch(self.order,dtype=wp.int64)
    def run_sorted(self,state,model,dt):
        if self.variant=='S1':
            return self.real(self.mod.p2g_sorted_original,dim=self.n,inputs=[state,model,dt,self.order_wp,self.valid],device=state.particle_x.device)
        x,v,C,s,vol,m,sel,gm,gv=self.tensors
        with torch.cuda.stream(self.external):
            return self.ext.p2g(x,v,C,s,vol,m,sel,self.order,self.sorted_keys,gm,gv,float(model.dx),float(model.inv_dx),float(model.rpic_damping),float(dt),int(model.n_grid),self.variant in ['G1','G2'],self.group_size)
    def execute(self,state,model,dt):
        self.sorted_order(state,model);self.calls+=1
        return self.run_sorted(state,model,dt)
    def check(self):
        if self.state is not None and int(self.error_t.item())!=0:raise RuntimeError('particle interpolation stencil out of grid bounds')
    def install(self):
        def launch(*args,**kwargs):
            kernel=kwargs.get('kernel',args[0] if args else None)
            if getattr(kernel,'key','').endswith('p2g_apic_with_stress'):
                if kwargs.get('stream') or kwargs.get('outputs'):raise RuntimeError('unexpected P2G launch interface')
                state,model,dt=kwargs['inputs'];return self.execute(state,model,dt)
            return self.real(*args,**kwargs)
        wp.launch=launch
        return self
