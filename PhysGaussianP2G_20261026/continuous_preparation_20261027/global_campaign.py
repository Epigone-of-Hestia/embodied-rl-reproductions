"""Finite global-precision diagnosis followed by unchanged five-trial gates."""
from pathlib import Path
import argparse,hashlib,json,subprocess,sys,time
from gpu_common import write_json
from formal_followup import metric,quality,timing
from summarize_short import snapshot,verify_initial
import numpy as np

class WithReference:
 def __init__(self,own,reference):self.own=own;self.reference=reference
 def __truediv__(self,name):
  return (self.reference if name.startswith(('quality_B0_','control_B0_')) else self.own)/name

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 base=a.root/'numerical-repair-20261027/formal-v1'
 if json.loads((base/'status.json').read_text())['status']!='COMPLETED_FORMAL_FOLLOWUP':raise RuntimeError('base formal controls incomplete')
 a.output.mkdir(exist_ok=False);here=Path(__file__).resolve().parent
 cases=[('L32_R64',['--group-mass']),('L64_R64',['--group-mass','--accumulation','fp64']),('L32_R32',['--group-mass','--ratio32'])]
 protocol=json.loads((base/'protocol.json').read_text());protocol.update(variants=['GLOBAL64'],reference_campaign=str(base),precision_scope='FP32 particle contributions; FP64 global mass/momentum; final FP32 state; original 1e-15f cutoff unchanged',short_cases=cases)
 write_json(a.output/'protocol.json',protocol)
 state=dict(status='RUNNING_GLOBAL_PRECISION_SCREEN',runs=[],rows=[],active=None);write_json(a.output/'status.json',state)
 def run(label,args,frames,warmup=0,baseline=False):
  cmd=[sys.executable,str(here/'trajectory_global.py'),'--root',str(a.root),'--output',str(a.output/label),'--frames',str(frames),'--warmup',str(warmup),'--trace-steps','']+args
  if label.startswith('quality_'):cmd+=['--snapshots','0,5,31,64,95,124']
  if label.startswith('timing_'):cmd+=['--moving-camera']
  state['active']=label;write_json(a.output/'status.json',state);print('START',label,flush=True);start=time.time()
  with (a.output/(label+'.log')).open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
  state['runs'].append(dict(label=label,returncode=r.returncode,wall_seconds=time.time()-start,command=cmd));write_json(a.output/'status.json',state)
  if r.returncode:raise RuntimeError('global precision child failed '+label)
  d=json.loads((a.output/label/'result.json').read_text())
  if not d['status'].startswith('COMPLETED') or len(d['frames'])!=frames:raise RuntimeError('incomplete global trajectory')
  route=json.loads((a.output/(label+'-phases')/'diagnostic_identity.json').read_text())['routing_counters']
  expected=frames*d['actual']['substeps'];key='ran_standard_normalization' if '--ratio32' in args or '--original' in args else 'skipped_standard_normalization'
  if route[key]!=expected or sum(route.values())!=expected:raise RuntimeError('actual precision routing did not match requested mode')
 try:
  for label,args in cases:
   run('screen_'+label,args,32)
   verify_initial(a.output/('screen_'+label),base/'quality_B0_00')
   with np.load(a.output/('screen_'+label)/'frame_0031.npz') as c,np.load(base/'quality_B0_00/frame_0031.npz') as b,np.load(base/'control_B0_00/frame_0031.npz') as ref:
    row=dict(candidate=label,args=args,stress_excess=metric(c['particle_stress'],ref['particle_stress'])['relative_l2']-metric(b['particle_stress'],ref['particle_stress'])['relative_l2'],C_excess=metric(c['particle_C'],ref['particle_C'])['relative_l2']-metric(b['particle_C'],ref['particle_C'])['relative_l2'])
   state['rows'].append(row);write_json(a.output/'status.json',state);print('GLOBAL_SCREEN',row,flush=True)
  winner=min(state['rows'],key=lambda r:r['stress_excess']+max(0,r['C_excess']))
  state.update(status='RUNNING_GLOBAL_FORMAL_QUALITY',selected=winner);write_json(a.output/'status.json',state)
  protocol['selected_global']=winner;write_json(a.output/'protocol.json',protocol)
  source_files=[p for p in here.iterdir() if p.is_file() and p.suffix in ['.py','.cu']]
  frozen={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files};write_json(a.output/'code_identity.json',frozen)
  for i in range(5):
   if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h for p,h in frozen.items()):raise RuntimeError('global formal code changed')
   run(f'quality_GLOBAL64_{i:02}',winner['args'],125,5)
  q=quality(WithReference(a.output,base),protocol,['GLOBAL64'])
  write_json(a.output/'QUALITY_ANALYSIS.json',dict(quality=q))
  t={}
  if q['GLOBAL64']['all_engineering_gates']:
   state['status']='RUNNING_GLOBAL_FORMAL_TIMING';write_json(a.output/'status.json',state)
   for i in range(5):
    for name in (['B0','GLOBAL64'] if i%2==0 else ['GLOBAL64','B0']):run(f'timing_{name}_{i:02}',['--original'] if name=='B0' else winner['args'],25,5)
   t=timing(a.output,['GLOBAL64'])
  qualified=bool(q['GLOBAL64']['all_engineering_gates'] and t.get('GLOBAL64',{}).get('paired_speedup',{}).get('speed_gate',False))
  write_json(a.output/'analysis.json',dict(quality=q,timing=t,qualified={'GLOBAL64':qualified},reference_campaign=str(base)))
  state.update(status='COMPLETED_GLOBAL_PRECISION_FOLLOWUP',qualified=qualified,active=None)
 except BaseException as error:state.update(status='FAILED',error=repr(error));raise
 finally:write_json(a.output/'status.json',state)

if __name__=='__main__':main()
