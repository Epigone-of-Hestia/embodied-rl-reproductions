"""Read-only DVFS observations; never changes clock/power settings."""
from datetime import datetime,timezone
import json
from pathlib import Path
import subprocess
import time

ROOT=Path(__file__).resolve().parents[1]


def main():
    folder=ROOT/'runtime/followup_20261015'
    file=folder/'dvfs_observations.jsonl'
    with file.open('x') as output:
        while True:
            states={}
            for tag,name in [('remaining-1304-v2','controller.json'),('traces-1306-v1','queue.json')]:
                try:states[tag]=json.loads((folder/tag/name).read_text())
                except (FileNotFoundError,json.JSONDecodeError):states[tag]={}
            proc=subprocess.run(['nvidia-smi','--query-gpu=timestamp,pstate,clocks.sm,clocks.mem,utilization.gpu,power.draw,temperature.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True)
            record={'utc':datetime.now(timezone.utc).isoformat(),'states':{tag:{k:state.get(k) for k in ['status','phase','active','active_pid']} for tag,state in states.items()},
                    'returncode':proc.returncode,'observation':proc.stdout.strip(),'stderr':proc.stderr}
            output.write(json.dumps(record)+'\n');output.flush()
            remaining=states['remaining-1304-v2'].get('status','')
            trace=states['traces-1306-v1'].get('status','')
            if remaining.startswith('FAILED') or trace.startswith(('COMPLETED','FAILED')):break
            time.sleep(1)


if __name__=='__main__':main()
