`timescale 1ns/1ps
`include "counts.vh"
module tb_p2g;
 parameter ACC_LANES=1;parameter STALL=0;
 reg clk=0;always #5 clk=~clk;
 reg rst=1,cfg_we=0,start=0,skip=0,clear_start=0;
 reg [4:0] cfg_addr;reg [31:0] cfg_data;
 wire busy,done,clear_done,error;wire [3:0] error_code;
 wire [63:0] particle_cycles,packet_count,write_count,wait_cycles,calc_cycles;
 wire req_valid,req_ready,req_write,rsp_valid,rsp_ready;
 wire [16:0] req_node;wire [127:0] req_data;
 reg [127:0] rsp_data;reg pending=0;integer delay_left=0;
 reg [127:0] memory[0:124999];
 reg [31:0] particles[0:`NPART*30-1];reg [159:0] packets[0:`NPACK-1];
 reg [159:0] golden[0:`NNODES-1];
 integer tick=0,observed_packets=0,commits=0,reads=0,clear_writes=0;
 integer n,k,t,w,grid_checks;reg monitor_packets=1;
 reg [63:0] total_particle_cycles=0,mincycles=64'hffffffffffffffff,maxcycles=0;
 reg held=0;reg [145:0] held_request;
 p2g_top #(.ACC_LANES(ACC_LANES),.ROM_FILE("../rtl/program.hex")) dut(
 .clk(clk),.rst(rst),.cfg_we(cfg_we),.cfg_addr(cfg_addr),.cfg_data(cfg_data),
 .start(start),.skip_particle(skip),.clear_start(clear_start),.busy(busy),.done(done),
 .clear_done(clear_done),.error(error),.error_code(error_code),.particle_cycles(particle_cycles),
 .packet_count(packet_count),.write_count(write_count),.memory_wait_cycles(wait_cycles),.accumulate_cycles(calc_cycles),
 .mem_req_valid(req_valid),.mem_req_ready(req_ready),.mem_req_write(req_write),.mem_req_node(req_node),.mem_req_data(req_data),
 .mem_rsp_valid(rsp_valid),.mem_rsp_ready(rsp_ready),.mem_rsp_data(rsp_data));
 assign req_ready=!pending && (!STALL || tick%5!=0);
 assign rsp_valid=pending && delay_left==0;
 function equal;input [31:0] a,b;begin equal=(a===b)||((a[30:0]==0)&&(b[30:0]==0));end endfunction
 always @(posedge clk)begin
  tick<=tick+1;
  if(rst)begin pending<=0;delay_left<=0;held<=0;end
  else begin
   if(held && (!req_valid || {req_write,req_node,req_data}!==held_request))$fatal(1,"Memory request changed under backpressure");
   held<=req_valid&&!req_ready;held_request<={req_write,req_node,req_data};
   if(pending)begin
    if(delay_left>0)delay_left<=delay_left-1;
    else if(rsp_ready)pending<=0;
   end
   if(req_valid&&req_ready)begin
    if(req_node>=125000)$fatal(1,"Out-of-bounds write/read");
    pending<=1;delay_left<=STALL?(3+tick%7):0;
    if(req_write)begin
     memory[req_node]<=req_data;rsp_data<=0;
     if(dut.accum.state==6)clear_writes<=clear_writes+1;else commits<=commits+1;
    end else begin rsp_data<=memory[req_node];reads<=reads+1;end
   end
   if(monitor_packets && dut.engine.packet_valid&&dut.engine.packet_ready)begin
    if(observed_packets>=`NPACK)$fatal(1,"Extra packet");
    if(dut.engine.packet_node!==packets[observed_packets][144:128])$fatal(1,"Node mismatch packet %0d",observed_packets);
    for(w=0;w<4;w=w+1)begin
     if(!equal(dut.engine.packet_data[w*32+:32],packets[observed_packets][w*32+:32]))
      $fatal(1,"Contribution mismatch packet=%0d component=%0d got=%h ref=%h",observed_packets,w,dut.engine.packet_data[w*32+:32],packets[observed_packets][w*32+:32]);
    end
    observed_packets<=observed_packets+1;
   end
  end
 end
 task configure;input integer index;input [31:0] value;begin
  @(negedge clk);cfg_we=1;cfg_addr=index;cfg_data=value;
  @(negedge clk);cfg_we=0;
 end endtask
 task kick;input integer expected_code;begin
  @(negedge clk);start=1;@(negedge clk);start=0;t=0;
  while(!done)begin @(negedge clk);t=t+1;if(t>300000)$fatal(1,"Particle timeout");end
  if(error_code!==expected_code[3:0] || error!==(expected_code!=0))$fatal(1,"Error status got %0d expected %0d",error_code,expected_code);
  if(busy || pending || !dut.fempty)$fatal(1,"Done before all writes committed");
 end endtask
 initial begin
  $readmemh("particles.hex",particles);$readmemh("packets.hex",packets);$readmemh("grid.hex",golden);
  repeat(5)@(negedge clk);rst=0;
  kick(2); // No particle configuration must not touch memory.
  if(reads || commits)$fatal(1,"Uninitialized start modified memory");
  @(negedge clk);clear_start=1;@(negedge clk);clear_start=0;t=0;
  while(!clear_done)begin @(negedge clk);t=t+1;if(t>2000000)$fatal(1,"Clear timeout");end
  if(clear_writes!=125000)$fatal(1,"Incomplete clear %0d",clear_writes);
  $display("CLEAR lanes=%0d stall=%0d cycles=%0d nodes=%0d",ACC_LANES,STALL,t+1,clear_writes);
  for(n=0;n<`NPART;n=n+1)begin
   for(k=0;k<30;k=k+1)configure(k,particles[n*30+k]);
   kick(0);total_particle_cycles=total_particle_cycles+particle_cycles;
   if(particle_cycles<mincycles)mincycles=particle_cycles;
   if(particle_cycles>maxcycles)maxcycles=particle_cycles;
  end
  if(observed_packets!=`NPACK || packet_count!=`NPACK || write_count!=`NPACK || commits!=`NPACK || reads!=`NPACK)$fatal(1,"Packet or commit count mismatch");
  grid_checks=0;
  for(n=0;n<`NNODES;n=n+1)begin
   for(k=0;k<4;k=k+1)begin
    if(!equal(memory[golden[n][159:128]][k*32+:32],golden[n][k*32+:32]))$fatal(1,"Grid mismatch node=%0d component=%0d",golden[n][159:128],k);
    grid_checks=grid_checks+1;
   end
  end
  for(n=0;n<125000;n=n+1)begin
   t=0;for(k=0;k<`NNODES;k=k+1)if(golden[k][159:128]==n)t=1;
   if(!t && memory[n]!==128'b0)$fatal(1,"Unexpected nonzero node %0d",n);
  end
  // Selected particle: no contribution, and previous grid preserved.
  skip=1;kick(0);skip=0;
  if(packet_count!=`NPACK)$fatal(1,"Skip produced packets");
  configure(0,32'hc0800000);kick(3); // Negative, out-of-grid coordinate.
  configure(0,32'h7fc00000);kick(1); // Non-finite input rejected before emission.
  if(commits!=`NPACK)$fatal(1,"Rejected input changed memory");
  $display("PASS P2G lanes=%0d stall=%0d particles=%0d packets=%0d grid_values=%0d total_cycles=%0d min=%0d max=%0d memory_wait=%0d accumulation=%0d",ACC_LANES,STALL,`NPART,`NPACK,grid_checks,total_particle_cycles,mincycles,maxcycles,wait_cycles,calc_cycles);
  $finish;
 end
 initial begin #200000000;$fatal(1,"Global timeout");end
endmodule
