"""Sequential short diagnosis, no power operations and no formal pass claims."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import time
from gpu_common import write_json


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--screen',type=Path,required=True);a=p.parse_args()
    d=json.loads(a.screen.read_text())
    if d['status']!='COMPLETED_DIAGNOSTIC_NOT_FORMAL_PASS':raise RuntimeError('phase screen prerequisite incomplete')
    a.output.mkdir(exist_ok=False);here=Path(__file__).resolve().parent
    status=dict(status='RUNNING',runs=[],formal_acceptance=False);write_json(a.output/'status.json',status)
    def run(label,args):
        cmd=[sys.executable,str(here/'trajectory_entry.py'),'--root',str(a.root),'--output',str(a.output/label),'--frames','32']+args
        with (a.output/(label+'.log')).open('w') as log:
            result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
        status['runs'].append(dict(label=label,returncode=result.returncode,command=cmd));write_json(a.output/'status.json',status)
        if result.returncode:raise RuntimeError('trajectory failed '+label)
    try:
        run('C0_ref',['--direct']);run('C0_control',['--direct']);run('G8_current',[])
        # Include small-group and precision candidates for screening, not a formal selection.
        run('G2_group',['--group','2']);run('G8_fp64',['--accumulation','fp64'])
        for label in ['G8_current','G2_group','G8_fp64']:
            cmd=[sys.executable,str(here/'compare_traces.py'),'--reference',str(a.output/'C0_ref-phases'),
                '--control',str(a.output/'C0_control-phases'),'--candidate',str(a.output/(label+'-phases')),
                '--output',str(a.output/(label+'-comparison.json'))]
            subprocess.run(cmd,check=True)
        status['status']='COMPLETED_SHORT_DIAGNOSIS_NOT_FORMAL_PASS'
        write_json(a.output/'status.json',status)
        subprocess.run([sys.executable,str(here/'summarize_short.py'),str(a.output)],check=True)
    except BaseException as exc:
        status.update(status='FAILED_STOPPED_NO_POWER_ACTION',error=repr(exc));raise
    finally:write_json(a.output/'status.json',status)


if __name__=='__main__':main()
