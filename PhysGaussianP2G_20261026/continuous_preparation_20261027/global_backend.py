"""Mixed precision diagnostic: FP32 particle contributions, FP64 grid sums."""
from pathlib import Path
import hashlib

EXPECTED='c68d5bcf55850b1d5e600b642a22e6a976bbc4ed15408df2492ebf3cd0aa0315'

def source_text(original):
 raw=Path(original).read_bytes()
 if hashlib.sha256(raw).hexdigest()!=EXPECTED:raise ValueError('diagnostic source identity mismatch')
 text=raw.decode()
 def replace(old,new):
  nonlocal text
  if text.count(old)!=1:raise ValueError('global backend layout changed '+old[:40])
  text=text.replace(old,new)
 replace('const int64_t* keys,float* gm,float* gv,','const int64_t* keys,double* gm,double* gv,')
 replace('for(auto t:{x,v,C,stress,vol,mass,gm,gv})','for(auto t:{x,v,C,stress,vol,mass})')
 replace(' auto stream=at::cuda::getCurrentCUDAStream();',' TORCH_CHECK(gm.is_cuda()&&gv.is_cuda()&&gm.is_contiguous()&&gv.is_contiguous()&&gm.scalar_type()==torch::kFloat64&&gv.scalar_type()==torch::kFloat64,"FP64 grid buffers required");\n auto stream=at::cuda::getCurrentCUDAStream();')
 text=text.replace('gm.data_ptr<float>()','gm.data_ptr<double>()').replace('gv.data_ptr<float>()','gv.data_ptr<double>()')
 text=text.replace('atomicAdd(gm+node,float(sums[0]))','atomicAdd(gm+node,double(sums[0]))').replace('atomicAdd(gv+3*node+c,float(sums[c+1]))','atomicAdd(gv+3*node+c,double(sums[c+1]))')
 replace('PYBIND11_MODULE(TORCH_EXTENSION_NAME,m){m.def("p2g",&p2g);}', '''
__global__ void finalize_kernel(double* md,double* qd,float* mf,float* qf,float* u,int n,float gx,float gy,float gz,float dt,bool ratio64){
 int i=blockIdx.x*blockDim.x+threadIdx.x;if(i>=n)return;
 double m=md[i],q[3]={qd[3*i],qd[3*i+1],qd[3*i+2]};float gravity[3]={gx,gy,gz};
 mf[i]=float(m);
 for(int a=0;a<3;a++){
  qf[3*i+a]=float(q[a]);
  if(ratio64)u[3*i+a]=m>double(1e-15f)?float(q[a]/m+double(dt*gravity[a])):0.f;
  qd[3*i+a]=0.;
 }
 md[i]=0.;
}
void finish(torch::Tensor md,torch::Tensor qd,torch::Tensor mf,torch::Tensor qf,torch::Tensor u,double gx,double gy,double gz,double dt,bool ratio64){
 c10::cuda::CUDAGuard guard(md.device());int n=md.numel();
 TORCH_CHECK(md.scalar_type()==torch::kFloat64&&qd.scalar_type()==torch::kFloat64&&mf.scalar_type()==torch::kFloat32&&qf.scalar_type()==torch::kFloat32&&u.scalar_type()==torch::kFloat32,"finish precision");
 TORCH_CHECK(qd.numel()==3*n&&mf.numel()==n&&qf.numel()==3*n&&u.numel()==3*n,"finish shapes");
 auto stream=at::cuda::getCurrentCUDAStream();
 finalize_kernel<<<(n+255)/256,256,0,stream>>>(md.data_ptr<double>(),qd.data_ptr<double>(),mf.data_ptr<float>(),qf.data_ptr<float>(),u.data_ptr<float>(),n,float(gx),float(gy),float(gz),float(dt),ratio64);
 C10_CUDA_KERNEL_LAUNCH_CHECK();
}
PYBIND11_MODULE(TORCH_EXTENSION_NAME,m){m.def("p2g",&p2g);m.def("finish",&finish);}
''')
 return text

def load_backend(root):
 from torch.utils.cpp_extension import load
 original=Path(root)/'numerical-repair-20261027/prepared-matrix/p2g_diagnostic.cu';text=source_text(original)
 digest=hashlib.sha256(text.encode()).hexdigest();dest=Path(__file__).resolve().parent/'global64.cu'
 if dest.exists() and dest.read_bytes()!=text.encode():raise RuntimeError('global source changed')
 dest.write_bytes(text.encode())
 ext=load(name='p2g_global64_'+digest[:12],sources=[str(dest)],extra_cuda_cflags=['-O3','--fmad=false','-lineinfo'],extra_cflags=['-O3'],verbose=False)
 return ext,digest
