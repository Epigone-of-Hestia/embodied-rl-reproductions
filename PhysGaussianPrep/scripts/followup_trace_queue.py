"""Optional representative traces only after the scaling queue is complete."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--after',required=True)
    p.add_argument('--run',required=True)
    a=p.parse_args()
    base=ROOT/'runtime/followup_20261015'/a.run
    base.mkdir(exist_ok=False)
    dependency=base.parent/a.after/'controller.json'
    state={'status':'WAITING_SCALING','runs':[],'power_management':'NONE'}
    scripts=['followup_entry.py','followup_scaling.py','followup_profile.py','followup_trace_queue.py']
    state['code_identity']={n:hashlib.sha256((ROOT/'scripts'/n).read_bytes()).hexdigest() for n in scripts}
    def save():
        temp=base/'queue.tmp';temp.write_text(json.dumps(state,indent=2));temp.replace(base/'queue.json')
    save()
    try:
        while True:
            try:prior=json.loads(dependency.read_text())
            except (FileNotFoundError,json.JSONDecodeError):time.sleep(5);continue
            if prior['status'].startswith('FAILED'):raise RuntimeError('Predecessor failed')
            if prior['status'].startswith('COMPLETED'):break
            time.sleep(5)
        cfg=json.loads((ROOT/'runtime/runs/pipeline-formal-cupti-20261015-001/config.json').read_text())
        for label,settings in [('particles25',{'particle_fraction':.25}),('grid64',{'grid':64}),('image1200',{'resolution':1200})]:
            if label in prior.get('failed_scaling_branches',{}):continue
            for name,sha in state['code_identity'].items():
                if hashlib.sha256((ROOT/'scripts'/name).read_bytes()).hexdigest()!=sha:raise RuntimeError('Frozen trace code changed')
            config=dict(cfg,frame_num=6)
            if 'grid' in settings:config['n_grid']=settings['grid']
            config_path=base/(label+'_config.json');config_path.write_text(json.dumps(config,indent=2))
            command=[sys.executable,str(ROOT/'scripts/followup_profile.py'),'--source',str(ROOT/'runtime/PhysGaussian'),
                '--model',str(ROOT/'runtime/assets/ficus_whitebg-trained'),'--config',str(config_path),
                '--output',str(base/label),'--mode','full','--variant','diagnostics-off']
            for key in ['particle_fraction','resolution']:
                if key in settings:command+=['--'+key.replace('_','-'),str(settings[key])]
            state['status']='RUNNING';state['active']=label;save()
            print('START_TRACE',label,flush=True)
            with (base/(label+'.log')).open('wb') as f:
                result=subprocess.run(command,stdout=f,stderr=subprocess.STDOUT)
            state['runs'].append({'label':label,'settings':settings,'returncode':result.returncode});save()
            if result.returncode:raise RuntimeError('Trace failed '+label)
            print('END_TRACE',label,flush=True)
        state['status']='COMPLETED_REVIEW_REQUIRED_NO_SHUTDOWN';state.pop('active',None);save()
    except BaseException as e:
        state['status']='FAILED_STOPPED_NO_SHUTDOWN';state['error']=repr(e);save();raise


if __name__=='__main__':main()
