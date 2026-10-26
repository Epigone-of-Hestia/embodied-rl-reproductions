from pathlib import Path
import json,subprocess,sys,time,hashlib
root=Path(sys.argv[1]);tag=sys.argv[2];project=root/'project/PhysGaussianPrep'
out=root/(tag+'-extra');out.mkdir(exist_ok=False);state={'status':'WAITING_FOLLOWUP','runs':[]}
def save():
    p=out/'status.tmp';p.write_text(json.dumps(state,indent=2));p.replace(out/'status.json')
try:
    save()
    for _ in range(4320):
        p=root/(tag+'-followup')/'status.json';d=json.loads(p.read_text())
        if d['status'].startswith(('COMPLETED','FAILED')):break
        time.sleep(5)
    else:raise TimeoutError('followup wait')
    cfg=json.loads((root/'baseline-fixtures-3080ti-v2/config.json').read_text());cfg['frame_num']=66
    (out/'config.json').write_text(json.dumps(cfg,indent=2))
    for variant in ['G1','G2']:
        state.update(status='RUNNING',active='group_statistics_'+variant);save()
        cmd=[sys.executable,str(root/'optimization/group_statistics.py'),'--root',str(root),'--source',str(project/'runtime/PhysGaussian'),
          '--model',str(project/'runtime/assets/ficus_whitebg-trained'),'--config',str(out/'config.json'),'--output',str(out/variant),
          '--mode','minimal','--variant','diagnostics-off','--optimization',variant,'--group-size','8','--fixed-camera']
        with (out/(variant+'.log')).open('w') as f:r=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT)
        state['runs'].append({'variant':variant,'returncode':r.returncode});save()
        if r.returncode:raise RuntimeError('group observation failed '+variant)
    binaries=[]
    for file in Path('/root/.cache/torch_extensions').glob('**/p2g_grouped_sm86*/*.so'):
        p=subprocess.run(['cuobjdump','--dump-resource-usage',str(file)],capture_output=True,text=True)
        binaries.append({'file':str(file),'sha256':hashlib.sha256(file.read_bytes()).hexdigest(),'returncode':p.returncode,'static_resources':p.stdout,
                        'scope':'compiler resource declaration, not measured occupancy, traffic or accelerator PPA'})
    (out/'static-binary-resources.json').write_text(json.dumps(binaries,indent=2))
    state.update(status='COMPLETED_REVIEW_REQUIRED',active=None);save()
except Exception as e:
    state.update(status='FAILED_NO_POWER_ACTION',error=str(e));save();raise
