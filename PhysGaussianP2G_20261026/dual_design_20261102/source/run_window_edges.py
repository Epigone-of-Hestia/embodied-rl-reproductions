from pathlib import Path
import run_edge_tests as old
import subprocess,os,json
H=Path(__file__).resolve().parent;S=H/'sim';R=H/'RTL结果'
assert not Path('Y:/').exists();subprocess.run(['subst','Y:',str(H)],check=True)
try:
 assert os.path.samefile('Y:/run_window_edges.py',H/'run_window_edges.py');rows=[]
 for bad in range(5):
  name=f'window_edge_{bad}';bench=old.TB.replace('script_backend #','window_script_backend #').replace('@BAD@',str(bad)).replace('@TOTAL@','3' if bad==1 else '2')
  (S/(name+'.v')).write_text(bench);src=[str(Path('Y:/')/p.relative_to(H)) for d in ['rtl','vendor'] for p in (H/d).glob('*.v')]
  vvp=f'Y:/sim/{name}.vvp';subprocess.run(['D:/iverilog/bin/iverilog.exe','-g2012','-s','tb','-o',vvp,f'Y:/sim/{name}.v',*src],check=True,capture_output=True)
  r=subprocess.run(['D:/iverilog/bin/vvp.exe',vvp],capture_output=True,text=True,errors='replace',timeout=120)
  (R/(name+'.log')).write_text(r.stdout+r.stderr);assert r.returncode==0,(name,r.stdout,r.stderr);rows.append(dict(name=name,output=r.stdout));print(name,'PASS',flush=True)
 (R/'EDGE_WINDOW.json').write_text(json.dumps(dict(status='PASSED',runs=rows),indent=2))
finally:
 if os.path.samefile('Y:/run_window_edges.py',H/'run_window_edges.py'):subprocess.run(['subst','Y:','/D'],check=True)
