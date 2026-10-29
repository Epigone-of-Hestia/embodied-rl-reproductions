`timescale 1ns/1ps
module tb_stream;
 parameter ACC_LANES=1;
 reg clk=0;always #5 clk=~clk;
 reg rst=1,clear_start=0,src_valid=0;
 reg [144:0] src_data;wire src_ready,fvalid,fready,fempty;wire [144:0] fdata;
 wire idle,fault,clear_done,req_valid,req_ready,req_write,rsp_valid,rsp_ready;
 wire [16:0] req_node;wire [127:0] req_data;reg [127:0] rsp_data;
 wire [63:0] count,writes,wait_cycles,calc_cycles;
 reg [127:0] memory[0:63];reg pending=0;integer delay_left=0,tick=0;
 integer n,t,begin_tick,end_tick,source_stalls=0;reg saw_full=0;
 packet_fifo fifo(.clk(clk),.rst(rst||fault),.in_valid(src_valid),.in_ready(src_ready),.in_data(src_data),.out_valid(fvalid),.out_ready(fready),.out_data(fdata),.empty(fempty));
 grid_accumulator #(.GRID_N(4),.ACC_LANES(ACC_LANES)) dut(.clk(clk),.rst(rst),.clear_start(clear_start),.clear_done(clear_done),
 .packet_valid(fvalid),.packet_ready(fready),.packet_node(fdata[144:128]),.packet_data(fdata[127:0]),.idle(idle),.fault(fault),
 .mem_req_valid(req_valid),.mem_req_ready(req_ready),.mem_req_write(req_write),.mem_req_node(req_node),.mem_req_data(req_data),
 .mem_rsp_valid(rsp_valid),.mem_rsp_ready(rsp_ready),.mem_rsp_data(rsp_data),.packet_count(count),.write_count(writes),.wait_cycles(wait_cycles),.calc_cycles(calc_cycles));
 assign req_ready=!pending && tick%5!=0;assign rsp_valid=pending&&delay_left==0;
 always @(posedge clk)begin
  tick<=tick+1;
  if(rst)begin pending<=0;delay_left<=0;end
  else begin
   if(fifo.count==32)saw_full<=1;
   if(src_valid&&!src_ready)source_stalls<=source_stalls+1;
   if(pending)begin if(delay_left>0)delay_left<=delay_left-1;else if(rsp_ready)pending<=0;end
   if(req_valid&&req_ready)begin
    if(req_node>=64)$fatal(1,"Bad grid address");pending<=1;delay_left<=tick%4;
    if(req_write)begin memory[req_node]<=req_data;rsp_data<=0;end else rsp_data<=memory[req_node];
   end
  end
 end
 task clear;begin
  @(negedge clk);clear_start=1;@(negedge clk);clear_start=0;t=0;
  while(!clear_done)begin @(negedge clk);t=t+1;if(t>10000)$fatal(1,"Clear timeout");end
 end endtask
 task send;input [16:0] node;input [127:0] data;begin
  @(negedge clk);src_valid=1;src_data={node,data};
  @(posedge clk);while(!src_ready)@(posedge clk);
  @(negedge clk);src_valid=0;
 end endtask
 initial begin
  repeat(5)@(negedge clk);rst=0;clear;begin_tick=tick;
  // Maintain valid until acceptance; force FIFO full with 160 back-to-back same-node collisions.
  for(n=0;n<160;n=n+1)begin
   send(n%2,{32'hbe000000,32'h3e800000,(n%2)?32'hbf000000:32'h3f000000,32'h3e000000});
  end
  src_valid=0;t=0;
  while(!(idle&&fempty))begin @(negedge clk);t=t+1;if(t>200000)$fatal(1,"Drain timeout");end
  end_tick=tick;
  if(fault || count!=160 || writes!=160 || !saw_full || source_stalls==0)$fatal(1,"Stream handshake/count failed %0d %0d",count,writes);
  if(memory[0]!=={32'hc1200000,32'h41a00000,32'h42200000,32'h41200000})$fatal(1,"Node0 lost update %h",memory[0]);
  if(memory[1]!=={32'hc1200000,32'h41a00000,32'hc2200000,32'h41200000})$fatal(1,"Node1 lost update %h",memory[1]);
  $display("STREAM lanes=%0d packets=160 cycles=%0d source_stalls=%0d fifo_full=1 wait_cycles=%0d accumulation=%0d",ACC_LANES,end_tick-begin_tick,source_stalls,wait_cycles,calc_cycles);
  // Addition overflow must stop without committing invalid sums; CLEAR must recover the core.
  memory[0]={4{32'h7f7fffff}};send(0,{4{32'h7f7fffff}});t=0;
  while(!fault)begin @(negedge clk);t=t+1;if(t>1000)$fatal(1,"Overflow not flagged");end
  while(!idle)@(negedge clk);
  if(writes!=160)$fatal(1,"Overflow was committed");
  clear;if(fault)$fatal(1,"Fault did not clear");
  send(0,{4{32'h3f800000}});t=0;
  while(!(idle&&fempty))begin @(negedge clk);t=t+1;if(t>1000)$fatal(1,"Recovery timeout");end
  if(fault || writes!=1 || memory[0]!=={4{32'h3f800000}})$fatal(1,"Recovery result wrong");
  $display("PASS STREAM lanes=%0d collision/backpressure/overflow/recovery",ACC_LANES);$finish;
 end
endmodule
