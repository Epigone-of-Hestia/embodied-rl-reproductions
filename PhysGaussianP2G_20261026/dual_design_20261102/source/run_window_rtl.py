from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import run_rtl as common
import subprocess,json,hashlib,os,time
H=Path(__file__).resolve().parent;R=H/'RTL结果';S=H/'sim'
def main():
 assert not Path('X:/').exists();subprocess.run(['subst','X:',str(H)],check=True)
 try:
  assert os.path.samefile('X:/run_window_rtl.py',H/'run_window_rtl.py')
  cases={n:len((S/f'{n}_packets.hex').read_text().split()) for n in ['frozen','dense','alias','uniform_tail','empty','micro_alias']}
  sources=[p for d in ['rtl','vendor'] for p in (H/d).glob('*.v')];sha={str(p.relative_to(H)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
  rows=[]
  if (R/'SIM_WINDOW.json').exists():
   previous=json.loads((R/'SIM_WINDOW.json').read_text());assert previous['source_sha256']==sha;rows=previous['runs']
  complete={(r['case'],r['latency'],r['gap']) for r in rows}
  def one(job):
   name,lat,gap=job;key=f'window_{name}_{lat}_{gap}';p=cases[name]
   bench=common.BENCH.replace('script_backend dut','window_script_backend dut')
   bench=bench.replace('idx=(ma-262144)/2;','idx=(ma-262144)/2+bb.dut.window_base;')
   bench=bench.replace('initial begin\n for(i=0;i<LIMIT;', '''integer accepted_in_window=0,pulses=0;
always @(posedge clk)if(!rst)begin
 if(clear_start)begin accepted_in_window<=0;pulses<=0;end
 else begin
  if(bb.dut.window_done)begin
   if(pending)$fatal(1,"window_done before write acknowledgement");
   if(accepted_in_window>54)$fatal(1,"more than two live particle contexts");
   accepted_in_window<=0;pulses<=pulses+1;
  end
  if(packet_valid&&packet_ready)begin
   if(accepted_in_window==54&&!bb.dut.window_done)$fatal(1,"RF would be overwritten before grid commit");
   accepted_in_window<=bb.dut.window_done?1:accepted_in_window+1;
  end
 end
end
initial begin
 for(i=0;i<LIMIT;''')
   bench=bench.replace('if(pending)$fatal(1,"done before final write acknowledgement");','if(pending)$fatal(1,"done before final write acknowledgement"); if(pulses+1 != (P+53)/54 && P>0)$fatal(1,"missing window commit pulse");')
   for a,b in dict(MODE=2,P=p,LAT=lat,GAP=gap,GOLD=f'X:/sim/{name}_grid.hex',PACKETS=f'X:/sim/{name}_packets.hex').items():bench=bench.replace('@'+a+'@',str(b))
   (S/f'tb_{key}.v').write_text(bench)
   src=[str(Path('X:/')/p.relative_to(H)) for p in sources]
   vvp=f'X:/sim/{key}.vvp';subprocess.run(['D:/iverilog/bin/iverilog.exe','-g2012','-s','tb','-o',vvp,f'X:/sim/tb_{key}.v',*src],check=True,capture_output=True)
   t=time.time()
   try:r=subprocess.run(['D:/iverilog/bin/vvp.exe',vvp],capture_output=True,text=True,errors='replace',timeout=600)
   except subprocess.TimeoutExpired as e:
    (R/(key+'.timeout.log')).write_bytes((e.stdout or b'')+(e.stderr or b''));raise
   (R/(key+'.log')).write_text(r.stdout+r.stderr);assert r.returncode==0,(key,r.stdout,r.stderr)
   row=dict(case=name,mode=2,latency=lat,gap=gap,wall_seconds=time.time()-t,output=r.stdout);print(key,'PASS',flush=True);return row
  with ThreadPoolExecutor(max_workers=2) as pool:
   for fut in as_completed([pool.submit(one,(name,lat,gap)) for name in cases for lat,gap in [(0,0),(17,3)] if (name,lat,gap) not in complete]):
    rows.append(fut.result());(R/'SIM_WINDOW.json').write_text(json.dumps(dict(status='RUNNING',source_sha256=sha,runs=rows),indent=2))
  assert sha=={str(p.relative_to(H)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
  (R/'SIM_WINDOW.json').write_text(json.dumps(dict(status='PASSED',source_sha256=sha,runs=rows),indent=2))
 finally:
  if os.path.samefile('X:/run_window_rtl.py',H/'run_window_rtl.py'):subprocess.run(['subst','X:','/D'],check=True)
if __name__=='__main__':main()
