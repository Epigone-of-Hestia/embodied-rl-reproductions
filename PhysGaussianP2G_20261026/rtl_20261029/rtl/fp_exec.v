// Transaction adapter for MIT dawsonjon/fpu. No real/shortreal in synthesizable RTL.
// op: 0 ADD, 1 MUL, 2 float-to-int (toward zero), 3 int-to-float.
module fp_exec #(parameter ONLY_ADD=0)(
 input clk, input rst,
 input req_valid, output req_ready, input [1:0] req_op,
 input [31:0] req_a, input [31:0] req_b,
 output rsp_valid, input rsp_ready, output reg [31:0] rsp_data
);
 localparam IDLE=0, SEND_A=1, SEND_B=2, WAIT_Z=3, RESP=4;
 reg [2:0] state; reg [1:0] op; reg [31:0] a,b;
 wire [3:0] aa,ba,zv; wire [31:0] z0,z1,z2,z3;
 wire astb=(state==SEND_A), bstb=(state==SEND_B), zack=(state==WAIT_Z);
 wire a_ack=aa[op], b_ack=ba[op], z_stb=zv[op];
 wire [31:0] z=(op==0)?z0:(op==1)?z1:(op==2)?z2:z3;
 assign req_ready=(state==IDLE); assign rsp_valid=(state==RESP);
 adder u_add(.clk(clk),.rst(rst),.input_a(a),.input_b(b),
  .input_a_stb(astb && op==0),.input_b_stb(bstb && op==0),
  .input_a_ack(aa[0]),.input_b_ack(ba[0]),.output_z(z0),
  .output_z_stb(zv[0]),.output_z_ack(zack && op==0));
 generate if (!ONLY_ADD) begin: all_ops
 multiplier u_mul(.clk(clk),.rst(rst),.input_a(a),.input_b(b),
  .input_a_stb(astb && op==1),.input_b_stb(bstb && op==1),
  .input_a_ack(aa[1]),.input_b_ack(ba[1]),.output_z(z1),
  .output_z_stb(zv[1]),.output_z_ack(zack && op==1));
 float_to_int u_f2i(.clk(clk),.rst(rst),.input_a(a),.input_a_stb(astb && op==2),
  .input_a_ack(aa[2]),.output_z(z2),.output_z_stb(zv[2]),.output_z_ack(zack && op==2));
 int_to_float u_i2f(.clk(clk),.rst(rst),.input_a(a),.input_a_stb(astb && op==3),
  .input_a_ack(aa[3]),.output_z(z3),.output_z_stb(zv[3]),.output_z_ack(zack && op==3));
 assign ba[3:2]=0;
 end else begin: add_only
 assign aa[3:1]=0; assign ba[3:1]=0; assign zv[3:1]=0;
 assign z1=0; assign z2=0; assign z3=0;
 end endgenerate
 always @(posedge clk) begin
  if(rst) begin state<=IDLE;op<=0;a<=0;b<=0;rsp_data<=0; end
  else case(state)
   IDLE: if(req_valid) begin op<=req_op;a<=req_a;b<=req_b;state<=SEND_A;end
   SEND_A: if(a_ack) state<=(op<2)?SEND_B:WAIT_Z;
   SEND_B: if(b_ack) state<=WAIT_Z;
   WAIT_Z: if(z_stb) begin rsp_data<=z;state<=RESP;end
   RESP: if(rsp_ready) state<=IDLE;
   default:state<=IDLE;
  endcase
 end
endmodule
