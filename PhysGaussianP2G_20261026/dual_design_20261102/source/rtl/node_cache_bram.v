// Blocking direct-mapped 16-byte NODE cache, NOT the CPU 64-byte fully-associative model.
// One request outstanding. Write-back, read-allocate. flush_done means all writes acked.
module node_cache_bram #(parameter ENABLE=1,parameter LINES=64)(
 input clk,rst,input invalidate,bypass,input flush_start,output reg flush_done,
 input req_valid,output req_ready,input req_write,input[16:0] req_node,input[127:0] req_data,
 output rsp_valid,input rsp_ready,output[127:0] rsp_data,
 output mem_req_valid,input mem_req_ready,output mem_req_write,output[16:0] mem_req_node,output[127:0] mem_req_data,
 input mem_rsp_valid,output mem_rsp_ready,input[127:0] mem_rsp_data,
 output reg[63:0] hits,misses,writebacks
);
generate if(!ENABLE)begin:pass
 assign req_ready=mem_req_ready;assign rsp_valid=mem_rsp_valid;assign rsp_data=mem_rsp_data;
 assign mem_req_valid=req_valid;assign mem_req_write=req_write;assign mem_req_node=req_node;assign mem_req_data=req_data;
 assign mem_rsp_ready=rsp_ready;
 always @(posedge clk)if(rst)begin flush_done<=0;hits<=0;misses<=0;writebacks<=0;end else begin flush_done<=flush_start;end
end else begin:cached
 localparam L=$clog2(LINES);
 localparam IDLE=0,LOOK=1,WB=2,WBACK=3,RD=4,RBACK=5,RESP=6,FLOOK=7,FWB=8,FWBACK=9,FREAD=10;
 reg[3:0] state;reg[L-1:0] index,scan;
 reg[16:0] node;reg wr;reg[127:0] delta,reply,old;
 (* ramstyle="M9K" *)reg[127:0] data[0:LINES-1];
 reg[127:0] ram_q;
 wire[L-1:0] ram_addr=(state==IDLE)?req_node[L-1:0]:scan;
 always @(posedge clk)ram_q<=data[ram_addr];
 reg[16-L:0] tags[0:LINES-1];reg[LINES-1:0] valid,dirty;
 assign req_ready=bypass?mem_req_ready:state==IDLE&&!flush_start;
 assign rsp_valid=bypass?mem_rsp_valid:state==RESP;
 assign rsp_data=bypass?mem_rsp_data:reply;
 assign mem_req_valid=bypass?req_valid:(state==WB||state==RD||state==FWB);
 assign mem_req_write=bypass?req_write:(state!=RD);
 assign mem_req_node=bypass?req_node:((state==FWB)?{tags[scan],scan}:((state==WB)?{tags[index],index}:node));
 assign mem_req_data=bypass?req_data:old;
 assign mem_rsp_ready=bypass?rsp_ready:(state==WBACK||state==RBACK||state==FWBACK);
 always @(posedge clk)begin
  if(rst)begin state<=IDLE;valid<=0;dirty<=0;flush_done<=0;index<=0;scan<=0;node<=0;wr<=0;delta<=0;old<=0;reply<=0;hits<=0;misses<=0;writebacks<=0;end
  else begin
   flush_done<=0;
   if(invalidate)begin valid<=0;dirty<=0;end
   if(!bypass)case(state)
    IDLE:if(flush_start)begin scan<=0;state<=FREAD;end
     else if(req_valid)begin node<=req_node;index<=req_node[L-1:0];wr<=req_write;delta<=req_data;state<=LOOK;end
    LOOK:begin old<=ram_q;if(valid[index]&&tags[index]==node[16:L])begin
      hits<=hits+1'b1;reply<=ram_q;
      if(wr)begin data[index]<=delta;dirty[index]<=1;reply<=0;end
      state<=RESP;
     end else begin
      misses<=misses+1'b1;
      if(valid[index]&&dirty[index])state<=WB;else if(wr)begin data[index]<=delta;tags[index]<=node[16:L];valid[index]<=1;dirty[index]<=1;reply<=0;state<=RESP;end else state<=RD;
     end
    end
    WB:if(mem_req_ready)state<=WBACK;
    WBACK:if(mem_rsp_valid)begin
     writebacks<=writebacks+1'b1;dirty[index]<=0;
     if(wr)begin data[index]<=delta;tags[index]<=node[16:L];valid[index]<=1;dirty[index]<=1;reply<=0;state<=RESP;end else state<=RD;
    end
    RD:if(mem_req_ready)state<=RBACK;
    RBACK:if(mem_rsp_valid)begin data[index]<=mem_rsp_data;tags[index]<=node[16:L];valid[index]<=1;dirty[index]<=0;reply<=mem_rsp_data;state<=RESP;end
    RESP:if(rsp_ready)state<=IDLE;
    FREAD:state<=FLOOK;
    FLOOK:begin old<=ram_q;if(valid[scan]&&dirty[scan])state<=FWB;else if(scan==LINES-1)begin flush_done<=1;state<=IDLE;end else begin scan<=scan+1'b1;state<=FREAD;end end
    FWB:if(mem_req_ready)state<=FWBACK;
    FWBACK:if(mem_rsp_valid)begin dirty[scan]<=0;writebacks<=writebacks+1'b1;if(scan==LINES-1)begin flush_done<=1;state<=IDLE;end else begin scan<=scan+1'b1;state<=FREAD;end end
    default:state<=IDLE;
   endcase
  end
 end
end endgenerate
endmodule
