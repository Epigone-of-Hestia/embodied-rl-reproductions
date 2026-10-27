"""Capture actual FP32 GPU per-particle contributions BEFORE any reduction.
Compare scatter output to their fixed-order CPU FP64 sums, not physical truth.
"""
from pathlib import Path
import argparse
import hashlib
import os
os.environ['OMP_NUM_THREADS']='1';os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from diagnostic_metrics import grid_diagnosis
from gpu_common import initialize,construct,load_fixture,candidate_specs,scatter,write_json
from prepare_cuda import FROZEN_SHA


def capture_source(original):
    raw=Path(original).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=FROZEN_SHA:raise ValueError('frozen identity mismatch')
    text=raw.decode('utf-8').split('\nvoid p2g(',1)[0]
    text=text.replace('__global__ void scatter(', '__global__ void capture(')
    if text.count('float* gm,float* gv')!=1:raise ValueError('kernel interface changed')
    text=text.replace('float* gm,float* gv','float* out,int* nodes')
    start=text.index(' unsigned peers=0;');end=text.index(' if(valid){m=mass',start)
    text=text[:start]+text[end:]
    start=text.index('  if(GROUPED){\n   #pragma unroll\n   for(int offset=16;')
    text=text[:start]+'''
  const int row=t*27+q;
  nodes[row]=((base[0]+i)*g+base[1]+j)*g+base[2]+k;
  out[4*row]=a0;
  for(int c=0;c<3;c++)out[4*row+c+1]=a[c];
 }
}
void record(torch::Tensor x,torch::Tensor v,torch::Tensor C,torch::Tensor s,
 torch::Tensor vol,torch::Tensor mass,torch::Tensor sel,torch::Tensor ids,torch::Tensor keys,
 torch::Tensor out,torch::Tensor nodes,double dx,double inv,double damping,double dt,int64_t g){
 c10::cuda::CUDAGuard guard(x.device());
 int n=x.size(0);TORCH_CHECK(out.numel()==n*27*4&&nodes.numel()==n*27,"capture shapes");
 if(n==0)return;auto stream=at::cuda::getCurrentCUDAStream();
 capture<false><<<(n+255)/256,256,0,stream>>>(x.data_ptr<float>(),v.data_ptr<float>(),C.data_ptr<float>(),s.data_ptr<float>(),vol.data_ptr<float>(),mass.data_ptr<float>(),sel.data_ptr<int>(),ids.data_ptr<int64_t>(),keys.data_ptr<int64_t>(),out.data_ptr<float>(),nodes.data_ptr<int>(),n,g,float(dx),float(inv),float(damping),float(dt),1);
 C10_CUDA_KERNEL_LAUNCH_CHECK();
}
PYBIND11_MODULE(TORCH_EXTENSION_NAME,m){m.def("record",&record);}
'''
    return text


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--index',type=int,default=0);a=p.parse_args();a.output.mkdir(exist_ok=False)
    wp,torch,mu,Optimization,ext,device=initialize(a.root)
    text=capture_source(a.root/'optimization/p2g_cuda.cu');digest=hashlib.sha256(text.encode()).hexdigest()
    file=a.output/'capture.cu';file.write_bytes(text.encode())
    from torch.utils.cpp_extension import load
    capture=load(name='p2g_contributions_'+digest[:12],sources=[str(file)],extra_cuda_cflags=['-O3','--fmad=false','-lineinfo'],extra_cflags=['-O3'],verbose=False)
    initial,meta,origin=load_fixture(a.root,a.index);source=a.root/'project/PhysGaussianPrep/runtime/PhysGaussian'
    state,model,arrays=construct(wp,mu,initial,meta)
    op=Optimization(source,'C0',extension=ext);op.sorted_order(state,model)
    x,v,C,s,vol,m,sel,gm,gv=op.tensors
    with torch.cuda.stream(op.external):
        contributions=torch.zeros((meta['dim']*27,4),device='cuda',dtype=torch.float32)
        nodes=torch.full((meta['dim']*27,),-1,device='cuda',dtype=torch.int32)
        capture.record(x,v,C,s,vol,m,sel,op.order,op.sorted_keys,contributions,nodes,
            model.dx,model.inv_dx,model.rpic_damping,meta['dt'],model.n_grid)
    wp.synchronize();op.check();c=contributions.cpu().numpy();ids=nodes.cpu().numpy()
    valid=ids>=0
    summed=np.zeros((model.n_grid**3,4),dtype=np.float64)
    np.add.at(summed,ids[valid],c[valid].astype(np.float64))
    report=dict(status='RUNNING',device=device,origin=origin,contribution_source_sha256=digest,rows=[],
        scope='fixed-order FP64 sum of actual FP32 GPU contributions; neither a full FP64 physics run nor physical truth',
        contribution_rows=int(valid.sum()),formal_acceptance=False)
    write_json(a.output/'result.json',report)
    del arrays,state,model,op,contributions,nodes
    for spec in candidate_specs():
        for repeat in range(3):
            state,model,arrays=construct(wp,mu,initial,meta)
            scatter(wp,torch,mu,Optimization,ext,source,state,model,meta['dt'],spec);wp.synchronize()
            row=dict(candidate=spec['name'],repeat=repeat,
                grid_vs_contribution_sum=grid_diagnosis(state.grid_m.numpy(),state.grid_v_in.numpy(),summed[:,0],summed[:,1:]))
            report['rows'].append(row);print('ORACLE',spec['name'],repeat,row['grid_vs_contribution_sum']['velocity_fp64_quotient']['rmse'],flush=True)
            del state,model,arrays
        write_json(a.output/'result.json',report)
    report['status']='COMPLETED_CONTRIBUTION_SUM_DIAGNOSIS';write_json(a.output/'result.json',report)


if __name__=='__main__':main()
