"""Frozen, sequential GPU campaign. Stop on failed prerequisite. No power APIs."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,sys,time

def atomic(p,d):
    t=p.with_suffix('.tmp');t.write_text(json.dumps(d,indent=2));t.replace(p)

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--tag',required=True)
    a=p.parse_args();root=a.root;project=root/'project/PhysGaussianPrep';out=root/a.tag;out.mkdir(exist_ok=False)
    variants=['B0','S1','C0','G1','G2'];group=8
    protocol={'group_size':group,'variants':variants,'precision':'FP32; grouped momentum, direct per-particle mass',
      'formal_timing':{'trials':5,'warmup_frames':5,'measured_frames':20,'metric':'completed full frame with PNG and key/sort/merge costs','order':'forward/reverse alternating'},
      'quality':{'trials':5,'frames':125,'checkpoints':[0,5,31,64,95,124],'camera':'fixed',
                 'x':{'max':1e-3,'rmse':1e-4},'v':{'max':1e-2,'rmse':1e-3},'F':{'max':1e-2,'rmse':1e-3},
                 'image':{'psnr_min':40,'mae_max':0.005},'mass':'identical',
                 'stress_C':{'gate':'paired excess relative-L2 against independent B0 repetition control',
                  'excess_margin':0.001,'bootstrap':10000,'seed':20261026,
                  'upper_quantile':1-0.05/12,'scope':'engineering noninferiority; not published physics tolerance; failure/inconclusive is retained'}},
      'performance_gate':{'paired_median_min':1.05,'bootstrap_95_lower_gt':1.0,'bootstrap':10000,'seed':20261026},
      'no_threshold_relaxation_after_results':True}
    atomic(out/'protocol.json',protocol)
    files=[root/'optimization'/n for n in ['p2g_cuda.cu','p2g_optimization.py','campaign.py']]+[project/'scripts/optimization_entry.py']
    identity={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    atomic(out/'code_identity.json',identity)
    state={'status':'WAITING_VALIDATION','runs':[],'protocol_sha256':hashlib.sha256((out/'protocol.json').read_bytes()).hexdigest()}
    def save():atomic(out/'status.json',state)
    def guard():
        if any(hashlib.sha256(Path(n).read_bytes()).hexdigest()!=h for n,h in identity.items()):raise RuntimeError('frozen implementation changed')
    def execute(phase,variant,trial,frames,warmup,fixed=False):
        guard();label=f'{phase}_{variant}_{trial:02}';dest=out/label
        cfg=json.loads((root/'baseline-fixtures-3080ti-v2/config.json').read_text());cfg['frame_num']=frames
        cfgpath=out/(label+'-config.json');cfgpath.write_text(json.dumps(cfg,indent=2))
        command=[sys.executable,str(project/'scripts/optimization_entry.py'),'--source',str(project/'runtime/PhysGaussian'),
          '--model',str(project/'runtime/assets/ficus_whitebg-trained'),'--config',str(cfgpath),'--output',str(dest),
          '--mode','minimal','--variant','diagnostics-off','--optimization',variant,'--group-size',str(group),'--warmup',str(warmup)]
        if fixed:command+=['--fixed-camera','--snapshots','0,5,31,64,95,124']
        state.update(status='RUNNING',active=label);save();print('START',label,flush=True)
        start=time.time()
        with (out/(label+'.log')).open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONHASHSEED':'42'})
        state['runs'].append({'label':label,'variant':variant,'phase':phase,'trial':trial,'returncode':r.returncode,
                              'wall_seconds_not_primary':time.time()-start,'command':command});save()
        if r.returncode:raise RuntimeError('child failed '+label)
        result=json.loads((dest/'result.json').read_text())
        if not result['status'].startswith('COMPLETED') or len(result['frames'])!=frames:raise RuntimeError('incomplete '+label)
    save()
    try:
        for _ in range(720):
            path=root/'validation-v4-all15/result.json'
            if path.exists():
                d=json.loads(path.read_text())
                if d['status']=='FAILED':raise RuntimeError('G1 frozen replay failed; campaign will not run')
                if d['status']=='PASS':break
            time.sleep(5)
        else:raise TimeoutError('waiting for frozen validation')
        # The full CUDA/S1 control validation was completed separately.
        d=json.loads((root/'validation-s1-c0-15/result.json').read_text());assert d['status']=='PASS'
        for v in variants:execute('pilot',v,0,3,1,True)
        for trial in range(5):
            for v in (variants if trial%2==0 else list(reversed(variants))):execute('quality',v,trial,125,5,True)
        # Performance is measured separately, without checkpoint snapshot overhead.
        for trial in range(5):
            for v in (variants if trial%2==0 else list(reversed(variants))):execute('timing',v,trial,25,5)
        state.update(status='COMPLETED_ANALYSIS_REQUIRED',active=None);save()
    except Exception as e:
        state.update(status='FAILED_STOPPED_NO_POWER_ACTION',error=str(e));save();raise

if __name__=='__main__':main()
