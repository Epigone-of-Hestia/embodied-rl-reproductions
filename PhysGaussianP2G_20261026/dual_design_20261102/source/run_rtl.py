"""STEP 5 hardware functional/cycle verification; independent from STEP 4."""
from pathlib import Path
import json,subprocess,hashlib,struct,time,os
import numpy as np
from concurrent.futures import ThreadPoolExecutor,as_completed
import server_model as m
H=Path(__file__).resolve().parent;S=H/'sim';S.mkdir(exist_ok=True);R=H/'RTL结果';R.mkdir(exist_ok=True)
PYTHON_FP=lambda x:struct.unpack('<f',struct.pack('<f',float(x)))[0]

BENCH=r'''`timescale 1ns/1ps
module tb;
localparam MODE=@MODE@, P=@P@, LAT=@LAT@, GAP=@GAP@, G=125000, LIMIT=262144+2*P+4;
reg clk=0;always #5 clk=~clk;
reg rst=1,clear_start=0,start=0,packet_valid=0;wire packet_ready,busy,done,clear_done,fault;
reg[16:0] packet_node=0;reg[127:0] packet_data=0;wire mv,mready,mwrite,sready;wire[31:0] ma;wire[127:0] md;
reg[127:0] sd,mem[0:LIMIT-1],gold[0:G-1];reg[144:0] packets[0:(P>0?P:1)-1];
reg pending=0,held=0;reg[160:0] saved;integer delay_left=0,tick=0,i,j,round,reads=0,writes=0,cc,bc,finish_tick,clear_cycles,backend_cycles,idx;
integer last[0:G-1];reg measure=0;
wire sv=pending&&delay_left==0;assign mready=!pending&&tick%7!=0;
generate if(MODE==2)begin:bb
script_backend dut(.clk(clk),.rst(rst),.clear_start(clear_start),.start(start),.packet_total(32'd@P@),.packet_valid(packet_valid),.packet_ready(packet_ready),.packet_node(packet_node),.packet_data(packet_data),.busy(busy),.done(done),.clear_done(clear_done),.fault(fault),.mem_req_valid(mv),.mem_req_ready(mready),.mem_req_write(mwrite),.mem_req_addr(ma),.mem_req_data(md),.mem_rsp_valid(sv),.mem_rsp_ready(sready),.mem_rsp_data(sd));
end else begin:aa
cache_backend #(.MODE(MODE==1?1:0),.LINES(MODE==3?128:64)) dut(.clk(clk),.rst(rst),.clear_start(clear_start),.start(start),.packet_total(32'd@P@),.packet_valid(packet_valid),.packet_ready(packet_ready),.packet_node(packet_node),.packet_data(packet_data),.busy(busy),.done(done),.clear_done(clear_done),.fault(fault),.mem_req_valid(mv),.mem_req_ready(mready),.mem_req_write(mwrite),.mem_req_addr(ma),.mem_req_data(md),.mem_rsp_valid(sv),.mem_rsp_ready(sready),.mem_rsp_data(sd));
end endgenerate
always @(posedge clk)begin
 tick<=tick+1;
 if(!rst)begin
  if(fault)$fatal(1,"unexpected fault");
  if(held&&(!mv||saved!=={mwrite,ma,md}))$fatal(1,"unstable memory request");
  held<=mv&&!mready;saved<={mwrite,ma,md};
  if(pending)begin if(delay_left>0)delay_left<=delay_left-1;else if(sready)pending<=0;end
  if(mv&&mready)begin
   if(ma>=LIMIT)$fatal(1,"address overflow %d",ma);
   pending<=1;delay_left<=LAT+tick%5;
   if(mwrite)begin mem[ma]<=md;sd<=0;if(measure)writes<=writes+1;end
   else begin
    sd<=mem[ma];if(measure)reads<=reads+1;
    if(MODE==2&&ma>=262144&&ma%2==0)begin
     idx=(ma-262144)/2;
     if(idx>=P)$fatal(1,"packet reference overflow");
     if(idx<=last[packets[idx][144:128]])$fatal(1,"same-node order changed");
     last[packets[idx][144:128]]<=idx;
    end
   end
  end
 end
end
initial begin
 for(i=0;i<LIMIT;i=i+1)mem[i]=128'hcafecafecafecafecafecafecafecafe;
 $readmemh("@GOLD@",gold);if(P>0)$readmemh("@PACKETS@",packets);
 repeat(4)@(negedge clk);rst=0;
 // Second run after clear exercises stale header/cache invalidation and reuse.
 for(round=0;round<2;round=round+1)begin
  for(i=0;i<G;i=i+1)last[i]=-1;
  reads=0;writes=0;measure=0;
  @(negedge clk);clear_start=1;cc=tick;@(negedge clk);clear_start=0;
  while(!clear_done)@(negedge clk);clear_cycles=tick-cc;
  if(pending)$fatal(1,"clear before write acknowledgement");
  for(i=0;i<G;i=i+1)if(mem[i]!==0)$fatal(1,"grid not cleared");
  if(MODE==2)for(i=0;i<G;i=i+1)if(mem[131072+i]!==0)$fatal(1,"header not cleared");
  @(negedge clk);start=1;measure=1;bc=tick;@(negedge clk);start=0;
  for(i=0;i<P;i=i+1)begin
   repeat(GAP)@(negedge clk);packet_node=packets[i][144:128];packet_data=packets[i][127:0];packet_valid=1;
   while(!packet_ready)@(negedge clk);
   @(negedge clk);packet_valid=0;
  end
  while(!done)@(negedge clk);backend_cycles=tick-bc;measure=0;
  if(pending)$fatal(1,"done before final write acknowledgement");
  for(j=0;j<G;j=j+1)if(mem[j]!==gold[j])$fatal(1,"grid mismatch node %d actual %h golden %h",j,mem[j],gold[j]);
  if(mem[125000]!==128'hcafecafecafecafecafecafecafecafe)$fatal(1,"out-of-grid store");
  $display("PASS mode=%0d packets=%0d latency=%0d gap=%0d round=%0d clear=%0d backend=%0d reads=%0d writes=%0d",MODE,P,LAT,GAP,round,clear_cycles,backend_cycles,reads,writes);
  @(negedge clk);
 end
 $finish;
end
initial begin #2000000000;$fatal(1,"timeout");end
endmodule
'''

def vectors():
 t=np.array([int(x,16) for x in (H/'inputs/particles.hex').read_text().split()],np.uint32).view(np.float32).reshape(-1,30)
 cases={};rng=np.random.default_rng(20261102)
 for name,n in [('frozen',24),('dense',48),('alias',48),('uniform_tail',23),('empty',0),('micro_alias',16)]:
  if name=='micro_alias':
   nodes=np.array([0,64,0,64,128,0,64,128,124999,0,64,128,0,64,128,124999]);values=np.tile(np.array([1,-2,3,4],np.float32),(n,1))
  else:
   p=np.tile(t,(n//24+1,1))[:n].copy()
   if name=='dense':p[:,:3]=[8.7,10.1,12.3];p[:,26:28]=1
   if name=='alias':p[:,:3]=np.tile([[8.7,10.1,12.3],[24.7,10.1,12.3]],(n//2+1,1))[:n];p[:,26:28]=1
   if name=='uniform_tail':p[:,:3]=rng.uniform(1,47,(n,3));p[:,26:28]=1
   nodes,values=m.generate(p)
  packed=[];g={}
  for node,v in zip(nodes,values):
   node=int(node);packed.append((node<<128)|int.from_bytes(v.tobytes(),'little'))
   acc=g.setdefault(node,[0.,0.,0.,0.])
   for k in range(4):acc[k]=PYTHON_FP(acc[k]+float(v[k]))
  (S/f'{name}_packets.hex').write_text('\n'.join(f'{x:037x}' for x in packed)+'\n')
  with (S/f'{name}_grid.hex').open('w') as f:
   for i in range(125000):f.write(struct.pack('<4f',*g.get(i,[0.,0.,0.,0.]))[::-1].hex()+'\n')
  cases[name]=len(nodes)
 return cases

def main():
 cases=vectors();rows=[];sources=list((H/'rtl').glob('*.v'))+list((H/'vendor').glob('*.v'))
 sha={str(p.relative_to(H)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
 # Each A and B baseline is separately simulated; 128-slot capacity control also run.
 jobs=[(name,mode,lat,gap) for name in cases for mode in [0,1,2,3] for lat,gap in [(0,0),(17,3)]]
 if (R/'SIM_RESULTS.json').exists():
  prev=json.loads((R/'SIM_RESULTS.json').read_text());assert prev['source_sha256']==sha;rows=prev['runs']
 completed={(x['case'],x['mode'],x['latency'],x['gap']) for x in rows}
 def one(job):
  name,mode,lat,gap=job
  key=f'{name}_{mode}_{lat}_{gap}';bench=BENCH
  for a,b in dict(MODE=mode,P=cases[name],LAT=lat,GAP=gap,GOLD=(S/f'{name}_grid.hex').as_posix(),PACKETS=(S/f'{name}_packets.hex').as_posix()).items():bench=bench.replace('@'+a+'@',str(b))
  (S/f'tb_{key}.v').write_text(bench)
  run=S/f'{key}.vvp';subprocess.run(['D:/iverilog/bin/iverilog.exe','-g2012','-s','tb','-o',str(run),str(S/f'tb_{key}.v'),*map(str,sources)],check=True,capture_output=True)
  t=time.time();r=subprocess.run(['D:/iverilog/bin/vvp.exe',str(run)],capture_output=True,text=True,errors='replace',timeout=240)
  (R/f'{key}.log').write_text(r.stdout+r.stderr)
  assert r.returncode==0,(key,r.stdout,r.stderr)
  row=dict(case=name,mode=mode,latency=lat,gap=gap,wall_seconds=time.time()-t,output=r.stdout)
  print(key,r.stdout.strip().splitlines()[-1],flush=True);return row
 with ThreadPoolExecutor(max_workers=2) as pool:
  for future in as_completed([pool.submit(one,job) for job in jobs if job not in completed]):
   rows.append(future.result());(R/'SIM_RESULTS.json').write_text(json.dumps(dict(status='RUNNING',source_sha256=sha,runs=rows),indent=2))
 assert sha=={str(p.relative_to(H)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
 (R/'SIM_RESULTS.json').write_text(json.dumps(dict(status='PASSED',source_sha256=sha,runs=rows),indent=2))
if __name__=='__main__':
 actual=H;assert not Path('V:/').exists()
 subprocess.run(['subst','V:',str(actual)],check=True)
 try:
  assert os.path.samefile('V:/server_model.py',actual/'server_model.py')
  H=Path('V:/');S=H/'sim';R=H/'RTL结果';main()
 finally:
  if os.path.samefile('V:/server_model.py',actual/'server_model.py'):subprocess.run(['subst','V:','/D'],check=True)
