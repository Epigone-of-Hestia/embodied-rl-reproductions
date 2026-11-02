import run_quartus as q
from pathlib import Path
import subprocess,os,json
q.before=q.digest()
assert not Path('T:/').exists();subprocess.run(['subst','T:',str(q.H)],check=True)
try:
 assert os.path.samefile('T:/run_window_quartus.py',q.H/'run_window_quartus.py')
 row=q.run(('B_window','window_script_backend',0,64));(q.R/'PPA_B_WINDOW.json').write_text(json.dumps(row,indent=2))
finally:
 if os.path.samefile('T:/run_window_quartus.py',q.H/'run_window_quartus.py'):subprocess.run(['subst','T:','/D'],check=True)
