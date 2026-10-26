"""Serialized follow-up after ordinary timing: analysis, H15 replay, CUPTI."""
from pathlib import Path
import json,os,subprocess,sys,time
root=Path(sys.argv[1]).resolve();campaign=sys.argv[2];out=root/(campaign+'-followup');out.mkdir(exist_ok=False)
project=root/'project/PhysGaussianPrep';state={'status':'WAITING_PRIMARY','runs':[]}
def save():
    p=out/'status.tmp';p.write_text(json.dumps(state,indent=2));p.replace(out/'status.json')
def execute(label,args):
    state.update(status='RUNNING',active=label);save()
    with (out/(label+'.log')).open('w') as f:r=subprocess.run([sys.executable]+[str(x) for x in args],stdout=f,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONHASHSEED':'42'})
    state['runs'].append({'label':label,'returncode':r.returncode});save()
    if r.returncode:raise RuntimeError('follow-up failed: '+label)
try:
    save()
    for _ in range(4320):
        p=root/campaign/'status.json';d=json.loads(p.read_text())
        if d['status'].startswith('FAILED'):raise RuntimeError('primary campaign failed')
        if d['status']=='COMPLETED_ANALYSIS_REQUIRED':break
        time.sleep(5)
    else:raise TimeoutError('primary campaign wait expired')
    execute('analysis',[root/'optimization/analyze_campaign.py','--root',root,'--campaign',campaign])
    base=[root/'optimization/validate_frozen.py','--root',root,'--dataset',root/'historical-H15','--group-size','8','--variants','B0,S1,C0,G1,G2']
    execute('H15_cpu_check',base+['--output',out/'H15_cpu_check','--warmup','0','--repeats','1'])
    execute('H15_formal',base+['--output',out/'H15_formal','--warmup','20','--repeats','100','--fast-checks'])
    cfg=json.loads((root/'baseline-fixtures-3080ti-v2/config.json').read_text());cfg['frame_num']=66
    cfgpath=out/'profile-config.json';cfgpath.write_text(json.dumps(cfg,indent=2))
    for variant in ['B0','S1','C0','G1','G2']:
        execute('profile_'+variant,[root/'optimization/profile_entry.py','--root',root,'--source',project/'runtime/PhysGaussian',
          '--model',project/'runtime/assets/ficus_whitebg-trained','--config',cfgpath,'--output',out/('profile_'+variant),
          '--mode','full','--variant','diagnostics-off','--optimization',variant,'--group-size','8','--warmup','5'])
    state.update(status='COMPLETED_REVIEW_REQUIRED',active=None);save()
except Exception as e:
    state.update(status='FAILED_NO_POWER_ACTION',error=str(e));save();raise
