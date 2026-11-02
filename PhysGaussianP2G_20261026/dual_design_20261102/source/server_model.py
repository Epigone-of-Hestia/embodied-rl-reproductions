"""STEP 4 ONLY. Executable CPU hardware-performance model; never an RTL run.
Generated P2G contributions remain FP32 and sums remain serial per node.
"""
from pathlib import Path
import json,time,hashlib,collections,platform,subprocess
import numpy as np

H=Path(__file__).resolve().parent;OUT=H/'model_results';OUT.mkdir(exist_ok=True)
F=np.float32
CONFIG=dict(grid_nodes=125000,cache_slots=64,victim_slots=2,read_latency=200,write_latency=200,fpadd_cycles=18,cache_lookup_cycles=2,link_control_cycles=2,model_clock_MHz=50,front_cycles_per_particle=26211,front_add_sub=631,front_mul=769,front_conversions=6,host_bytes_per_cycle=16)

def generate(p):
 n=len(p);g=p[:,:3]*p[:,27,None];base=np.trunc(g-F(.5)).astype(np.int32);fx=g-base.astype(np.float32)
 w=np.stack([F(.5)*((F(1.5)-fx)*(F(1.5)-fx)),F(.75)-(fx-F(1))*(fx-F(1)),F(.5)*((fx-F(.5))*(fx-F(.5)))],axis=2)
 dw=np.stack([fx-F(1.5),F(-2)*(fx-F(1)),fx-F(.5)],axis=2)
 C=p[:,6:15].reshape(n,3,3);r=p[:,29,None,None]
 C=(F(1)-r)*C+(F(.5)*r)*(C-C.transpose(0,2,1));C=np.where(r<F(-.001),F(0),C)
 tau=-(p[:,25,None,None]*p[:,15:24].reshape(n,3,3));vals=np.zeros((n,27,4),dtype=np.float32);nodes=np.zeros((n,27),np.int32)
 for idx in range(27):
  i,j,k=idx//9,(idx//3)%3,idx%3
  nodes[:,idx]=((base[:,0]+i)*50+base[:,1]+j)*50+base[:,2]+k
  weight=(w[:,0,i]*w[:,1,j])*w[:,2,k];mass=weight*p[:,24];vals[:,idx,0]=mass
  dp=(np.array([i,j,k],dtype=np.float32)-fx)*p[:,26,None]
  grad=np.stack([(dw[:,0,i]*w[:,1,j])*w[:,2,k],(w[:,0,i]*dw[:,1,j])*w[:,2,k],(w[:,0,i]*w[:,1,j])*dw[:,2,k]],axis=1)*p[:,27,None]
  for a in range(3):
   cv=(C[:,a,0]*dp[:,0]+C[:,a,1]*dp[:,1])+C[:,a,2]*dp[:,2]
   force=(F(0)+tau[:,a,0]*grad[:,0]);force=force+tau[:,a,1]*grad[:,1];force=force+tau[:,a,2]*grad[:,2]
   vals[:,idx,a+1]=mass*(p[:,3+a]+cv)+p[:,28]*force
 return nodes.reshape(-1),vals.reshape(-1,4)

def reference(nodes,values):
 grid=np.zeros((125000,4),np.float32)
 for n,v in zip(nodes,values):grid[n]=np.add(grid[n],v,dtype=np.float32)
 return grid

def cached(nodes,values,victims):
 memory=np.zeros((125000,4),np.float32);tags=np.full(64,-1,np.int32);data=np.zeros((64,4),np.float32);dirty=np.zeros(64,bool)
 vt=np.full(victims,-1,np.int32);vd=np.zeros((victims,4),np.float32);vdirty=np.zeros(victims,bool);turn=0
 rd=wr=hits=vh=0
 for node,value in zip(nodes,values):
  idx=int(node)%64
  if tags[idx]==node:hits+=1
  else:
   match=np.flatnonzero(vt==node)
   if len(match):
    q=int(match[0]);old=(int(tags[idx]),data[idx].copy(),bool(dirty[idx]));tags[idx]=vt[q];data[idx]=vd[q];dirty[idx]=vdirty[q];vt[q],vd[q],vdirty[q]=old;vh+=1
   else:
    if tags[idx]>=0:
     if victims:
      empty=np.flatnonzero(vt<0);q=int(empty[0]) if len(empty) else turn;turn=(q+1)%victims
      if vt[q]>=0 and vdirty[q]:memory[vt[q]]=vd[q];wr+=1
      vt[q]=tags[idx];vd[q]=data[idx];vdirty[q]=dirty[idx]
     elif dirty[idx]:memory[tags[idx]]=data[idx];wr+=1
    tags[idx]=node;data[idx]=memory[node];dirty[idx]=False;rd+=1
  data[idx]=np.add(data[idx],value,dtype=np.float32);dirty[idx]=True
 for tag,val,d in zip(tags,data,dirty):
  if tag>=0 and d:memory[tag]=val;wr+=1
 for tag,val,d in zip(vt,vd,vdirty):
  if tag>=0 and d:memory[tag]=val;wr+=1
 packets=len(nodes);adds=packets*4
 cycles=adds*CONFIG['fpadd_cycles']+packets*CONFIG['cache_lookup_cycles']+(rd*CONFIG['read_latency']+wr*CONFIG['write_latency'])+(2*(packets-hits) if victims else 0)+vh*2+64+victims
 return memory,dict(read_requests=rd,write_requests=wr,grid_bytes=16*(rd+wr),metadata_bytes=0,fpadd_count=adds,backend_cycles=int(cycles),victim_hits=vh,cache_hits=hits)

def scripted(nodes,values):
 # Actual linked-script construction in original packet order (no reordering sums).
 p=len(nodes);head=np.full(125000,-1,np.int32);tail=np.full(125000,-1,np.int32);nxt=np.full(p,-1,np.int32)
 t=time.perf_counter()
 for i,n in enumerate(nodes):
  if tail[n]<0:head[n]=i
  else:nxt[tail[n]]=i
  tail[n]=i
 build_wall=time.perf_counter()-t
 out=np.zeros((125000,4),np.float32);active=np.flatnonzero(head>=0)
 for n in active:
  i=int(head[n]);last=-1;acc=np.zeros(4,np.float32)
  while i>=0:
   assert i>last;acc=np.add(acc,values[i],dtype=np.float32);last=i;i=int(nxt[i])
  out[n]=acc
 u=len(active)
 # Hardware external-memory ABI: 16B header, 16B delta, 16B link.
 # ingest read-header + write-delta/link/header + patch old-link for non-first.
 reads=p+125000+2*p+u;writes=4*p-u+u
 meta_clear=125000
 metadata_requests=(p+125000)+(p+(p-u)+p)+p
 backend=4*p*CONFIG['fpadd_cycles']+reads*CONFIG['read_latency']+writes*CONFIG['write_latency']+CONFIG['link_control_cycles']*(7*p+125000)+meta_clear*CONFIG['write_latency']
 return out,dict(read_requests=int(reads),write_requests=int(writes),grid_bytes=int(32*u),metadata_bytes=int(metadata_requests*16+meta_clear*16),scratch_data_bytes=int(32*p),fpadd_count=4*p,backend_cycles=int(backend),script_build_wall_seconds=build_wall,active_nodes=int(u))

def main():
 templates=np.array([int(x,16) for x in (H/'inputs/particles.hex').read_text().split()],dtype=np.uint32).view(np.float32).reshape(-1,30)
 testnodes,testvalues=generate(templates)
 golden=[int(x,16) for x in (H/'inputs/packets.hex').read_text().split()]
 assert len(golden)==len(testnodes)
 for n,v,g in zip(testnodes,testvalues,golden):
  assert n==((g>>128)&131071)
  expected=np.array([(g>>(w*32))&0xffffffff for w in range(4)],np.uint32).view(np.float32)
  assert np.array_equal(v,expected),'unchanged P2G formula check failed'
 results=[];rng=np.random.default_rng(20261102)
 for n in [24,2048,16384]:
  for kind in ['dense','clustered','uniform','conflict']:
   p=np.tile(templates,(n//len(templates)+1,1))[:n].copy();p[:,26:28]=1
   if kind=='dense':p[:,:3]=[8.7,10.1,12.3]
   elif kind=='clustered':p[:,:3]=np.clip(rng.normal([20,20,20],1.5,(n,3)),1,47)
   elif kind=='uniform':p[:,:3]=rng.uniform(1,47,(n,3))
   else:p[:,:3]=np.tile([[8.7,10.1,12.3],[8.7,10.1,13.3]],(n//2+1,1))[:n]
   t=time.perf_counter();nodes,values=generate(p);gen_wall=time.perf_counter()-t;ref=reference(nodes,values)
   digest=hashlib.sha256(nodes.tobytes()+values.tobytes()).hexdigest()
   for pair in ['A','B']:
    variants=[('baseline',lambda:cached(nodes,values,0)),(pair,(lambda:cached(nodes,values,2)) if pair=='A' else (lambda:scripted(nodes,values)))]
    for variant,fn in variants:
     t=time.perf_counter();out,counts=fn();wall=time.perf_counter()-t
     assert np.array_equal(out.view(np.uint32),ref.view(np.uint32)),(pair,variant,n,kind)
     common_front=CONFIG['front_cycles_per_particle']*n
     clear=125000*CONFIG['write_latency'];transfer=(104*n+16)//16
     # No unmeasured overlap credited: same sequential common front for all.
     system=common_front+counts['backend_cycles']+clear+transfer
     results.append(dict(pair=pair,variant=variant,particles=n,distribution=kind,packets=len(nodes),seed=20261102,input_sha256=digest,numerical_bitwise_equal=True,wall_seconds=wall,generation_wall_seconds=gen_wall,front_cycles=common_front,clear_cycles=clear,configuration_and_transfer_cycles=transfer,system_cycles=int(system),**counts))
     print(n,kind,pair,variant,'model cycles',system,flush=True)
 metadata=dict(status='PASSED',model_kind='CPU hardware performance/traffic model, not GPU runtime or RTL simulation',config=CONFIG,assumptions=['front 26211 cycles/particle calibrated from previous 24-particle sequential RTL mean, not a new end-to-end timing measurement','backend fixed latency parameters are explicit modeling assumptions, not GPU or DDR measurements','no overlap credited between common P2G front and backend','B metadata construction and accesses included; no free offline inspection'],environment=dict(python=platform.python_version(),platform=platform.platform(),numpy=np.__version__),runs=results,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),coverage='synthetic states only; 24-template contributions checked against frozen P2G; no physical long trajectory')
 (OUT/'RESULTS.json').write_text(json.dumps(metadata,indent=2));print('PASS server model suite',len(results),flush=True)
if __name__=='__main__':main()
