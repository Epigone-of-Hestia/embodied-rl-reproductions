"""Fork the frozen kernel into a new directory; never patch archived originals."""
import hashlib
from pathlib import Path

FROZEN_SHA = 'ffd5d5a287787d874c8ed9e5b25c584955aaf1d92cf7b6710e62c4862387938c'


def generate(original, destination):
    original, destination = Path(original), Path(destination)
    raw = original.read_bytes()
    if hashlib.sha256(raw).hexdigest() != FROZEN_SHA:
        raise ValueError('frozen CUDA identity mismatch')
    text = raw.decode('utf-8')
    def replace(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise ValueError('unexpected frozen structure: '+old[:60])
        text = text.replace(old, new)
    replace('#include <cuda_runtime.h>', '#include <cuda_runtime.h>\n#include <type_traits>')
    replace('template<bool GROUPED>', 'template<bool GROUPED, int ACC, bool GROUP_MASS>')
    start = text.index('  if(GROUPED){\n   #pragma unroll\n   for(int offset=16;')
    end = text.index('\n }\n}\n\nvoid p2g', start)
    text = text[:start] + '''
  using scalar=typename std::conditional<ACC==1,double,float>::type;
  scalar sums[4]={scalar(a0),scalar(a[0]),scalar(a[1]),scalar(a[2])};
  if(GROUPED){
   if(ACC==2){
    // Neumaier compensated local sum, diagnostic only. Every lane shuffles.
    float values[4]={a0,a[0],a[1],a[2]}, total[4]={0,0,0,0}, correction[4]={0,0,0,0};
    for(int j=0;j<32;j++){
     for(int c=0;c<4;c++){
      float b=__shfl_sync(0xffffffffu,values[c],j);
      if((peers>>j)&1u){float t0=total[c]+b;
       correction[c]+=(fabsf(total[c])>=fabsf(b))?(total[c]-t0)+b:(b-t0)+total[c];total[c]=t0;}
     }
    }
    for(int c=0;c<4;c++)sums[c]=total[c]+correction[c];
   }else{
    #pragma unroll
    for(int offset=16;offset>0;offset>>=1){
     for(int c=0;c<4;c++){
      scalar b=__shfl_down_sync(0xffffffffu,sums[c],offset);
      if(lane+offset<32 && ((peers>>(lane+offset))&1u))sums[c]+=b;
     }
    }
   }
  }
  // Even the FP64 mode converts the local result to FP32 before global atomicAdd.
  // It diagnoses local reduction precision, NOT global FP64 determinism.
  if(valid && !GROUP_MASS){
   const int node=((base[0]+i)*g+base[1]+j)*g+base[2]+k;atomicAdd(gm+node,a0);
  }
  if(leader){
   const int node=((base[0]+i)*g+base[1]+j)*g+base[2]+k;
   if(GROUP_MASS)atomicAdd(gm+node,float(sums[0]));
   for(int c=0;c<3;c++)atomicAdd(gv+3*node+c,float(sums[c+1]));
  }''' + text[end:]
    replace('bool grouped,int64_t group_size){', 'bool grouped,int64_t group_size,int64_t mode,bool group_mass){')
    # Add device/empty input checks absent in the archived test helper.
    replace(' const int n=x.size(0);', ''' TORCH_CHECK(ids.device()==x.device()&&keys.device()==x.device()&&selection.device()==x.device(),"index device mismatch");
 TORCH_CHECK(mode>=0&&mode<=2,"invalid local reduction mode");
 const int n=x.size(0);''')
    start = text.index(' if(grouped)scatter<true>')
    end = text.index('\n C10_CUDA_KERNEL_LAUNCH_CHECK();', start)
    args = 'x.data_ptr<float>(),v.data_ptr<float>(),C.data_ptr<float>(),stress.data_ptr<float>(),vol.data_ptr<float>(),mass.data_ptr<float>(),selection.data_ptr<int>(),ids.data_ptr<int64_t>(),keys.data_ptr<int64_t>(),gm.data_ptr<float>(),gv.data_ptr<float>(),n,g,float(dx),float(inv),float(damping),float(dt),int(group_size)'
    launch = ' if(n==0)return;\n'
    for mode in range(3):
        for gm in [False, True]:
            condition = f'mode=={mode} && group_mass=={str(gm).lower()}'
            launch += f' {"if" if mode==0 and not gm else "else if"}({condition}){{\n'
            for grouped in [True, False]:
                launch += f'  {"if(grouped)" if grouped else "else"} scatter<{str(grouped).lower()},{mode},{str(gm).lower()}><<<(n+255)/256,256,0,stream>>>({args});\n'
            launch += ' }\n'
    text = text[:start] + launch + text[end:]
    if destination.exists() and destination.read_text(encoding='utf-8') != text:
        raise ValueError('refuse overwrite different diagnostic CUDA')
    destination.write_bytes(text.encode('utf-8'))  # Python 3.9-compatible, LF on Windows too
    return hashlib.sha256(destination.read_bytes()).hexdigest()


if __name__ == '__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('original',type=Path);p.add_argument('destination',type=Path)
    a=p.parse_args();print(generate(a.original,a.destination))
