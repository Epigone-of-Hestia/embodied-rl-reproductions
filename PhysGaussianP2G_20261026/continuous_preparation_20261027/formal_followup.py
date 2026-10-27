"""Fresh independent controls + original five-trial gates; no power management."""
from pathlib import Path
import argparse,hashlib,json,subprocess,sys,time
import numpy as np
from gpu_common import write_json
from verify_local import original_protocol
from summarize_short import verify_initial

def metric(a,b):
 a=a.astype('float64');b=b.astype('float64');d=a-b
 return {'max_abs':float(abs(d).max()),'rmse':float(np.sqrt(np.mean(d*d))),
         'relative_l2':float(np.linalg.norm(d.ravel())/max(np.linalg.norm(b.ravel()),1e-12*np.sqrt(b.size)))}

def quality(folder,protocol,variants):
 bootstrap=np.random.default_rng(20261026).integers(0,5,size=(10000,5));result={}
 for variant in variants:
  rows=[];primary=True;values={(f,n):[] for f in protocol['quality']['checkpoints'] for n in ['particle_stress','particle_C']}
  for i in range(5):
   verify_initial(folder/f'quality_{variant}_{i:02}',folder/f'quality_B0_{i:02}')
   verify_initial(folder/f'control_B0_{i:02}',folder/f'quality_B0_{i:02}')
   for frame in protocol['quality']['checkpoints']:
    stem=f'frame_{frame:04}.npz'
    with np.load(folder/f'quality_B0_{i:02}'/stem,allow_pickle=False) as b,np.load(folder/f'quality_{variant}_{i:02}'/stem,allow_pickle=False) as c,np.load(folder/f'control_B0_{i:02}'/stem,allow_pickle=False) as ref:
     row=dict(trial=i,frame_one_based=frame+1,finite=all(np.isfinite(c[n]).all() for n in c.files),mass_identical=bool(np.array_equal(c['particle_mass'],b['particle_mass'])),state={})
     for name,gate in [('particle_x','x'),('particle_v','v'),('particle_F','F'),('particle_F_trial','F')]:
      m=metric(c[name],b[name]);rule=protocol['quality'][gate];m['pass']=m['max_abs']<=rule['max'] and m['rmse']<=rule['rmse'];row['state'][name]=m
     im=metric(c['image'],b['image']);mae=float(np.mean(abs(c['image'].astype('float64')-b['image'])));psnr=1000. if im['rmse']==0 else float(-20*np.log10(im['rmse']))
     row['image']=dict(psnr_db=psnr,mae=mae,**{'pass':psnr>=40 and mae<=.005})
     row['primary_pass']=row['finite'] and row['mass_identical'] and row['image']['pass'] and all(m['pass'] for m in row['state'].values());primary &= row['primary_pass']
     for name in ['particle_stress','particle_C']:
      row['state'][name]=metric(c[name],b[name]);values[(frame,name)].append(metric(c[name],ref[name])['relative_l2']-metric(b[name],ref[name])['relative_l2'])
     rows.append(row)
  gates=[]
  for (frame,name),x in values.items():
   x=np.array(x);upper=float(np.quantile(np.mean(x[bootstrap],axis=1),protocol['quality']['stress_C']['upper_quantile']))
   gates.append(dict(frame_one_based=frame+1,field=name,paired_excess_relative_l2=x.tolist(),mean=float(x.mean()),upper=upper,margin=.001,**{'pass':upper<=.001}))
  result[variant]=dict(primary_pass=bool(primary),stress_C_noninferiority=gates,all_engineering_gates=bool(primary and all(g['pass'] for g in gates)),checkpoint_comparisons=rows)
 return result

def timing(folder,variants):
 out={};bootstrap=np.random.default_rng(20261026).integers(0,5,size=(10000,5))
 for name in ['B0']+variants:
  means=[]
  for i in range(5):
   d=json.loads((folder/f'timing_{name}_{i:02}/result.json').read_text());rows=[r['host_frame_ms'] for r in d['frames'] if not r['warmup']]
   if len(rows)!=20:raise RuntimeError('timing must have exactly 20 measured frames')
   means.append(float(np.mean(rows)))
  out[name]=dict(process_means_ms=means,median_process_mean_ms=float(np.median(means)))
 for name in variants:
  ratios=np.array(out['B0']['process_means_ms'])/out[name]['process_means_ms'];lo,hi=np.quantile(np.median(ratios[bootstrap],axis=1),[.025,.975])
  out[name]['paired_speedup']=dict(ratios=ratios.tolist(),median=float(np.median(ratios)),bootstrap_95=[float(lo),float(hi)],speed_gate=bool(np.median(ratios)>=1.05 and lo>1))
 return out

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--screen',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 screen=json.loads(a.screen.read_text())
 if screen['status']!='COMPLETED_FINITE_CANDIDATE_SCREEN':raise RuntimeError('candidate screen incomplete')
 a.output.mkdir(exist_ok=False);here=Path(__file__).resolve().parent;protocol=original_protocol(a.root/'optimization/campaign.py')
 protocol.update(variants=['B0','DIRECT','MATCHED'],selected=screen['selected'],controls='fresh independent five B0 references, not previous-day calibration',diagnostic_trace=False)
 write_json(a.output/'protocol.json',protocol)
 frozen={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in here.iterdir() if p.is_file() and p.suffix in ['.py','.cu']}
 for pth in [a.root/'optimization/p2g_cuda.cu',a.root/'optimization/p2g_optimization.py']:
  frozen[str(pth)]=hashlib.sha256(pth.read_bytes()).hexdigest()
 write_json(a.output/'code_identity.json',frozen)
 state=dict(status='RUNNING_QUALITY',runs=[],qualified={},active=None);write_json(a.output/'status.json',state)
 def run(label,variant,frames,warmup):
  if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=sha for p,sha in frozen.items()):raise RuntimeError('formal code changed')
  args=['--original'] if variant=='B0' else screen['selected'][variant]
  cmd=[sys.executable,str(here/'trajectory_v2.py'),'--root',str(a.root),'--output',str(a.output/label),'--frames',str(frames),'--warmup',str(warmup),'--trace-steps','']+args
  if label.startswith('timing_'):cmd+=['--moving-camera']
  else:cmd+=['--snapshots','0,5,31,64,95,124']
  state['active']=label;write_json(a.output/'status.json',state);print('START',label,flush=True);t=time.time()
  with (a.output/(label+'.log')).open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
  state['runs'].append(dict(label=label,returncode=r.returncode,wall_seconds=time.time()-t,command=cmd));write_json(a.output/'status.json',state)
  if r.returncode:raise RuntimeError('formal child failed '+label)
  d=json.loads((a.output/label/'result.json').read_text())
  if not d['status'].startswith('COMPLETED') or len(d['frames'])!=frames:raise RuntimeError('formal run incomplete')
 try:
  for i in range(5):
   run(f'control_B0_{i:02}','B0',125,5)
   for variant in (['B0','DIRECT','MATCHED'] if i%2==0 else ['MATCHED','DIRECT','B0']):run(f'quality_{variant}_{i:02}',variant,125,5)
  q=quality(a.output,protocol,['DIRECT','MATCHED']);write_json(a.output/'QUALITY_ANALYSIS.json',dict(quality=q,protocol_sha256=hashlib.sha256((a.output/'protocol.json').read_bytes()).hexdigest()))
  accepted=[v for v in ['DIRECT','MATCHED'] if q[v]['all_engineering_gates']]
  state.update(status='RUNNING_TIMING' if accepted else 'COMPLETED_NO_QUALITY_ACCEPTED_CANDIDATE',quality_accepted=accepted);write_json(a.output/'status.json',state)
  t={}
  if accepted:
   for i in range(5):
    order=['B0']+accepted
    if i%2:order=list(reversed(order))
    for variant in order:run(f'timing_{variant}_{i:02}',variant,25,5)
   t=timing(a.output,accepted)
  qualified={v:bool(q[v]['all_engineering_gates'] and t.get(v,{}).get('paired_speedup',{}).get('speed_gate',False)) for v in ['DIRECT','MATCHED']}
  write_json(a.output/'analysis.json',dict(quality=q,timing=t,qualified=qualified,trials=5,scope='original engineering gates; no physical ground truth claim; rejected quality candidates not timed'))
  state.update(status='COMPLETED_FORMAL_FOLLOWUP',qualified=qualified,active=None)
 except BaseException as e:state.update(status='FAILED_STOPPED',error=repr(e));raise
 finally:write_json(a.output/'status.json',state)

if __name__=='__main__':main()
