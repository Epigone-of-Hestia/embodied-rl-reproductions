// Original-order write-back node cache. One outstanding request; no reduction.
module node_cache_victim #(parameter LINES=64)(
 input clk,rst,invalidate,bypass,flush_start,output reg flush_done,
 input req_valid,output req_ready,input req_write,input[16:0] req_node,input[127:0] req_data,
 output rsp_valid,input rsp_ready,output[127:0] rsp_data,
 output mem_req_valid,input mem_req_ready,output mem_req_write,output[16:0] mem_req_node,output[127:0] mem_req_data,
 input mem_rsp_valid,output mem_rsp_ready,input[127:0] mem_rsp_data,
 output reg[63:0] hits,misses,writebacks
);
 localparam L=$clog2(LINES);
 localparam IDLE=0,LOOK=1,VLOOK=2,EVICT=3,EWAIT=4,FILL=5,RD=6,RBACK=7,RESP=8,FREAD=9,FLOOK=10,FWB=11,FWBACK=12,VSCAN=13,VWB=14,VBACK=15;
 reg[3:0] state;reg[L-1:0] index,scan;reg[16:0] node;reg wr;
 reg[127:0] delta,reply,old;reg[16:0] oldnode;reg oldvalid,olddirty;
 (* ramstyle="M9K" *)reg[127:0] data[0:LINES-1];reg[127:0] ram_q;
 wire[L-1:0] ram_addr=state==IDLE?req_node[L-1:0]:scan;
 always @(posedge clk)ram_q<=data[ram_addr];
 reg[16-L:0] tags[0:LINES-1];reg[LINES-1:0] valid,dirty;
 reg[16:0] vtag[0:1];reg[127:0] vdata[0:1];reg[1:0] vv,vd;
 reg slot,turn,vscan;
 wire match0=vv[0]&&vtag[0]==node;
 wire match1=vv[1]&&vtag[1]==node;
 wire chosen=match0?1'b0:(match1?1'b1:(!vv[0]?1'b0:(!vv[1]?1'b1:turn)));
 assign req_ready=bypass?mem_req_ready:state==IDLE&&!flush_start;
 assign rsp_valid=bypass?mem_rsp_valid:state==RESP;
 assign rsp_data=bypass?mem_rsp_data:reply;
 assign mem_req_valid=bypass?req_valid:(state==EVICT||state==RD||state==FWB||state==VWB);
 assign mem_req_write=bypass?req_write:state!=RD;
 assign mem_req_node=bypass?req_node:(state==EVICT?vtag[slot]:(state==FWB?{tags[scan],scan}:(state==VWB?vtag[vscan]:node)));
 assign mem_req_data=bypass?req_data:(state==EVICT?vdata[slot]:(state==VWB?vdata[vscan]:old));
 assign mem_rsp_ready=bypass?rsp_ready:(state==EWAIT||state==RBACK||state==FWBACK||state==VBACK);
 always @(posedge clk)begin
  if(rst)begin state<=IDLE;valid<=0;dirty<=0;vv<=0;vd<=0;turn<=0;slot<=0;vscan<=0;index<=0;scan<=0;node<=0;wr<=0;delta<=0;reply<=0;old<=0;oldnode<=0;oldvalid<=0;olddirty<=0;flush_done<=0;hits<=0;misses<=0;writebacks<=0;vtag[0]<=0;vtag[1]<=0;vdata[0]<=0;vdata[1]<=0;end
  else begin
   flush_done<=0;
   if(invalidate)begin valid<=0;dirty<=0;vv<=0;vd<=0;end
   if(!bypass)case(state)
    IDLE:if(flush_start)begin scan<=0;state<=FREAD;end
     else if(req_valid)begin node<=req_node;index<=req_node[L-1:0];wr<=req_write;delta<=req_data;state<=LOOK;end
    LOOK:if(valid[index]&&tags[index]==node[16:L])begin
      hits<=hits+1'b1;reply<=ram_q;if(wr)begin data[index]<=delta;dirty[index]<=1;reply<=0;end state<=RESP;
     end else begin old<=ram_q;oldnode<={tags[index],index};oldvalid<=valid[index];olddirty<=dirty[index];misses<=misses+1'b1;state<=VLOOK;end
    VLOOK:begin
     slot<=chosen;
     if(match0||match1)begin
      data[index]<=wr?delta:vdata[chosen];reply<=wr?128'b0:vdata[chosen];tags[index]<=node[16:L];valid[index]<=1;dirty[index]<=wr||vd[chosen];
      vv[chosen]<=oldvalid;vd[chosen]<=olddirty;vtag[chosen]<=oldnode;vdata[chosen]<=old;state<=RESP;
     end else if(oldvalid)begin
      turn<=!chosen;
      if(vv[chosen]&&vd[chosen])state<=EVICT;else state<=FILL;
     end else begin
      if(wr)begin data[index]<=delta;tags[index]<=node[16:L];valid[index]<=1;dirty[index]<=1;reply<=0;state<=RESP;end else state<=RD;
     end
    end
    EVICT:if(mem_req_ready)state<=EWAIT;
    EWAIT:if(mem_rsp_valid)begin writebacks<=writebacks+1'b1;state<=FILL;end
    FILL:begin
     vv[slot]<=1;vd[slot]<=olddirty;vtag[slot]<=oldnode;vdata[slot]<=old;
     if(wr)begin data[index]<=delta;tags[index]<=node[16:L];valid[index]<=1;dirty[index]<=1;reply<=0;state<=RESP;end else state<=RD;
    end
    RD:if(mem_req_ready)state<=RBACK;
    RBACK:if(mem_rsp_valid)begin data[index]<=mem_rsp_data;tags[index]<=node[16:L];valid[index]<=1;dirty[index]<=0;reply<=mem_rsp_data;state<=RESP;end
    RESP:if(rsp_ready)state<=IDLE;
    FREAD:state<=FLOOK;
    FLOOK:begin old<=ram_q;if(valid[scan]&&dirty[scan])state<=FWB;else if(scan==LINES-1)begin vscan<=0;state<=VSCAN;end else begin scan<=scan+1'b1;state<=FREAD;end end
    FWB:if(mem_req_ready)state<=FWBACK;
    FWBACK:if(mem_rsp_valid)begin dirty[scan]<=0;writebacks<=writebacks+1'b1;if(scan==LINES-1)begin vscan<=0;state<=VSCAN;end else begin scan<=scan+1'b1;state<=FREAD;end end
    VSCAN:if(vv[vscan]&&vd[vscan])state<=VWB;else if(vscan)begin flush_done<=1;state<=IDLE;end else vscan<=1;
    VWB:if(mem_req_ready)state<=VBACK;
    VBACK:if(mem_rsp_valid)begin vd[vscan]<=0;writebacks<=writebacks+1'b1;if(vscan)begin flush_done<=1;state<=IDLE;end else begin vscan<=1;state<=VSCAN;end end
    default:state<=IDLE;
   endcase
  end
 end
endmodule
