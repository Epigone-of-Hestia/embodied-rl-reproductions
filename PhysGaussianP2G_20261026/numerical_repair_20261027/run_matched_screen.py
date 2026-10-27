"""Follow up the matched mass/momentum hypothesis against existing C0 controls."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
from gpu_common import write_json
from summarize_short import snapshot,compare,verify_initial


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--controls',type=Path,required=True);p.add_argument('--edges',type=Path,required=True);a=p.parse_args()
    if json.loads(a.edges.read_text())['status']!='PASS_GPU_BRANCH_CHECKS':raise RuntimeError('new branch checks incomplete')
    a.output.mkdir(exist_ok=False);here=Path(__file__).resolve().parent
    cmd=[sys.executable,str(here/'trajectory_entry.py'),'--root',str(a.root),'--output',str(a.output/'matched'),
        '--frames','32','--group','8','--group-mass']
    with (a.output/'matched.log').open('w') as log:
        result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError('matched trajectory failed')
    ref,meta=snapshot(a.controls/'C0_ref');control,_=snapshot(a.controls/'C0_control');candidate,_=snapshot(a.output/'matched')
    verify_initial(a.output/'matched',a.controls/'C0_ref')
    metrics=compare(candidate,ref);baseline=compare(control,ref)
    proof=dict(status='COMPLETED_MATCHED_SHORT_SCREEN',formal_acceptance=False,frames=len(meta['frames']),
        all_saved_initial_fields_identical=True,metrics=metrics,self_control=baseline,
        scope='one matched trajectory vs existing independent C0 controls; no formal gate decision')
    for name in ['particle_stress','particle_C']:
        proof[name+'_descriptive_excess']=metrics[name]['relative_l2']-baseline[name]['relative_l2']
    write_json(a.output/'result.json',proof)
    subprocess.run([sys.executable,str(here/'compare_traces.py'),'--reference',str(a.controls/'C0_ref-phases'),
        '--control',str(a.controls/'C0_control-phases'),'--candidate',str(a.output/'matched-phases'),
        '--output',str(a.output/'phase-comparison.json')],check=True)


if __name__=='__main__':main()
