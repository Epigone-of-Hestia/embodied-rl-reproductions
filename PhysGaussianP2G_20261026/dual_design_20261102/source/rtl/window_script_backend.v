// Repaired B: original-order bounded packet windows (54 = two particles).
// window_done means ALL current-window grid/header writes acknowledged;
// upstream may then overwrite its two live prepare contexts.
module window_script_backend #(parameter GRID_N=50,WINDOW_PACKETS=54,MAX_PACKETS=1048576)(
 input clk,rst,clear_start,start,input[31:0] packet_total,
 input packet_valid,output packet_ready,input[16:0] packet_node,input[127:0] packet_data,
 output busy,output reg done,clear_done,fault,window_done,
 output mem_req_valid,input mem_req_ready,output mem_req_write,output[31:0] mem_req_addr,output[127:0] mem_req_data,
 input mem_rsp_valid,output mem_rsp_ready,input[127:0] mem_rsp_data
);
 localparam G=GRID_N*GRID_N*GRID_N,HEADER=131072,ENTRY=262144,END_ID=32'hffffffff;
 localparam IDLE=0,CLOOP=1,CNEXT=2,ACCEPT=3,HDR=4,DELTA=5,LINK=6,PATCH=7,HEADWRITE=8,INGEST_NEXT=9,SCAN=10,SHDR=11,GRIDREAD=12,DREAD=13,LREAD=14,ADD=15,AFTERADD=16,NODEWRITE=17,NEXTNODE=18,MREQ=19,MRESP=20,FAIL=21,HEADZERO=22;
 reg[4:0] state,continuation;
 reg[31:0] total,count,clear_index,current,next_id,head_id,tail_id,window_count,window_base;
 reg[$clog2(WINDOW_PACKETS+1)-1:0] used,scan_index;
 reg[16:0] node,scan;reg[16:0] node_list[0:WINDOW_PACKETS-1];
 reg[127:0] contribution,header_data,acc,delta;reg[1:0] comp;reg sent,got;
 reg wr;reg[31:0] addr;reg[127:0] wdata,rdata;
 wire ar,zv;wire[31:0] z;
 assign busy=state!=IDLE;assign packet_ready=state==ACCEPT&&count<total&&!fault;
 assign mem_req_valid=state==MREQ;assign mem_req_write=wr;assign mem_req_addr=addr;assign mem_req_data=wdata;assign mem_rsp_ready=state==MRESP;
 fp_exec #(.ONLY_ADD(1)) add(.clk(clk),.rst(rst),.req_valid(state==ADD&&!sent),.req_ready(ar),.req_op(2'b0),.req_a(acc[comp*32+:32]),.req_b(delta[comp*32+:32]),.rsp_valid(zv),.rsp_ready(state==ADD&&!got),.rsp_data(z));
 task txn;input write;input[31:0] address;input[127:0] value;input[4:0] next_state;begin
  wr<=write;addr<=address;wdata<=value;continuation<=next_state;state<=MREQ;
 end endtask
 always @(posedge clk)begin
  if(rst)begin state<=IDLE;continuation<=IDLE;total<=0;count<=0;clear_index<=0;scan<=0;scan_index<=0;used<=0;current<=0;next_id<=0;head_id<=0;tail_id<=0;window_count<=0;window_base<=0;node<=0;contribution<=0;header_data<=0;acc<=0;delta<=0;comp<=0;sent<=0;got<=0;wr<=0;addr<=0;wdata<=0;rdata<=0;done<=0;clear_done<=0;fault<=0;window_done<=0;end
  else begin
   done<=0;clear_done<=0;window_done<=0;
   case(state)
    IDLE:if(clear_start)begin clear_index<=0;fault<=0;state<=CLOOP;end else if(start)begin
     total<=packet_total;count<=0;scan_index<=0;used<=0;window_count<=0;window_base<=0;
     if(packet_total>MAX_PACKETS)begin fault<=1;state<=FAIL;end
     else if(packet_total==0)begin done<=1;state<=IDLE;end else state<=ACCEPT;
    end
    CLOOP:txn(1,clear_index<G?clear_index:HEADER+clear_index-G,0,CNEXT);
    CNEXT:if(clear_index==2*G-1)begin clear_done<=1;state<=IDLE;end else begin clear_index<=clear_index+1'b1;state<=CLOOP;end
    ACCEPT:if(packet_valid&&packet_ready)begin
     node<=packet_node;contribution<=packet_data;
     if(packet_node>=G)begin fault<=1;state<=FAIL;end else txn(0,HEADER+packet_node,0,HDR);
    end
    HDR:begin
     header_data<=rdata;head_id<=rdata[31:0];tail_id<=rdata[63:32];
     if(rdata[64]&&(rdata[63:32]>=window_count||rdata[31:0]>rdata[63:32]))begin fault<=1;state<=FAIL;end
     else begin
      if(!rdata[64])begin node_list[used]<=node;used<=used+1'b1;end
      txn(1,ENTRY+2*window_count,contribution,DELTA);
     end
    end
    DELTA:txn(1,ENTRY+2*window_count+1,{96'b0,END_ID},LINK);
    LINK:if(header_data[64])txn(1,ENTRY+2*tail_id+1,{96'b0,window_count},PATCH);else state<=HEADWRITE;
    PATCH:state<=HEADWRITE;
    HEADWRITE:txn(1,HEADER+node,{63'b0,1'b1,window_count,(header_data[64]?head_id:window_count)},INGEST_NEXT);
    INGEST_NEXT:begin
     count<=count+1'b1;window_count<=window_count+1'b1;
     if(count+1==total||window_count+1==WINDOW_PACKETS)begin scan_index<=0;state<=SCAN;end else state<=ACCEPT;
    end
    SCAN:begin scan<=node_list[scan_index];txn(0,HEADER+node_list[scan_index],0,SHDR);end
    SHDR:if(!rdata[64]||rdata[31:0]>=window_count||rdata[63:32]>=window_count||rdata[31:0]>rdata[63:32])begin fault<=1;state<=FAIL;end
     else begin current<=rdata[31:0];tail_id<=rdata[63:32];txn(0,scan,0,GRIDREAD);end
    GRIDREAD:begin acc<=rdata;state<=DREAD;end
    DREAD:txn(0,ENTRY+2*current,0,LREAD);
    LREAD:begin delta<=rdata;txn(0,ENTRY+2*current+1,0,ADD);comp<=0;sent<=0;got<=0;end
    ADD:begin
     if(!sent&&ar)sent<=1;
     if(!got&&zv)begin acc[comp*32+:32]<=z;got<=1;if(z[30:23]==8'hff)begin fault<=1;state<=FAIL;end end
     if(got)begin if(comp==3)begin next_id<=rdata[31:0];state<=AFTERADD;end else begin comp<=comp+1'b1;sent<=0;got<=0;end end
    end
    AFTERADD:if(next_id==END_ID)begin if(current!=tail_id)begin fault<=1;state<=FAIL;end else state<=NODEWRITE;end
     else if(next_id<=current||next_id>=window_count)begin fault<=1;state<=FAIL;end else begin current<=next_id;state<=DREAD;end
    NODEWRITE:txn(1,scan,acc,HEADZERO);
    HEADZERO:txn(1,HEADER+scan,0,NEXTNODE);
    NEXTNODE:if(scan_index+1==used)begin
      window_done<=1;
      if(count==total)begin done<=1;state<=IDLE;end
      else begin window_base<=count;window_count<=0;used<=0;scan_index<=0;state<=ACCEPT;end
     end else begin scan_index<=scan_index+1'b1;state<=SCAN;end
    MREQ:if(mem_req_ready)state<=MRESP;
    MRESP:if(mem_rsp_valid)begin rdata<=mem_rsp_data;state<=continuation;end
    FAIL:state<=FAIL;
    default:begin fault<=1;state<=FAIL;end
   endcase
  end
 end
endmodule
