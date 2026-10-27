"""Finite prospective candidate screen; formal runs use new independent repetitions."""
from pathlib import Path
import argparse,json,subprocess,sys,statistics
from gpu_common import write_json
from summarize_short import snapshot,compare,verify_initial

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--benchmark',type=Path,required=True);p.add_argument('--controls',type=Path,required=True);a=p.parse_args()
 b=json.loads(a.benchmark.read_text())
 if b['status']!='COMPLETED_ISOLATED_SCHEDULING_SCREEN':raise RuntimeError('scheduling screen incomplete')
 names={'direct_unrolled':'unrolled256','direct_loop256':'loop256','direct_loop128':'loop128'}
 score={name:statistics.median(r['median_ms'] for r in b['rows'] if r['candidate']==name) for name in names}
 winner=min(score,key=score.get)
 candidates=[('M2',['--group','2','--group-mass']),('M4',['--group','4','--group-mass']),('M8',['--group-mass']),('M8_fp64',['--group-mass','--accumulation','fp64']),('M8_comp',['--group-mass','--accumulation','compensated']),('DIRECT',['--direct','--backend',names[winner],'--order','original'])]
 a.output.mkdir(exist_ok=False);here=Path(__file__).resolve().parent
 state=dict(status='RUNNING',runs=[],rows=[],direct_backend=names[winner],selection_basis=score,formal_acceptance=False)
 write_json(a.output/'protocol.json',dict(candidates=candidates,select='minimum descriptive stress excess for grouped branch; minimum 3-input isolated median for direct branch',no_threshold_change=True))
 write_json(a.output/'status.json',state)
 ref,_=snapshot(a.controls/'C0_ref');ctl,_=snapshot(a.controls/'C0_control')
 baseline=compare(ctl,ref)
 try:
  for label,args in candidates:
   state['active']=label;write_json(a.output/'status.json',state)
   cmd=[sys.executable,str(here/'trajectory_v2.py'),'--root',str(a.root),'--output',str(a.output/label),'--frames','32','--trace-steps','']+args
   with (a.output/(label+'.log')).open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
   state['runs'].append(dict(label=label,args=args,returncode=r.returncode));write_json(a.output/'status.json',state)
   if r.returncode:raise RuntimeError('candidate failed '+label)
   verify_initial(a.output/label,a.controls/'C0_ref');value,_=snapshot(a.output/label);m=compare(value,ref)
   row=dict(candidate=label,args=args,metrics=m,stress_excess=m['particle_stress']['relative_l2']-baseline['particle_stress']['relative_l2'],C_excess=m['particle_C']['relative_l2']-baseline['particle_C']['relative_l2'])
   state['rows'].append(row);write_json(a.output/'status.json',state);print('SCREENED',label,row['stress_excess'],row['C_excess'],flush=True)
  grouped=min((r for r in state['rows'] if r['candidate']!='DIRECT'),key=lambda r:r['stress_excess'])
  direct=next(r for r in state['rows'] if r['candidate']=='DIRECT')
  state.update(status='COMPLETED_FINITE_CANDIDATE_SCREEN',active=None,selected={'DIRECT':direct['args'],'MATCHED':grouped['args']},selected_grouped_label=grouped['candidate'])
 except BaseException as e:state.update(status='FAILED',error=repr(e));raise
 finally:write_json(a.output/'status.json',state)

if __name__=='__main__':main()
