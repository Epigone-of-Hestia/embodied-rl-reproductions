"""Directed protocol/fault regressions, separate from valid-data performance."""
from pathlib import Path
import subprocess,os,json
H=Path(__file__).resolve().parent;R=H/'RTL结果';S=H/'sim'
TB=r'''`timescale 1ns/1ps
module tb;
reg clk=0;always #5 clk=~clk;reg rst=1,cs=0,st=0,pv=0;
reg[16:0] pn=0;reg[127:0] pd={4{32'h3f800000}};
wire pr,busy,done,cd,fault,mv,mw,mr;wire[31:0] ma;wire[127:0] md;
reg[127:0] mem[0:262160],sd;reg pending=0;integer delay=0,tick=0,i;reg injected=0,held=0;reg[160:0] saved;
wire ready=!pending&&tick%5!=0;wire sv=pending&&delay==0;
script_backend #(.GRID_N(4),.MAX_PACKETS(2)) dut(.clk(clk),.rst(rst),.clear_start(cs),.start(st),.packet_total(32'd@TOTAL@),.packet_valid(pv),.packet_ready(pr),.packet_node(pn),.packet_data(pd),.busy(busy),.done(done),.clear_done(cd),.fault(fault),.mem_req_valid(mv),.mem_req_ready(ready),.mem_req_write(mw),.mem_req_addr(ma),.mem_req_data(md),.mem_rsp_valid(sv),.mem_rsp_ready(mr),.mem_rsp_data(sd));
always @(posedge clk)begin
 tick<=tick+1;
 if(!rst)begin
 if(held&&(!mv||saved!=={mw,ma,md}))$fatal(1,"unstable request");held<=mv&&!ready;saved<={mw,ma,md};
 if(pending)begin if(delay>0)delay<=delay-1;else if(mr)pending<=0;end
 if(mv&&ready)begin pending<=1;delay<=3+tick%4;if(ma>262160)$fatal(1,"oob");if(mw)begin mem[ma]<=md;sd<=0;end else sd<=mem[ma];end
 if((@BAD@==3||@BAD@==4)&&dut.state==10&&!injected)begin
  if(@BAD@==3)mem[262145]<=0;else mem[131072]<={63'b0,1'b1,32'd1,32'd2};injected<=1;
 end
 end
end
task packet;input[16:0] node;begin @(negedge clk);pn=node;pv=1;while(!pr)@(negedge clk);@(negedge clk);pv=0;end endtask
initial begin
 for(i=0;i<262161;i=i+1)mem[i]=0;
 repeat(4)@(negedge clk);rst=0;cs=1;@(negedge clk);cs=0;
 while(!cd)@(negedge clk);if(pending)$fatal(1,"early clear");
 @(negedge clk);st=1;@(negedge clk);st=0;
 if(@BAD@!=1)begin packet(@BAD@==2?64:0);if(@BAD@!=2)packet(0);end
 if(@BAD@==0)begin while(!done)@(negedge clk);if(mem[0]!=={4{32'h40000000}})$fatal(1,"sum");if(pending)$fatal(1,"early done");end
 else begin while(!fault)@(negedge clk);repeat(10)@(negedge clk);if(mv||pr||done)$fatal(1,"fault not quiescent");end
 $display("PASS edge=@BAD@ ticks=%d",tick);$finish;
end
initial begin #100000000;$fatal(1,"timeout");end
endmodule
'''
def main():
 assert not Path('W:/').exists();subprocess.run(['subst','W:',str(H)],check=True);rows=[]
 try:
  assert os.path.samefile('W:/run_edge_tests.py',H/'run_edge_tests.py')
  old=H.parent/'P2G扩展验证_20261030/rtl实现_20261030/sim/tb_cache_stress.v'
  stress=old.read_text().replace('node_cache dut','node_cache_victim dut');(S/'tb_victim_stress.v').write_text(stress)
  jobs=[('victim_random','tb_cache_stress','tb_victim_stress.v')]
  for bad in range(5):
   name=f'script_edge_{bad}';(S/(name+'.v')).write_text(TB.replace('@BAD@',str(bad)).replace('@TOTAL@','3' if bad==1 else '2'));jobs.append((name,'tb',name+'.v'))
  sources=[str(Path('W:/')/p.relative_to(H)) for d in ['rtl','vendor'] for p in (H/d).glob('*.v')]
  for name,top,bench in jobs:
   vvp=f'W:/sim/{name}.vvp'
   subprocess.run(['D:/iverilog/bin/iverilog.exe','-g2012','-s',top,'-o',vvp,f'W:/sim/{bench}',*sources],check=True,capture_output=True)
   r=subprocess.run(['D:/iverilog/bin/vvp.exe',vvp],capture_output=True,text=True,errors='replace',timeout=120)
   (R/(name+'.log')).write_text(r.stdout+r.stderr);assert r.returncode==0,(name,r.stdout,r.stderr)
   rows.append(dict(name=name,output=r.stdout));print(name,r.stdout.strip(),flush=True)
  (R/'EDGE_RESULTS.json').write_text(json.dumps(dict(status='PASSED',runs=rows),indent=2))
 finally:
  if os.path.samefile('W:/run_edge_tests.py',H/'run_edge_tests.py'):subprocess.run(['subst','W:','/D'],check=True)
if __name__=='__main__':main()
