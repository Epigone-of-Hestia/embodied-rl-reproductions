from pathlib import Path
import json,subprocess,sys,time
root=Path(sys.argv[1]);tag=sys.argv[2];out=root/(tag+'-finish');out.mkdir(exist_ok=False)
state={'status':'WAITING_EXTRA','runs':[]}
def save():
    p=out/'status.tmp';p.write_text(json.dumps(state,indent=2));p.replace(out/'status.json')
try:
    save()
    for _ in range(4320):
        d=json.loads((root/(tag+'-extra')/'status.json').read_text())
        if d['status'].startswith('FAILED'):raise RuntimeError('extra failed; review before final checks')
        if d['status'].startswith('COMPLETED'):break
        time.sleep(5)
    else:raise TimeoutError('extra queue wait')
    for label,args in [('edge_cases',[root/'optimization/validate_edge_cases.py',root,out/'edge_cases']),
                       ('export_evidence',[root/'optimization/export_evidence.py',root,tag])]:
        state.update(status='RUNNING',active=label);save()
        with (out/(label+'.log')).open('w') as f:r=subprocess.run([sys.executable]+list(map(str,args)),stdout=f,stderr=subprocess.STDOUT)
        state['runs'].append({'label':label,'returncode':r.returncode});save()
        if r.returncode:raise RuntimeError('failed '+label)
    state.update(status='COMPLETED_REVIEW_REQUIRED',active=None);save()
except Exception as e:
    state.update(status='FAILED_NO_POWER_ACTION',error=str(e));save();raise
