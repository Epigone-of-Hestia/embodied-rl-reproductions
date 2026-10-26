"""Read-only clocks/power observations; no clock or power-limit changes."""
from pathlib import Path
from datetime import datetime,timezone
import json,subprocess,sys,time
root=Path(sys.argv[1]);tag=sys.argv[2]
with (root/'logs'/f'{tag}-clocks.jsonl').open('x') as out:
    for _ in range(14400):
        states={}
        for name in [tag,tag+'-followup']:
            try:states[name]=json.loads((root/name/'status.json').read_text())
            except (OSError,ValueError):states[name]={}
        p=subprocess.run(['nvidia-smi','--query-gpu=pstate,clocks.sm,clocks.mem,utilization.gpu,memory.used,power.draw,temperature.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True)
        row={'utc':datetime.now(timezone.utc).isoformat(),'states':{k:{n:v.get(n) for n in ['status','active']} for k,v in states.items()},'sample':p.stdout.strip(),'returncode':p.returncode}
        out.write(json.dumps(row)+'\n');out.flush()
        final=states[tag+'-followup'].get('status','')
        if final.startswith(('COMPLETED','FAILED')) or states[tag].get('status','').startswith('FAILED'):break
        time.sleep(1)
