"""Sequential fresh-process queue. No power management or data deletion."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--run', required=True)
    p.add_argument('--stage', choices=['pilot', 'overhead', 'quality', 'micro', 'scaling'], required=True)
    a = p.parse_args()
    base = ROOT / 'runtime' / 'followup_20261015' / a.run
    base.mkdir(parents=True, exist_ok=False)
    cfg = json.loads((ROOT/'runtime/runs/pipeline-formal-cupti-20261015-001/config.json').read_text())
    plan = []
    def add(label, frames, mode='full', variant='original', **kw):
        plan.append(dict(label=label, frames=frames, mode=mode, variant=variant, **kw))
    if a.stage == 'pilot':
        for mode in ['bare', 'minimal', 'full']:
            add(mode, 3, mode)
    elif a.stage == 'overhead':
        for r in range(5):
            for frames in ([25,65,125] if r%2 == 0 else [125,65,25]):
                for mode in (['bare','full'] if r%2 == 0 else ['full','bare']):
                    add('external_%s_%03d_%02d'%(mode,frames,r), frames, mode)
            for mode in (['minimal','full'] if r%2 == 0 else ['full','minimal']):
                add('safe_%s_%02d'%(mode,r),25,mode,'diagnostics-off')
    elif a.stage == 'quality':
        for r in range(5):
            for variant in (['original','diagnostics-off'] if r%2==0 else ['diagnostics-off','original']):
                add('%s_%02d'%(variant,r),125,variant=variant,snapshots='0,5,31,64,95,124')
    elif a.stage == 'micro':
        for r in range(5):
            add('micro_%02d'%r,125,variant='diagnostics-off',micro=True)
    elif a.stage == 'scaling':
        configs = [('particles25',{'particle_fraction':.25}),('particles50',{'particle_fraction':.5}),
                   ('baseline',{}),('grid32',{'grid':32}),('grid64',{'grid':64}),
                   ('image400',{'resolution':400}),('image1200',{'resolution':1200})]
        for label, kw in configs:
            add('pilot_'+label,3,variant='diagnostics-off',**kw)
        for r in range(5):
            for label,kw in (configs if r%2==0 else list(reversed(configs))):
                add('%s_%02d'%(label,r),25,variant='diagnostics-off',**kw)
    identity = {str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in [ROOT/'scripts/followup_entry.py',ROOT/'scripts/followup_queue.py',ROOT/'src/pipeline_transform.py',ROOT/'src/pipeline_accounting.py']}
    state = {'status':'RUNNING','stage':a.stage,'plan':plan,'code_identity':identity,'runs':[], 'started':time.strftime('%Y-%m-%dT%H:%M:%S%z')}
    path = base/'queue.json'
    def save():
        path.write_text(json.dumps(state,indent=2))
    save()
    for spec in plan:
        for rel,sha in identity.items():
            if hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()!=sha:
                raise RuntimeError('Frozen driver changed: '+rel)
        config = dict(cfg,frame_num=spec['frames'])
        if 'grid' in spec:
            config['n_grid']=spec['grid']
        config_path = base/(spec['label']+'_config.json')
        config_path.write_text(json.dumps(config,indent=2))
        output=base/spec['label']
        cmd=[sys.executable,str(ROOT/'scripts/followup_entry.py'),'--source',str(ROOT/'runtime/PhysGaussian'),
             '--model',str(ROOT/'runtime/assets/ficus_whitebg-trained'),'--config',str(config_path),'--output',str(output),
             '--mode',spec['mode'],'--variant',spec['variant']]
        for k in ['snapshots','particle_fraction','resolution']:
            if k in spec:
                cmd.extend(['--'+k.replace('_','-'),str(spec[k])])
        if spec.get('micro'):
            cmd.append('--micro')
        start=time.perf_counter()
        state['active']=spec['label']
        save()
        print('START',spec['label'],time.strftime('%H:%M:%S'),flush=True)
        with (base/(spec['label']+'.log')).open('wb') as log:
            proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT)
            state['active_pid']=proc.pid
            save()
            # Sample whole-GPU memory, explicit 200ms cadence; can miss peaks.
            memory=[]
            done=threading.Event()
            def sample():
                while not done.is_set():
                    s=subprocess.run(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True)
                    memory.append({'t_s':time.perf_counter()-start,'sample':s.stdout.strip(),'returncode':s.returncode})
                    done.wait(.2)
            sampler=threading.Thread(target=sample,daemon=True)
            sampler.start()
            rc=proc.wait()
            external_s=time.perf_counter()-start
            done.set()
            sampler.join()
        row={'spec':spec,'returncode':rc,'external_s':external_s,'memory_samples':memory,
             'memory_sampling':'nvidia-smi; sleep 200ms plus query latency; may miss peaks'}
        state['runs'].append(row)
        print('END',spec['label'],'rc',rc,'seconds',row['external_s'],flush=True)
        save()
        if rc:
            state['status']='FAILED_STOPPED_NO_SHUTDOWN'
            save()
            return 1
    state['status']='COMPLETED_REVIEW_REQUIRED_NO_SHUTDOWN'
    state.pop('active',None)
    state.pop('active_pid',None)
    save()
    return 0


if __name__=='__main__':
    sys.exit(main())
