// Common packet/backend boundary. MODE 0 baseline, 1 two-entry victim.
module cache_backend #(parameter MODE=0,LINES=64,GRID_N=50)(
 input clk,rst,clear_start,start,input[31:0] packet_total,
 input packet_valid,output packet_ready,input[16:0] packet_node,input[127:0] packet_data,
 output busy,output reg done,output clear_done,output fault,
 output mem_req_valid,input mem_req_ready,output mem_req_write,output[31:0] mem_req_addr,output[127:0] mem_req_data,
 input mem_rsp_valid,output mem_rsp_ready,input[127:0] mem_rsp_data
);
 localparam IDLE=0,RUN=1,FLUSH=2,WAITF=3,CLEAR=4;
 reg[2:0] state;reg[31:0] count,total;wire ai,pr,af,fd;
 wire cv,cr,cw,sv,sr;wire[16:0] cn,mn;wire[127:0] cd,sd;
 wire[63:0] h,m,w;
 assign busy=state!=IDLE;assign fault=af;
 assign packet_ready=state==RUN&&count<total&&pr;
 grid_accumulator #(.GRID_N(GRID_N)) accum(.clk(clk),.rst(rst),.clear_start(clear_start&&state==IDLE),.clear_done(clear_done),.packet_valid(state==RUN&&count<total&&packet_valid),.packet_ready(pr),.packet_node(packet_node),.packet_data(packet_data),.idle(ai),.fault(af),.mem_req_valid(cv),.mem_req_ready(cr),.mem_req_write(cw),.mem_req_node(cn),.mem_req_data(cd),.mem_rsp_valid(sv),.mem_rsp_ready(sr),.mem_rsp_data(sd),.packet_count(),.write_count(),.wait_cycles(),.calc_cycles());
 generate if(MODE==1)begin
 node_cache_victim #(.LINES(LINES)) cache(.clk(clk),.rst(rst),.invalidate(clear_start&&state==IDLE),.bypass(state==CLEAR),.flush_start(state==FLUSH),.flush_done(fd),.req_valid(cv),.req_ready(cr),.req_write(cw),.req_node(cn),.req_data(cd),.rsp_valid(sv),.rsp_ready(sr),.rsp_data(sd),.mem_req_valid(mem_req_valid),.mem_req_ready(mem_req_ready),.mem_req_write(mem_req_write),.mem_req_node(mn),.mem_req_data(mem_req_data),.mem_rsp_valid(mem_rsp_valid),.mem_rsp_ready(mem_rsp_ready),.mem_rsp_data(mem_rsp_data),.hits(h),.misses(m),.writebacks(w));
 end else begin
 node_cache_bram #(.LINES(LINES)) cache(.clk(clk),.rst(rst),.invalidate(clear_start&&state==IDLE),.bypass(state==CLEAR),.flush_start(state==FLUSH),.flush_done(fd),.req_valid(cv),.req_ready(cr),.req_write(cw),.req_node(cn),.req_data(cd),.rsp_valid(sv),.rsp_ready(sr),.rsp_data(sd),.mem_req_valid(mem_req_valid),.mem_req_ready(mem_req_ready),.mem_req_write(mem_req_write),.mem_req_node(mn),.mem_req_data(mem_req_data),.mem_rsp_valid(mem_rsp_valid),.mem_rsp_ready(mem_rsp_ready),.mem_rsp_data(mem_rsp_data),.hits(h),.misses(m),.writebacks(w));
 end endgenerate
 assign mem_req_addr={15'b0,mn};
 always @(posedge clk)begin
  if(rst)begin state<=IDLE;done<=0;count<=0;total<=0;end else begin
   done<=0;
   case(state)
    IDLE:if(clear_start)state<=CLEAR;else if(start)begin total<=packet_total;count<=0;state<=RUN;end
    CLEAR:if(clear_done)state<=IDLE;
    RUN:begin if(packet_valid&&packet_ready)count<=count+1'b1;if(count==total&&ai)state<=FLUSH;end
    FLUSH:state<=WAITF;
    WAITF:if(fd)begin state<=IDLE;done<=1;end
   endcase
  end
 end
endmodule
