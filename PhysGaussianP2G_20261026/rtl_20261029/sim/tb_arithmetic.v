`timescale 1ns/1ps
`include "arithmetic_count.vh"
module tb_arithmetic;
 reg clk=0;always #5 clk=~clk;
 reg rst=1,valid=0;wire ready,zvalid;reg [1:0] op;
 reg [31:0] a,b;wire [31:0] z;reg [127:0] cases[0:`NARITH-1];
 fp_exec dut(.clk(clk),.rst(rst),.req_valid(valid),.req_ready(ready),.req_op(op),.req_a(a),.req_b(b),.rsp_valid(zvalid),.rsp_ready(1'b1),.rsp_data(z));
 integer i,cycles,total,maxcycles;reg [31:0] expected;
 function equal;input [31:0] x,y;begin equal=(x===y)||((x[30:0]==0)&&(y[30:0]==0))||((x[30:23]==255&&x[22:0]!=0)&&(y[30:23]==255&&y[22:0]!=0));end endfunction
 initial begin
  $readmemh("arithmetic.hex",cases);total=0;maxcycles=0;
  repeat(5)@(negedge clk);rst=0;
  for(i=0;i<`NARITH;i=i+1)begin
   @(negedge clk);while(!ready)@(negedge clk);
   op=cases[i][97:96];a=cases[i][95:64];b=cases[i][63:32];expected=cases[i][31:0];valid=1;
   @(negedge clk);valid=0;cycles=0;
   while(!zvalid)begin @(negedge clk);cycles=cycles+1;if(cycles>2000)$fatal(1,"FPU timeout %0d",i);end
   if(!equal(z,expected))$fatal(1,"FPU mismatch case=%0d op=%0d a=%h b=%h got=%h expected=%h",i,op,a,b,z,expected);
   total=total+cycles;if(cycles>maxcycles)maxcycles=cycles;
  end
  $display("PASS FPU cases=%0d wait_cycles_total=%0d max=%0d",`NARITH,total,maxcycles);$finish;
 end
endmodule
