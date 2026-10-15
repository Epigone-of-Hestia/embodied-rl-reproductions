"""Wait for the first two successful stages, then pilot/run micro and scaling.

Waiting is a background controller action, not GPU work. No power operations.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--run',required=True)
    p.add_argument('--overhead',required=True)
    p.add_argument('--quality',required=True)
    a=p.parse_args()
    root=ROOT/'runtime/followup_20261015'
    base=root/a.run
    base.mkdir(exist_ok=False)
    paths=[ROOT/'scripts'/n for n in ['followup_entry.py','followup_queue.py','followup_micro.py','followup_scaling.py','followup_remaining.py','analyze_followup.py']]+[ROOT/'src'/n for n in ['pipeline_transform.py','pipeline_accounting.py']]
    identities={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in paths}
    state={'status':'WAITING_FIRST_TWO_STAGES','code_identity':identities,'runs':[],
           'waiting_for':[a.overhead,a.quality],'pid':os.getpid(),'power_management':'NONE'}
    def save():
        temp=base/'controller.tmp'
        temp.write_text(json.dumps(state,indent=2))
        temp.replace(base/'controller.json')
    def guard():
        for rel,sha in identities.items():
            if hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()!=sha:
                raise RuntimeError('Frozen code changed: '+rel)
    def execute(label,frames,**kw):
        guard()
        config=dict(cfg,frame_num=frames)
        if 'grid' in kw:config['n_grid']=kw['grid']
        path=base/(label+'_config.json');path.write_text(json.dumps(config,indent=2))
        out=base/label
        cmd=[sys.executable,str(ROOT/'scripts/followup_entry.py'),'--source',str(ROOT/'runtime/PhysGaussian'),
             '--model',str(ROOT/'runtime/assets/ficus_whitebg-trained'),'--config',str(path),'--output',str(out),
             '--mode','full','--variant','diagnostics-off']
        for key in ['particle_fraction','resolution','micro_warmup','micro_repeats']:
            if key in kw:cmd+=['--'+key.replace('_','-'),str(kw[key])]
        if kw.get('micro'):cmd+=['--micro']
        state['active']=label;state['status']='RUNNING';save()
        print('START',label,time.strftime('%H:%M:%S'),flush=True)
        t=time.perf_counter();samples=[];done=threading.Event()
        with (base/(label+'.log')).open('wb') as f:
            proc=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT)
            state['active_pid']=proc.pid;save()
            def sample():
                while not done.is_set():
                    s=subprocess.run(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True)
                    samples.append({'t_s':time.perf_counter()-t,'sample':s.stdout.strip(),'rc':s.returncode})
                    done.wait(.2)
            th=threading.Thread(target=sample,daemon=True);th.start()
            rc=proc.wait();elapsed=time.perf_counter()-t;done.set();th.join()
        row={'label':label,'frames':frames,'settings':kw,'returncode':rc,'external_s':elapsed,
             'memory_samples':samples,'memory_sampling':'200ms sleep plus nvidia-smi latency, whole GPU, can miss peaks'}
        state['runs'].append(row);save()
        print('END',label,'rc',rc,'seconds',elapsed,flush=True)
        if rc:raise RuntimeError('Child failed: '+label)
        result=json.loads((out/'result.json').read_text())
        if not result['status'].startswith('COMPLETED'):raise RuntimeError('Incomplete result '+label)
        if kw.get('micro'):
            expected=[0] if frames<65 else ([0,64] if frames<125 else [0,64,124])
            if [r['frame'] for r in result['micro']]!=expected:raise RuntimeError('Micro capture count mismatch')
        return result
    save()
    try:
        while True:
            stages=[]
            for tag in [a.overhead,a.quality]:
                file=root/tag/'queue.json'
                try:
                    stages.append(json.loads(file.read_text())['status'])
                except (FileNotFoundError,json.JSONDecodeError):
                    # First-stage writer is frozen and uses non-atomic writes.
                    # A partially observed JSON is not an experiment failure.
                    stages.append('WAITING_CONSISTENT_STATE_READ')
            if any(s.startswith('FAILED') for s in stages):raise RuntimeError('Prior stage failed '+repr(stages))
            if all(s=='COMPLETED_REVIEW_REQUIRED_NO_SHUTDOWN' for s in stages):break
            time.sleep(5)
        guard()
        cfg=json.loads((ROOT/'runtime/runs/pipeline-formal-cupti-20261015-001/config.json').read_text())
        # Quality is an explicit prerequisite, not merely process exit success.
        analysis=[sys.executable,str(ROOT/'scripts/analyze_followup.py'),'--overhead',str(root/a.overhead),'--quality',str(root/a.quality),'--output',str(base/'first_two_analysis.json')]
        if subprocess.run(analysis).returncode:raise RuntimeError('First two validation failed')
        state['phase']='micro_pilot';save()
        execute('micro_pilot',3,micro=True,micro_warmup=2,micro_repeats=3)
        state['phase']='micro_formal';save()
        for r in range(5):execute('micro_%02d'%r,125,micro=True)
        # No scaling starts before all three early/mid/late captures in all five
        # processes pass restoration, finite, write-set and replay checks.
        configs=[('particles25',{'particle_fraction':.25}),('particles50',{'particle_fraction':.5}),
                 ('baseline',{}),('grid32',{'grid':32}),('grid64',{'grid':64}),
                 ('image400',{'resolution':400}),('image1200',{'resolution':1200})]
        state['phase']='scaling_pilots';save()
        failed=[]
        for label,kw in configs:
            try:execute('pilot_'+label,3,**kw)
            except RuntimeError as e:
                # Preserve failed branch; no dt/precision substitution.
                failed.append(label);state.setdefault('failed_scaling_branches',{})[label]=str(e);save()
        state['phase']='scaling_formal';save()
        for r in range(5):
            for label,kw in (configs if r%2==0 else list(reversed(configs))):
                if label not in failed:execute('%s_%02d'%(label,r),25,**kw)
        state['status']='COMPLETED_REVIEW_REQUIRED_NO_SHUTDOWN' if not failed else 'COMPLETED_WITH_FAILED_SCALING_BRANCHES_NO_SHUTDOWN'
        state.pop('active',None);state.pop('active_pid',None);save()
        return 0
    except BaseException as e:
        state['status']='FAILED_STOPPED_NO_SHUTDOWN';state['error']=repr(e);save()
        raise


if __name__=='__main__':sys.exit(main())
