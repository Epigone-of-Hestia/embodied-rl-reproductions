// 32 x 145 bits: 17-bit address + four FP32 increments. Ready/valid, simultaneous push/pop.
module packet_fifo(input clk,input rst,
 input in_valid,output in_ready,input [144:0] in_data,
 output out_valid,input out_ready,output [144:0] out_data,output empty);
 reg [144:0] mem[0:31];reg [4:0] rd,wr;reg [5:0] count;
 wire push=in_valid&&in_ready,pop=out_valid&&out_ready;
 assign in_ready=(count<32);assign out_valid=(count!=0);assign empty=(count==0);
 assign out_data=mem[rd];
 always @(posedge clk) begin
  if(rst) begin rd<=0;wr<=0;count<=0;end
  else begin
   if(push)begin mem[wr]<=in_data;wr<=wr+1'b1;end
   if(pop)rd<=rd+1'b1;
   case({push,pop}) 2'b10:count<=count+1'b1;2'b01:count<=count-1'b1;default:count<=count;endcase
  end
 end
endmodule
