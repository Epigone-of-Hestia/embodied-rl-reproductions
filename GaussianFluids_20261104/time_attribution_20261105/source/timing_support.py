"""Diagnostic clocks and actual Taichi CUDA kernel events; never a work-count surrogate."""
import collections,contextlib,math,time
import torch,taichi as ti
from taichi.profiler.kernel_profiler import get_default_kernel_profiler
class TimingLedger:
 def __init__(self,mode):self.mode=mode;self.rows={};self.paths={};self.stack=[];self.kernels={};self.bookkeeping_s=0.;self.kernel_event_count=0
 def sync(self):
  ti.sync()
  if torch.cuda.is_available():torch.cuda.synchronize()
 def collect(self,category):
  p=get_default_kernel_profiler();p._update_records()
  for r in p._traced_records:
   ms=float(r.kernel_time);assert math.isfinite(ms) and ms>=0,(r.name,ms)
   key=(category,r.name);x=self.kernels.setdefault(key,dict(context=category,name=r.name,calls=0,total_ms=0.,min_ms=ms,max_ms=ms))
   x['calls']+=1;x['total_ms']+=ms;x['min_ms']=min(x['min_ms'],ms);x['max_ms']=max(x['max_ms'],ms);self.kernel_event_count+=1
   for field in ['register_per_thread','shared_mem_per_block','grid_size','block_size','active_blocks_per_multiprocessor']:
    if hasattr(r,field):
     val=getattr(r,field)
     if isinstance(val,(int,float,str)):x[field]=val
  ti.profiler.clear_kernel_profiler_info()
 @contextlib.contextmanager
 def scope(self,label):
  self.sync();leaf=label.split('.')[0]=='GSR' and any(label.startswith('GSR.'+n) for n in ['get_losses','advection_rk4','reinitialize_grid','get_all_neighbors'])
  before=0.
  if leaf:
   t=time.perf_counter();self.collect('outside_wrapped_calls');before=time.perf_counter()-t;self.bookkeeping_s+=before
  start=time.perf_counter();frame=[label,start,0.];self.stack.append(frame);path=' > '.join(x[0] for x in self.stack)
  try:yield
  finally:
   self.sync();end=time.perf_counter();self.stack.pop();elapsed=end-start;after=0.
   if leaf:
    t=time.perf_counter();self.collect(path);after=time.perf_counter()-t;self.bookkeeping_s+=after
   if self.stack:self.stack[-1][2]+=elapsed+before+after
   for table,key in [(self.rows,label),(self.paths,path)]:
    x=table.setdefault(key,dict(calls=0,inclusive_s=0.,exclusive_s=0.));x['calls']+=1;x['inclusive_s']+=elapsed;x['exclusive_s']+=elapsed-frame[2]
 def result(self):
  return dict(kernel_records=list(self.kernels.values()),kernel_events=self.kernel_event_count,profiler_bookkeeping_s=self.bookkeeping_s,scope='Taichi events are real GPU times; synchronized diagnostic scopes include CPU/Torch work/wait. Do not add overlapping inclusive times. Derivative+atomics within one kernel are not separately timed.')
