"""STEP 4 repaired B: two-particle original-order windows, no early RF reuse."""
from pathlib import Path
import numpy as np,json,time,hashlib,platform
import server_model as m
H=Path(__file__).resolve().parent;OUT=H/'window_model_results';OUT.mkdir(exist_ok=True)
def windowed(nodes,values):
 out=np.zeros((125000,4),np.float32);p=len(nodes);u_sum=0;windows=0
 for begin in range(0,p,54):
  end=min(p,begin+54);head={};tail={};nxt=[-1]*(end-begin)
  for offset in range(end-begin):
   node=int(nodes[begin+offset])
   if node in tail:nxt[tail[node]]=offset
   else:head[node]=offset
   tail[node]=offset
  for node,i in head.items():
   last=-1;acc=out[node].copy()
   while i>=0:
    assert i>last;acc=np.add(acc,values[begin+i],dtype=np.float32);last=i;i=nxt[i]
   out[node]=acc
  # all grid commits complete before next pair's prepare context can be reused
  u_sum+=len(head);windows+=1
 reads=3*p+2*u_sum;writes=4*p+u_sum
 backend=4*p*m.CONFIG['fpadd_cycles']+reads*m.CONFIG['read_latency']+writes*m.CONFIG['write_latency']+125000*m.CONFIG['write_latency']+2*(7*p+3*u_sum)
 return out,dict(read_requests=reads,write_requests=writes,grid_bytes=32*u_sum,metadata_bytes=16*(5*p+u_sum+125000),scratch_data_bytes=32*p,scratch_capacity_bytes=32*54,active_node_visits=u_sum,windows=windows,window_packets=54,fpadd_count=4*p,backend_cycles=backend,retained_prepare_min_bytes=2*45*4,full_73word_context_bytes=2*73*4)
def main():
 templates=np.array([int(x,16) for x in (H/'inputs/particles.hex').read_text().split()],np.uint32).view(np.float32).reshape(-1,30)
 rng=np.random.default_rng(20261102);rows=[]
 for n in [24,2048,16384]:
  for kind in ['dense','clustered','uniform','conflict']:
   p=np.tile(templates,(n//len(templates)+1,1))[:n].copy();p[:,26:28]=1
   if kind=='dense':p[:,:3]=[8.7,10.1,12.3]
   elif kind=='clustered':p[:,:3]=np.clip(rng.normal([20,20,20],1.5,(n,3)),1,47)
   elif kind=='uniform':p[:,:3]=rng.uniform(1,47,(n,3))
   else:p[:,:3]=np.tile([[8.7,10.1,12.3],[8.7,10.1,13.3]],(n//2+1,1))[:n]
   nodes,values=m.generate(p);ref=m.reference(nodes,values);digest=hashlib.sha256(nodes.tobytes()+values.tobytes()).hexdigest()
   for variant,fn in [('baseline',lambda:m.cached(nodes,values,0)),('B_window',lambda:windowed(nodes,values))]:
    t=time.perf_counter();out,counts=fn();wall=time.perf_counter()-t
    assert np.array_equal(out.view(np.uint32),ref.view(np.uint32))
    front=m.CONFIG['front_cycles_per_particle']*n;clear=125000*m.CONFIG['write_latency'];transfer=(104*n+16)//16
    rows.append(dict(pair='B_window',variant=variant,particles=n,distribution=kind,packets=len(nodes),seed=20261102,input_sha256=digest,numerical_bitwise_equal=True,wall_seconds=wall,front_cycles=front,clear_cycles=clear,configuration_and_transfer_cycles=transfer,system_cycles=front+counts['backend_cycles']+clear+transfer,**counts));print(n,kind,variant,rows[-1]['system_cycles'],flush=True)
 (OUT/'RESULTS.json').write_text(json.dumps(dict(status='PASSED',model_kind='server CPU performance/traffic model; not RTL/GPU timing',config=m.CONFIG,runs=rows,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),common_source_sha256=hashlib.sha256((H/'server_model.py').read_bytes()).hexdigest(),environment=dict(python=platform.python_version(),numpy=np.__version__),coverage='12 synthetic datasets; no physical trajectory; two-context lifetime serialized windows'),indent=2));print('PASS repaired window B',len(rows),flush=True)
if __name__=='__main__':main()
