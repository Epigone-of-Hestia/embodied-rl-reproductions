"""Exclusive diagnostic after the ordinary scaling and trace jobs exit."""
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]


def main():
    root=ROOT/'runtime/followup_20261015'
    base=root/'grid64-diagnostic-v1';base.mkdir(exist_ok=False)
    state={'status':'WAITING_REPRESENTATIVE_TRACES','power_management':'NONE'}
    def save():
        file=base/'queue.tmp';file.write_text(json.dumps(state,indent=2));file.replace(base/'queue.json')
    save()
    try:
        while True:
            try:prior=json.loads((root/'traces-1306-v1/queue.json').read_text())
            except (FileNotFoundError,json.JSONDecodeError):time.sleep(2);continue
            if prior['status'].startswith('FAILED'):raise RuntimeError('Predecessor trace failed')
            if prior['status'].startswith('COMPLETED'):break
            time.sleep(2)
        cfg=json.loads((root/'remaining-1304-v2/pilot_grid64_config.json').read_text())
        if cfg['n_grid']!=64 or cfg['substep_dt']!=.0001 or cfg['frame_dt']!=.04 or cfg['frame_num']!=3:
            raise RuntimeError('Failed pilot configuration changed')
        file=base/'config.json';file.write_text(json.dumps(cfg,indent=2))
        cmd=[sys.executable,str(ROOT/'scripts/diagnose_grid64.py'),'--source',str(ROOT/'runtime/PhysGaussian'),
             '--model',str(ROOT/'runtime/assets/ficus_whitebg-trained'),'--config',str(file),'--output',str(base/'guarded'),
             '--mode','full','--variant','diagnostics-off']
        state['status']='RUNNING_GUARDED_DIAGNOSTIC';save()
        with (base/'diagnostic.log').open('wb') as log:
            result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
        state['returncode']=result.returncode
        state['status']='COMPLETED_DIAGNOSTIC_REVIEW_NO_SHUTDOWN' if result.returncode==0 else 'FAILED_DIAGNOSTIC_NO_SHUTDOWN'
        save()
    except BaseException as e:
        state['status']='FAILED_DIAGNOSTIC_NO_SHUTDOWN';state['error']=repr(e);save();raise


if __name__=='__main__':main()
