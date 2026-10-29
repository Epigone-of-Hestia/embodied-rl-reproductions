"""Independent scalar FP32 golden P2G, plus FP64 conservation checks and arithmetic cases."""
from pathlib import Path
import json, struct
import numpy as np
ROOT=Path(__file__).resolve().parents[1]; SIM=ROOT/'sim';SIM.mkdir(exist_ok=True)
np.seterr(all='ignore'); rng=np.random.default_rng(20261029)
F=np.float32
def bits(v): return int(np.asarray(v,dtype=np.float32).view(np.uint32))
def fbits(v): return np.array(v,dtype=np.uint32).view(np.float32)[()]
def add(a,b):return F(F(a)+F(b))
def sub(a,b):return F(F(a)-F(b))
def mul(a,b):return F(F(a)*F(b))
def dot3(a,b):return add(add(mul(a[0],b[0]),mul(a[1],b[1])),mul(a[2],b[2]))
def p2g(p,wide=False):
    x=p[:3];v=p[3:6];C=np.array(p[6:15]).reshape(3,3);tau=np.array(p[15:24]).reshape(3,3)
    m,V,h,ih,dt,rpic=p[24:30]
    if wide:
        x=np.array(x,dtype=np.float64);v=np.array(v,dtype=np.float64);C=C.astype(float);tau=tau.astype(float)
        m,V,h,ih,dt,rpic=map(float,(m,V,h,ih,dt,rpic))
        g=x*ih;base=np.trunc(g-.5).astype(int);fx=g-base
        w=np.stack([.5*(1.5-fx)**2,.75-(fx-1)**2,.5*(fx-.5)**2],axis=1)
        dw=np.stack([fx-1.5,-2*(fx-1),fx-.5],axis=1)
        C=np.zeros((3,3)) if rpic<-.001 else (1-rpic)*C+.5*rpic*(C-C.T)
    else:
        g=[mul(z,ih) for z in x];base=[int(sub(z,.5)) for z in g];fx=[sub(g[a],F(base[a])) for a in range(3)]
        w=[[mul(.5,mul(sub(1.5,z),sub(1.5,z))),sub(.75,mul(sub(z,1),sub(z,1))),mul(.5,mul(sub(z,.5),sub(z,.5)))] for z in fx]
        dw=[[sub(z,1.5),mul(-2,sub(z,1)),sub(z,.5)] for z in fx]
        C=np.array([[F(0) if rpic<-.001 else add(mul(sub(1,rpic),C[a,b]),mul(mul(rpic,.5),sub(C[a,b],C[b,a]))) for b in range(3)] for a in range(3)])
    result=[]
    for i in range(3):
      for j in range(3):
       for k in range(3):
        ijk=(i,j,k);node=((int(base[0])+i)*50+int(base[1])+j)*50+int(base[2])+k
        if wide:
            weight=w[0,i]*w[1,j]*w[2,k];r=(np.array(ijk)-fx)*h
            grad=np.array([dw[0,i]*w[1,j]*w[2,k],w[0,i]*dw[1,j]*w[2,k],w[0,i]*w[1,j]*dw[2,k]])*ih
            values=np.r_[weight*m,weight*m*(v+C@r)+dt*((-V*tau)@grad)]
        else:
            weight=mul(mul(w[0][i],w[1][j]),w[2][k]);r=[mul(sub(ijk[a],fx[a]),h) for a in range(3)]
            grad=[mul(mul(mul(dw[0][i],w[1][j]),w[2][k]),ih),mul(mul(mul(w[0][i],dw[1][j]),w[2][k]),ih),mul(mul(mul(w[0][i],w[1][j]),dw[2][k]),ih)]
            mass=mul(weight,m);values=[mass]
            for row in range(3):
                force=dot3([F(-mul(V,t)) for t in tau[row]],grad)
                values.append(add(mul(mass,add(v[row],dot3(C[row],r))),mul(dt,force)))
        result.append((node,list(values)))
    return result
particles=[]
for n in range(24):
    cell=np.array([20.125,21.75,22.5]) if n<16 else rng.uniform(.75,47.25,3)
    if n in (16,17):cell=np.array([.75,.75,.75]) if n==16 else np.array([47.25,47.25,47.25])
    # Deliberately repeated cells, signed momenta and different C/tau, not just integer additions.
    x=np.array(cell/50,dtype=np.float32);v=rng.normal(0,.8,3).astype(np.float32)
    C=rng.normal(0,.2,9).astype(np.float32);tau=rng.normal(0,3,9).astype(np.float32)
    if n==0: v[:]=0;C[:]=0;tau[:]=0
    p=np.r_[x,v,C,tau,F(.1+.01*n),F(1e-5),F(.02),F(50),F(1e-4),F([0,.5,-1][n%3])].astype(np.float32)
    particles.append(p)
packets=[];gold={};wide={}
for p in particles:
    pk=p2g(p);packets+=pk
    for node,val in pk:
        before=gold.get(node,[F(0)]*4);gold[node]=[add(a,b) for a,b in zip(before,val)]
    for node,val in p2g(p,True):wide[node]=np.array(wide.get(node,np.zeros(4)))+val
with (SIM/'particles.hex').open('w') as f:
    for p in particles:
        for v in p:f.write(f'{bits(v):08x}\n')
with (SIM/'packets.hex').open('w') as f:
    for node,vals in packets:f.write(f'{node:08x}'+''.join(f'{bits(v):08x}' for v in vals[::-1])+'\n')
with (SIM/'grid.hex').open('w') as f:
    for node,val in sorted(gold.items()):f.write(f'{node:08x}'+''.join(f'{bits(v):08x}' for v in val[::-1])+'\n')
nodes=sorted(set(gold)|set(wide));a=np.array([gold.get(n,[0]*4) for n in nodes],float);b=np.array([wide.get(n,[0]*4) for n in nodes],float)
total_mass=sum(float(p[24]) for p in particles)
err=float(np.linalg.norm(a-b)/np.linalg.norm(b))
assert err<2e-5
mass_error=abs(float(a[:,0].sum())-total_mass)/total_mass
assert mass_error<2e-6
(SIM/'counts.vh').write_text(f'`define NPART {len(particles)}\n`define NPACK {len(packets)}\n`define NNODES {len(gold)}\n')
info=dict(seed=20261029,particles=len(particles),packets=len(packets),active_grid_nodes=len(gold),grid_nodes=125000,fp32_vs_fp64_relative_l2=err,mass_conservation_relative_error=mass_error,reference='independent scalar formula; per-operation FP32 RNE, no FMA')
(ROOT/'results/reference_checks.json').write_text(json.dumps(info,indent=2))
# Unit-level FP tests including NaN/Inf, +/-zero, cancellation, subnormals and exponents far apart.
edge=[0,0x80000000,1,0x80000001,0x007fffff,0x00800000,0x3f800000,0xbf800000,0x7f7fffff,0xff7fffff,0x7f800000,0xff800000,0x7fc00000,0x3f000000]
cases=[]
for op in (0,1):
    pairs=[(a,b) for a in edge for b in edge]+[(int(a),int(b)) for a,b in rng.integers(0,2**32,size=(5000,2),dtype=np.uint32)]
    for a,b in pairs:
        z=add(fbits(a),fbits(b)) if op==0 else mul(fbits(a),fbits(b))
        cases.append((op,a,b,bits(z)))
for a in rng.uniform(-1e6,1e6,500):
    cases.append((2,bits(a),0,int(F(a))&0xffffffff))
for a in rng.integers(-2**31,2**31,size=500,dtype=np.int64):cases.append((3,int(a)&0xffffffff,0,bits(a)))
(SIM/'arithmetic.hex').write_text(''.join(f'{op:08x}{a:08x}{b:08x}{z:08x}\n' for op,a,b,z in cases))
(SIM/'arithmetic_count.vh').write_text(f'`define NARITH {len(cases)}\n')
print(json.dumps(info));print('ARITHMETIC_CASES',len(cases))
