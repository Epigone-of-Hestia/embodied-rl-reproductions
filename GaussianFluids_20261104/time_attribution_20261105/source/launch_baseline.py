import json,shlex
from pathlib import Path
from rpc import rpc
N=Path(__file__).resolve().parent;H='/root/autodl-tmp/GaussianFluids_audit_20261104';D=H+'/time_attribution_20261105';P='/root/miniconda3/bin/python'
intent=N/'BASELINE0_INTENT.json';assert not intent.exists()
prep=f'mkdir -p {D}/baseline_rep0 && cp {H}/results/ring_collide_wall/gaussian_velocity_0.pt {D}/baseline_rep0/gaussian_velocity_0.pt'
print(rpc('exec',cmd=prep))
cmd=f'{P} -u {H}/overnight_20261105/profile_candidate.py --source {H}/official/3D --variant baseline_time_audit --dim 3D --scene ring_collide --phase advance --mode wall --dt .02 --duration .02 --output {D}/baseline_rep0 --receipt {D}/baseline_rep0/RUN.json'
launch=f'nohup bash -c {shlex.quote(cmd+"; echo $? > "+D+"/baseline_rep0/exit_code")} > {D}/baseline_rep0/run.log 2>&1 < /dev/null & echo $!'
intent.write_text(json.dumps(dict(uuid='849b4f85da-06c8c36f',cmd=cmd,launch=launch),indent=2));out=rpc('exec',cmd=launch);print(out);(N/'BASELINE0_LAUNCH.json').write_text(json.dumps(out,indent=2))
