`timescale 1ns/1ps
module tb_abort;
 reg clk=0;always #5 clk=~clk;reg rst=1,we=0,start=0,clear_start=0;
 reg [4:0] ca;reg [31:0] cd;wire busy,done,clear_done,error;wire [3:0] ec;
 wire qv,qw,qr,sr;wire [16:0] qn;wire [127:0] qd;reg [127:0] sd;
 reg pending=0;reg [127:0] mem[0:63];wire [63:0] wc;
 p2g_top #(.GRID_N(4),.ROM_FILE("../rtl/program.hex")) dut(.clk(clk),.rst(rst),
 .cfg_we(we),.cfg_addr(ca),.cfg_data(cd),.start(start),.skip_particle(1'b0),.clear_start(clear_start),
 .busy(busy),.done(done),.clear_done(clear_done),.error(error),.error_code(ec),.write_count(wc),
 .mem_req_valid(qv),.mem_req_ready(qr),.mem_req_write(qw),.mem_req_node(qn),.mem_req_data(qd),
 .mem_rsp_valid(pending),.mem_rsp_ready(sr),.mem_rsp_data(sd));
 assign qr=!pending;integer i,t;
 always @(posedge clk)begin
  if(rst)pending<=0;
  else begin
   if(pending&&sr)pending<=0;
   if(qv&&qr)begin
    if(qn>=64)$fatal(1,"Address error");pending<=1;
    if(qw)begin mem[qn]<=qd;sd<=0;end else sd<=mem[qn];
   end
  end
 end
 task cfg;input integer a;input [31:0] b;begin @(negedge clk);we=1;ca=a;cd=b;@(negedge clk);we=0;end endtask
 task kick;input integer code;begin
  @(negedge clk);start=1;@(negedge clk);start=0;t=0;
  while(!done)begin @(negedge clk);t=t+1;if(t>300000)$fatal(1,"Abort/recovery timeout");end
  if(ec!=code || busy || pending)$fatal(1,"Wrong drained status %0d",ec);
 end endtask
 initial begin
  for(i=0;i<64;i=i+1)mem[i]={4{32'h7f7fffff}};
  repeat(5)@(negedge clk);rst=0;
  for(i=0;i<30;i=i+1)cfg(i,0);
  cfg(0,32'h3ca3d70a);cfg(1,32'h3ca3d70a);cfg(2,32'h3ca3d70a);
  cfg(24,32'h7e967699);cfg(25,32'h3727c5ac);cfg(26,32'h3ca3d70a);cfg(27,32'h42480000);cfg(28,32'h38d1b717);
  kick(5);if(wc!=0)$fatal(1,"Overflow committed");
  @(negedge clk);clear_start=1;@(negedge clk);clear_start=0;
  while(!clear_done)@(negedge clk);
  cfg(24,32'h3f800000);kick(0);
  if(error || wc!=27)$fatal(1,"Integrated recovery failed");
  $display("PASS ABORT integrated overflow -> drain -> clear -> restart -> 27 commits");$finish;
 end
endmodule
