"""STEP 5 PPA, same backend boundary and frozen sources, no prior-result reuse."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess,json,hashlib,os,time,re
H=Path(__file__).resolve().parent;R=H/'RTL结果';Q=H/'quartus';Q.mkdir(exist_ok=True)
def digest():return {str(p.relative_to(H)):hashlib.sha256(p.read_bytes()).hexdigest() for d in ['rtl','vendor'] for p in (H/d).glob('*') if p.is_file()}
def run(job):
 name,top,mode,lines=job;D=Q/name;D.mkdir(exist_ok=True)
 qsf='''set_global_assignment -name FAMILY "Cyclone IV E"
set_global_assignment -name DEVICE EP4CE115F29C7
set_global_assignment -name NUM_PARALLEL_PROCESSORS 2
set_global_assignment -name SEED 1
set_global_assignment -name OPTIMIZATION_MODE BALANCED
set_global_assignment -name SDC_FILE core.sdc
set_global_assignment -name PROJECT_OUTPUT_DIRECTORY output
'''+f'set_global_assignment -name TOP_LEVEL_ENTITY {top}\n'
 if top=='cache_backend':qsf+=f'set_parameter -name MODE {mode}\nset_parameter -name LINES {lines}\n'
 for d in ['rtl','vendor']:
  for p in (H/d).glob('*.v'):qsf+=f'set_global_assignment -name VERILOG_FILE ../../{d}/{p.name}\n'
 (D/'virtual.tcl').write_text('''foreach port {rst clear_start start packet_total[*] packet_valid packet_ready packet_node[*] packet_data[*] busy done clear_done fault window_done mem_req_valid mem_req_ready mem_req_write mem_req_addr[*] mem_req_data[*] mem_rsp_valid mem_rsp_ready mem_rsp_data[*]} {
set_instance_assignment -name VIRTUAL_PIN ON -to $port
}
''')
 qsf+='source virtual.tcl\n'
 (D/f'{name}.qsf').write_text(qsf);(D/f'{name}.qpf').write_text(f'PROJECT_REVISION = "{name}"\n')
 (D/'core.sdc').write_text('''create_clock -name core_clk -period 20.000 [get_ports clk]
derive_clock_uncertainty
set_input_delay -clock core_clk -max 2.000 [remove_from_collection [all_inputs] [get_ports {clk rst}]]
set_input_delay -clock core_clk -min 0.000 [remove_from_collection [all_inputs] [get_ports {clk rst}]]
set_output_delay -clock core_clk -max 2.000 [all_outputs]
set_output_delay -clock core_clk -min 0.000 [all_outputs]
set_false_path -from [get_ports rst]
''')
 t=time.time()
 with (R/f'quartus_{name}.log').open('w') as f:r=subprocess.run(['D:/Quartus/quartus/bin64/quartus_sh.exe','--flow','compile',f'T:/quartus/{name}/{name}'],cwd=f'T:/quartus/{name}',stdout=f,stderr=subprocess.STDOUT)
 row=dict(name=name,top=top,returncode=r.returncode,wall_seconds=time.time()-t,source_unchanged=before==digest(),source_sha256=before)
 if r.returncode==0:
  fit=(D/f'output/{name}.fit.summary').read_text();sta=(D/f'output/{name}.sta.rpt').read_text()
  row['fit_summary']=fit
  # Extract every corner's summary, not only a convenient slow corner.
  row['timing_summaries']=re.findall(r'; (?:Slow|Fast)[^\n]*(?:Setup|Hold|Fmax) Summary[^\n]*\n[\s\S]*?(?=\n\s*\n)',sta)
  for field,pat in [('LE',r'Total logic elements\s*:\s*([\d,]+)'),('registers',r'Total registers\s*:\s*([\d,]+)'),('memory_bits',r'Total memory bits\s*:\s*([\d,]+)'),('multipliers_9bit',r'Embedded Multiplier 9-bit elements\s*:\s*([\d,]+)')]:
   m=re.search(pat,fit);row[field]=int(m[1].replace(',','')) if m else None
  row['fmax_MHz']=[float(v) for v in re.findall(r';\s*([\d.]+) MHz\s*;\s*[\d.]+ MHz\s*;\s*core_clk',sta)]
  for kind in ['Setup','Hold']:
   vals=[]
   for block in row['timing_summaries']:
    if f'{kind} Summary' in block:
     vals += [float(v) for v in re.findall(r';\s*core_clk\s*;\s*(-?[\d.]+)',block)]
   row[f'min_{kind.lower()}_ns']=min(vals) if vals else None
 (R/f'PPA_{name}.json').write_text(json.dumps(row,indent=2));print(name,'rc',r.returncode,flush=True);return row
if __name__=='__main__':
 before=digest();(R/'PPA_SOURCE_FREEZE.json').write_text(json.dumps(before,indent=2));assert not Path('T:/').exists()
 subprocess.run(['subst','T:',str(H)],check=True)
 try:
  assert os.path.samefile('T:/run_quartus.py',H/'run_quartus.py')
  jobs=[('baseline','cache_backend',0,64),('A_victim2','cache_backend',1,64),('capacity128','cache_backend',0,128),('B_script','script_backend',0,64)]
  with ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(run,jobs))
  (R/'PPA.json').write_text(json.dumps(dict(device='EP4CE115F29C7',quartus='20.1.0 Lite',clock_MHz=50,seed=1,boundary='packet-to-external-memory backend; no common P2 frontend/DDR controller',runs=rows),indent=2))
 finally:
  if os.path.samefile('T:/run_quartus.py',H/'run_quartus.py'):subprocess.run(['subst','T:','/D'],check=True)
