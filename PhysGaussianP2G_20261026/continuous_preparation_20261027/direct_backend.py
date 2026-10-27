"""Direct FP32 scheduling variants: same contribution formula, no local reduction."""
from pathlib import Path
import hashlib
import os
from prepare_cuda import FROZEN_SHA

def source_text(original,kind):
 raw=Path(original).read_bytes()
 if hashlib.sha256(raw).hexdigest()!=FROZEN_SHA:raise ValueError('frozen identity mismatch')
 if kind not in ['unrolled256','loop256','loop128']:raise ValueError('unknown direct backend')
 text=raw.decode()
 if kind.startswith('loop'):
  old=' #pragma unroll\n for(int q=0;q<27;q++)'
  if text.count(old)!=1:raise ValueError('unexpected offset-loop layout')
  text=text.replace(old,' #pragma unroll 1\n for(int q=0;q<27;q++)')
 text=text.replace('bool grouped,int64_t group_size){','bool grouped,int64_t group_size,int64_t mode,bool group_mass){')
 start=text.index(' if(grouped)scatter<true>');end=text.index('\n C10_CUDA_KERNEL_LAUNCH_CHECK();',start)
 direct=text[start:end].split('\n else ',1)[1]
 text=text[:start]+' TORCH_CHECK(!grouped && mode==0 && !group_mass,"direct-only backend");\n if(n==0)return;\n '+direct+text[end:]
 if kind=='loop128':text=text.replace('<<<(n+255)/256,256,0,stream>>>','<<<(n+127)/128,128,0,stream>>>')
 return text

def load_backend(root,kind):
 from torch.utils.cpp_extension import load
 text=source_text(Path(root)/'optimization/p2g_cuda.cu',kind);digest=hashlib.sha256(text.encode()).hexdigest()
 path=Path(__file__).resolve().parent/f'direct_{kind}.cu'
 if path.exists() and path.read_bytes()!=text.encode():raise RuntimeError('changed direct backend')
 path.write_bytes(text.encode())
 ext=load(name='p2g_direct_'+kind+'_'+digest[:12],sources=[str(path)],extra_cuda_cflags=['-O3','--fmad=false','-lineinfo'],extra_cflags=['-O3'],verbose=False)
 return ext,digest
