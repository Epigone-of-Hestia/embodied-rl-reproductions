"""Authorized sequential late-window localization; power handled only at final closeout."""
from pathlib import Path
import argparse,json,subprocess,sys,time
from gpu_common import write_json
from summarize_short import snapshot,compare,verify_initial

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 a.output.mkdir(exist_ok=False);here=Path(__file__).resolve().parent
 state=dict(status='RUNNING',runs=[],formal_acceptance=False);write_json(a.output/'status.json',state)
 jobs=[('C0_ref',['--direct','--save-replay']),('C0_control',['--direct']),('G8_current',[]),('G8_matched',['--group-mass'])]
 try:
  for label,args in jobs:
   state['active']=label;write_json(a.output/'status.json',state)
   cmd=[sys.executable,str(here/'trajectory_v2.py'),'--root',str(a.root),'--output',str(a.output/label),'--frames','32','--trace-steps','2400,3200,4800,6400,8000,9600,11200,12400']+args
   start=time.time()
   with (a.output/(label+'.log')).open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
   state['runs'].append(dict(label=label,returncode=r.returncode,wall_seconds=time.time()-start,command=cmd));write_json(a.output/'status.json',state)
   if r.returncode:raise RuntimeError('late run failed '+label)
  ref,_=snapshot(a.output/'C0_ref');control,_=snapshot(a.output/'C0_control');rows=[]
  for label in ['G8_current','G8_matched']:
   verify_initial(a.output/label,a.output/'C0_ref');value,_=snapshot(a.output/label)
   rows.append(dict(candidate=label,metrics=compare(value,ref),self_control=compare(control,ref)))
   subprocess.run([sys.executable,str(here/'compare_traces.py'),'--reference',str(a.output/'C0_ref-phases'),'--control',str(a.output/'C0_control-phases'),'--candidate',str(a.output/(label+'-phases')),'--output',str(a.output/(label+'-comparison.json'))],check=True)
  write_json(a.output/'SUMMARY.json',dict(status='COMPLETED_LATE_DIAGNOSIS',rows=rows,formal_acceptance=False))
  state.update(status='COMPLETED_LATE_DIAGNOSIS',active=None)
 except BaseException as e:state.update(status='FAILED',error=repr(e));raise
 finally:write_json(a.output/'status.json',state)

if __name__=='__main__':main()
