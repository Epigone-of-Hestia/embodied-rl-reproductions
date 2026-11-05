"""Same GPU, serial full physical steps; no shortened loops or simultaneous GPU timing."""
import hashlib,json,os,shutil,subprocess,time,traceback
from pathlib import Path
N=Path(__file__).resolve().parent;H=N.parent;P='/root/miniconda3/bin/python';intent=N/'QUEUE_INTENT.json';assert not intent.exists();intent.write_text(json.dumps(dict(start=time.time(),jobs=['kernel_rep0','attribution_rep0','baseline_rep1','attribution_rep1'],purpose='Measure full original-algorithm time before choosing acceleration target')))
while not (N/'baseline_rep0/exit_code').exists():time.sleep(5)
assert (N/'baseline_rep0/exit_code').read_text().strip()=='0'
rows=[]
def execute(name,cmd):
 print('START',name,flush=True)
 with (N/(name+'.log')).open('w') as f:r=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,env=dict(os.environ,MPLBACKEND='Agg',OMP_NUM_THREADS='8'),timeout=3600)
 assert r.returncode==0,(name,r.returncode);print('DONE',name,flush=True)
try:
 execute('profiler_smoke',[P,'-u',str(N/'probe_profiler.py')])
 for name,mode in [('kernel_rep0','kernel'),('attribution_rep0','attribution'),('baseline_rep1','wall'),('attribution_rep1','attribution')]:
  out=N/name;out.mkdir(exist_ok=True);shutil.copyfile(H/'results/ring_collide_wall/gaussian_velocity_0.pt',out/'gaussian_velocity_0.pt');receipt=out/'RUN.json'
  if mode=='wall':cmd=[P,'-u',str(H/'overnight_20261105/profile_candidate.py'),'--source',str(H/'official/3D'),'--variant','baseline_time_audit']
  else:cmd=[P,'-u',str(N/'profile_complete.py')]
  cmd+=['--dim','3D','--scene','ring_collide','--phase','advance','--mode',mode,'--dt','.02','--duration','.02','--output',str(out),'--receipt',str(receipt)]
  execute(name,cmd);data=json.loads(receipt.read_text());assert data['status']=='COMPLETE';row=dict(name=name,mode=mode,wall_s=data['wall_s'],receipt_sha256=hashlib.sha256(receipt.read_bytes()).hexdigest());rows.append(row);(N/'QUEUE_STATUS.json').write_text(json.dumps(dict(status='RUNNING',completed=rows),indent=2))
 (N/'QUEUE_STATUS.json').write_text(json.dumps(dict(status='COMPLETE',completed=rows),indent=2));(N/'queue.exit').write_text('0\n')
except BaseException:
 (N/'queue.exit').write_text('1\n');traceback.print_exc();raise
