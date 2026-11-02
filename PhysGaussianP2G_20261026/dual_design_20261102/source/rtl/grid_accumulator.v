// Single outstanding memory transaction serializes same-node updates without losing additions.
// Every read AND write requires a response. A write response means COMMITTED, not just buffered.
module grid_accumulator #(parameter GRID_N=50,parameter ACC_LANES=1)(
 input clk,input rst,input clear_start,output reg clear_done,
 input packet_valid,output packet_ready,input [16:0] packet_node,input [127:0] packet_data,
 output idle,output reg fault,
 output mem_req_valid,input mem_req_ready,output mem_req_write,
 output [16:0] mem_req_node,output [127:0] mem_req_data,
 input mem_rsp_valid,output mem_rsp_ready,input [127:0] mem_rsp_data,
 output reg [63:0] packet_count,output reg [63:0] write_count,
 output reg [63:0] wait_cycles,output reg [63:0] calc_cycles
);
 localparam IDLE=0,RREQ=1,RRESP=2,CALC=3,WREQ=4,WRESP=5,CREQ=6,CRESP=7;
 reg [2:0] state;reg [16:0] node,clear_node;
 reg [127:0] delta,old_value,sum;reg [1:0] component;
 reg [ACC_LANES-1:0] sent,got;
 wire [ACC_LANES-1:0] ar,zv;
 wire [31:0] z[0:ACC_LANES-1];
 assign idle=(state==IDLE);
 assign packet_ready=idle && !clear_start && !fault;
 assign mem_req_valid=(state==RREQ || state==WREQ || state==CREQ);
 assign mem_req_write=(state!=RREQ);
 assign mem_req_node=(state==CREQ)?clear_node:node;
 assign mem_req_data=(state==CREQ)?128'b0:sum;
 assign mem_rsp_ready=(state==RRESP || state==WRESP || state==CRESP);
 genvar g;
 generate for(g=0;g<ACC_LANES;g=g+1)begin: lanes
  localparam [1:0] LANE_INDEX=g;
  wire [1:0] index=(ACC_LANES==1)?component:LANE_INDEX;
  fp_exec #(.ONLY_ADD(1)) add(.clk(clk),.rst(rst),
   .req_valid(state==CALC && !sent[g]),.req_ready(ar[g]),.req_op(2'b0),
   .req_a(old_value[index*32+:32]),.req_b(delta[index*32+:32]),
   .rsp_valid(zv[g]),.rsp_ready(state==CALC && !got[g]),.rsp_data(z[g]));
 end endgenerate
 integer k;
 always @(posedge clk)begin
  if(rst)begin
   state<=IDLE;clear_done<=0;fault<=0;node<=0;clear_node<=0;
   delta<=0;old_value<=0;sum<=0;component<=0;sent<=0;got<=0;
   packet_count<=0;write_count<=0;wait_cycles<=0;calc_cycles<=0;
  end else begin
   clear_done<=0;
   if((mem_req_valid&&!mem_req_ready)||(mem_rsp_ready&&!mem_rsp_valid))wait_cycles<=wait_cycles+1'b1;
   if(state==CALC)calc_cycles<=calc_cycles+1'b1;
   case(state)
    IDLE:if(clear_start)begin
     clear_node<=0;fault<=0;packet_count<=0;write_count<=0;wait_cycles<=0;calc_cycles<=0;state<=CREQ;
    end else if(packet_valid&&!fault)begin
     node<=packet_node;delta<=packet_data;packet_count<=packet_count+1'b1;
     if(packet_node>=GRID_N*GRID_N*GRID_N)fault<=1;else state<=RREQ;
    end
    RREQ:if(mem_req_ready)state<=RRESP;
    RRESP:if(mem_rsp_valid)begin old_value<=mem_rsp_data;component<=0;sent<=0;got<=0;state<=CALC;end
    CALC:begin
     for(k=0;k<ACC_LANES;k=k+1)begin
      if(!sent[k]&&ar[k])sent[k]<=1;
      if(!got[k]&&zv[k])begin
       got[k]<=1;
       if(ACC_LANES==1)sum[component*32+:32]<=z[k];else sum[k*32+:32]<=z[k];
       if(z[k][30:23]==8'hff)fault<=1;
      end
     end
     if(&got)begin
      if(fault)state<=IDLE;
      else if(ACC_LANES==1 && component!=3)begin component<=component+1'b1;sent<=0;got<=0;end
      else state<=WREQ;
     end
    end
    WREQ:if(mem_req_ready)state<=WRESP;
    WRESP:if(mem_rsp_valid)begin write_count<=write_count+1'b1;state<=IDLE;end
    CREQ:if(mem_req_ready)state<=CRESP;
    CRESP:if(mem_rsp_valid)begin
     if(clear_node==GRID_N*GRID_N*GRID_N-1)begin state<=IDLE;clear_done<=1;end
     else begin clear_node<=clear_node+1'b1;state<=CREQ;end
    end
    default:state<=IDLE;
   endcase
  end
 end
endmodule
