#include <torch/extension.h>
#include <ATen/cuda/CUDAContext.h>
#include <c10/cuda/CUDAException.h>
#include <c10/cuda/CUDAGuard.h>
#include <cuda_runtime.h>
#include <type_traits>

// Keys are sorted. A warp is split into contiguous equal-base segments, each <=32.
// Every lane participates in shuffles, including padding and inactive particles.
template<bool GROUPED, int ACC, bool GROUP_MASS>
__global__ void scatter(const float* x,const float* v,const float* C,const float* stress,
 const float* vol,const float* mass,const int* selection,const int64_t* ids,
 const int64_t* keys,float* gm,float* gv,int n,int g,float dx,float inv,float damping,float dt,int group_size) {
 const int t=blockIdx.x*blockDim.x+threadIdx.x, lane=threadIdx.x&31;
 const int p=t<n?int(ids[t]):0;
 bool valid=t<n && selection[p]==0;
 int base[3]={0,0,0};float f[3]={0,0,0},w[3][3],dw[3][3],ce[9],vel[3]={0,0,0};
 float m=0.f,pvol=0.f,s[9];
 #pragma unroll
 for(int a=0;a<3;a++) {
  float z=valid?x[3*p+a]*inv:0.f;base[a]=int(z-0.5f);f[a]=z-float(base[a]);
  float wa=1.5f-f[a],wb=f[a]-1.f,wc=f[a]-0.5f;
  w[a][0]=(wa*wa)*0.5f;w[a][1]=(0.f-wb*wb)+0.75f;w[a][2]=(wc*wc)*0.5f;
  dw[a][0]=f[a]-1.5f;dw[a][1]=-2.f*(f[a]-1.f);dw[a][2]=f[a]-0.5f;
  if(valid)vel[a]=v[3*p+a];
 }
 valid=valid && base[0]>=0&&base[1]>=0&&base[2]>=0&&base[0]+2<g&&base[1]+2<g&&base[2]+2<g;
 if(!GROUPED && !valid)return;
 const int key=valid?(base[0]*g+base[1])*g+base[2]:2147483647;
 unsigned peers=0;
 if(GROUPED){
  // Segment by CURRENT cells. Cached ID order may contain A,B,A; those are
  // separate contiguous segments, never merged using a stale cached key.
  int previous=__shfl_up_sync(0xffffffffu,key,1);
  unsigned heads=__ballot_sync(0xffffffffu,(lane%group_size==0)||previous!=key);
  unsigned lower=0xffffffffu>>(31-lane);
  int segment=__popc(heads&lower);
  peers=__match_any_sync(0xffffffffu,segment);
 }
 const bool leader=valid && (!GROUPED || lane==__ffs(peers)-1);
 if(valid){m=mass[p];pvol=vol[p];}
 #pragma unroll
 for(int r=0;r<3;r++)for(int c=0;c<3;c++){
  float a=valid?C[p*9+r*3+c]:0.f,b=valid?C[p*9+c*3+r]:0.f;
  ce[r*3+c]=(1.f-damping)*a+(damping/2.f)*(a-b);
  if(damping < -0.001f)ce[r*3+c]=0.f;
  s[r*3+c]=valid?(-pvol)*stress[p*9+r*3+c]:0.f;
 }
 #pragma unroll
 for(int q=0;q<27;q++) {
  const int i=q/9,j=(q/3)%3,k=q%3;
  float weight=(w[0][i]*w[1][j])*w[2][k];
  float grad[3]={(dw[0][i]*w[1][j])*w[2][k]*inv,
                (w[0][i]*dw[1][j])*w[2][k]*inv,
                (w[0][i]*w[1][j])*dw[2][k]*inv};
  float dp[3]={(float(i)-f[0])*dx,(float(j)-f[1])*dx,(float(k)-f[2])*dx};
  float a0=valid?weight*m:0.f,a[3];
  #pragma unroll
  for(int r=0;r<3;r++) {
   float affine=(ce[r*3]*dp[0]+ce[r*3+1]*dp[1])+ce[r*3+2]*dp[2];
   float force=(s[r*3]*grad[0]+s[r*3+1]*grad[1])+s[r*3+2]*grad[2];
   a[r]=valid?a0*(vel[r]+affine)+dt*force:0.f;
  }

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
  }
 }
}

void p2g(torch::Tensor x,torch::Tensor v,torch::Tensor C,torch::Tensor stress,
 torch::Tensor vol,torch::Tensor mass,torch::Tensor selection,torch::Tensor ids,
 torch::Tensor keys,torch::Tensor gm,torch::Tensor gv,double dx,double inv,double damping,
 double dt,int64_t g,bool grouped,int64_t group_size,int64_t mode,bool group_mass){
 c10::cuda::CUDAGuard guard(x.device());
 for(auto t:{x,v,C,stress,vol,mass,gm,gv}){
  TORCH_CHECK(t.is_cuda()&&t.is_contiguous()&&t.scalar_type()==torch::kFloat32,"FP32 contiguous CUDA required");
  TORCH_CHECK(t.device()==x.device(),"device mismatch");
 }
 TORCH_CHECK(ids.is_cuda()&&keys.is_cuda()&&ids.is_contiguous()&&keys.is_contiguous(),"sorted indices must be CUDA contiguous");
 TORCH_CHECK(ids.scalar_type()==torch::kInt64&&keys.scalar_type()==torch::kInt64,"int64 indices required");
 TORCH_CHECK(selection.is_cuda()&&selection.is_contiguous()&&selection.scalar_type()==torch::kInt32,"int32 selection required");
 TORCH_CHECK(ids.device()==x.device()&&keys.device()==x.device()&&selection.device()==x.device(),"index device mismatch");
 TORCH_CHECK(mode>=0&&mode<=2,"invalid local reduction mode");
 const int n=x.size(0);TORCH_CHECK(x.numel()==3*n&&v.numel()==3*n&&C.numel()==9*n&&stress.numel()==9*n,"particle shapes");
 TORCH_CHECK(group_size==1||group_size==2||group_size==4||group_size==8||group_size==16||group_size==32,"group size");
 TORCH_CHECK(vol.numel()==n&&mass.numel()==n&&selection.numel()==n&&ids.numel()==n&&keys.numel()==n,"particle scalar shapes");
 TORCH_CHECK(g>2&&g*g*g<2147483647&&gm.numel()==g*g*g&&gv.numel()==3*g*g*g,"grid shapes");
 auto stream=at::cuda::getCurrentCUDAStream();
 if(n==0)return;
 if(mode==0 && group_mass==false){
  if(grouped) scatter<true,0,false><<<(n+255)/256,256,0,stream>>>(x.data_ptr<float>(),v.data_ptr<float>(),C.data_ptr<float>(),stress.data_ptr<float>(),vol.data_ptr<float>(),mass.data_ptr<float>(),selection.data_ptr<int>(),ids.data_ptr<int64_t>(),keys.data_ptr<int64_t>(),gm.data_ptr<float>(),gv.data_ptr<float>(),n,g,float(dx),float(inv),float(damping),float(dt),int(group_size));
  else scatter<false,0,false><<<(n+255)/256,256,0,stream>>>(x.data_ptr<float>(),v.data_ptr<float>(),C.data_ptr<float>(),stress.data_ptr<float>(),vol.data_ptr<float>(),mass.data_ptr<float>(),selection.data_ptr<int>(),ids.data_ptr<int64_t>(),keys.data_ptr<int64_t>(),gm.data_ptr<float>(),gv.data_ptr<float>(),n,g,float(dx),float(inv),float(damping),float(dt),int(group_size));
 }
 else if(mode==0 && group_mass==true){
  if(grouped) scatter<true,0,true><<<(n+255)/256,256,0,stream>>>(x.data_ptr<float>(),v.data_ptr<float>(),C.data_ptr<float>(),stress.data_ptr<float>(),vol.data_ptr<float>(),mass.data_ptr<float>(),selection.data_ptr<int>(),ids.data_ptr<int64_t>(),keys.data_ptr<int64_t>(),gm.data_ptr<float>(),gv.data_ptr<float>(),n,g,float(dx),float(inv),float(damping),float(dt),int(group_size));
  else scatter<false,0,true><<<(n+255)/256,256,0,stream>>>(x.data_ptr<float>(),v.data_ptr<float>(),C.data_ptr<float>(),stress.data_ptr<float>(),vol.data_ptr<float>(),mass.data_ptr<float>(),selection.data_ptr<int>(),ids.data_ptr<int64_t>(),keys.data_ptr<int64_t>(),gm.data_ptr<float>(),gv.data_ptr<float>(),n,g,float(dx),float(inv),float(damping),float(dt),int(group_size));
 }
 else if(mode==1 && group_mass==false){
  if(grouped) scatter<true,1,false><<<(n+255)/256,256,0,stream>>>(x.data_ptr<float>(),v.data_ptr<float>(),C.data_ptr<float>(),stress.data_ptr<float>(),vol.data_ptr<float>(),mass.data_ptr<float>(),selection.data_ptr<int>(),ids.data_ptr<int64_t>(),keys.data_ptr<int64_t>(),gm.data_ptr<float>(),gv.data_ptr<float>(),n,g,float(dx),float(inv),float(damping),float(dt),int(group_size));
  else scatter<false,1,false><<<(n+255)/256,256,0,stream>>>(x.data_ptr<float>(),v.data_ptr<float>(),C.data_ptr<float>(),stress.data_ptr<float>(),vol.data_ptr<float>(),mass.data_ptr<float>(),selection.data_ptr<int>(),ids.data_ptr<int64_t>(),keys.data_ptr<int64_t>(),gm.data_ptr<float>(),gv.data_ptr<float>(),n,g,float(dx),float(inv),float(damping),float(dt),int(group_size));
 }
 else if(mode==1 && group_mass==true){
  if(grouped) scatter<true,1,true><<<(n+255)/256,256,0,stream>>>(x.data_ptr<float>(),v.data_ptr<float>(),C.data_ptr<float>(),stress.data_ptr<float>(),vol.data_ptr<float>(),mass.data_ptr<float>(),selection.data_ptr<int>(),ids.data_ptr<int64_t>(),keys.data_ptr<int64_t>(),gm.data_ptr<float>(),gv.data_ptr<float>(),n,g,float(dx),float(inv),float(damping),float(dt),int(group_size));
  else scatter<false,1,true><<<(n+255)/256,256,0,stream>>>(x.data_ptr<float>(),v.data_ptr<float>(),C.data_ptr<float>(),stress.data_ptr<float>(),vol.data_ptr<float>(),mass.data_ptr<float>(),selection.data_ptr<int>(),ids.data_ptr<int64_t>(),keys.data_ptr<int64_t>(),gm.data_ptr<float>(),gv.data_ptr<float>(),n,g,float(dx),float(inv),float(damping),float(dt),int(group_size));
 }
 else if(mode==2 && group_mass==false){
  if(grouped) scatter<true,2,false><<<(n+255)/256,256,0,stream>>>(x.data_ptr<float>(),v.data_ptr<float>(),C.data_ptr<float>(),stress.data_ptr<float>(),vol.data_ptr<float>(),mass.data_ptr<float>(),selection.data_ptr<int>(),ids.data_ptr<int64_t>(),keys.data_ptr<int64_t>(),gm.data_ptr<float>(),gv.data_ptr<float>(),n,g,float(dx),float(inv),float(damping),float(dt),int(group_size));
  else scatter<false,2,false><<<(n+255)/256,256,0,stream>>>(x.data_ptr<float>(),v.data_ptr<float>(),C.data_ptr<float>(),stress.data_ptr<float>(),vol.data_ptr<float>(),mass.data_ptr<float>(),selection.data_ptr<int>(),ids.data_ptr<int64_t>(),keys.data_ptr<int64_t>(),gm.data_ptr<float>(),gv.data_ptr<float>(),n,g,float(dx),float(inv),float(damping),float(dt),int(group_size));
 }
 else if(mode==2 && group_mass==true){
  if(grouped) scatter<true,2,true><<<(n+255)/256,256,0,stream>>>(x.data_ptr<float>(),v.data_ptr<float>(),C.data_ptr<float>(),stress.data_ptr<float>(),vol.data_ptr<float>(),mass.data_ptr<float>(),selection.data_ptr<int>(),ids.data_ptr<int64_t>(),keys.data_ptr<int64_t>(),gm.data_ptr<float>(),gv.data_ptr<float>(),n,g,float(dx),float(inv),float(damping),float(dt),int(group_size));
  else scatter<false,2,true><<<(n+255)/256,256,0,stream>>>(x.data_ptr<float>(),v.data_ptr<float>(),C.data_ptr<float>(),stress.data_ptr<float>(),vol.data_ptr<float>(),mass.data_ptr<float>(),selection.data_ptr<int>(),ids.data_ptr<int64_t>(),keys.data_ptr<int64_t>(),gm.data_ptr<float>(),gv.data_ptr<float>(),n,g,float(dx),float(inv),float(damping),float(dt),int(group_size));
 }

 C10_CUDA_KERNEL_LAUNCH_CHECK();
}
PYBIND11_MODULE(TORCH_EXTENSION_NAME,m){m.def("p2g",&p2g);}
