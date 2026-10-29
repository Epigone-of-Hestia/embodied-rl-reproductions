// P2G reference micro-engine. All particle arithmetic is FP32; no fixed-point substitution.
// Config writes 0..29, then pulse start. Geometry, 27 contributions and damping are inside RTL.
module p2g_engine #(parameter GRID_N=50, parameter ROM_FILE="program.hex")(
 input clk,input rst,input cfg_we,input [4:0] cfg_addr,input [31:0] cfg_data,
 input start,input skip_particle,input abort,output reg busy,output reg done,
 output reg error,output reg [3:0] error_code,output reg [63:0] cycles,
 output packet_valid,input packet_ready,output [16:0] packet_node,
 output [127:0] packet_data,input accumulator_idle
);
 localparam IDLE=0,FETCH=1,DECODE=2,ISSUE=3,WAIT_FP=4,EMIT=5,DRAIN=6;
 reg [2:0] state;
 reg [31:0] rf[0:127];(* ramstyle="M9K" *) reg [31:0] rom[0:4095];
 reg [29:0] initialized,invalid;
 reg [11:0] pc;reg [31:0] insn;
 wire [3:0] opcode=insn[31:28];wire [6:0] dst=insn[27:21],ra=insn[20:14],rb=insn[13:7];
 wire [4:0] neighbor=insn[4:0];
 wire [31:0] fpa=rf[ra],fpb=(opcode==2)?(rf[rb]^32'h80000000):rf[rb];
 wire [1:0] fpop=(opcode==3)?2'd1:(opcode==4)?2'd2:(opcode==5)?2'd3:2'd0;
 wire fp_ready,fp_valid;wire [31:0] fp_result;
 wire pic=rf[29][31] && (rf[29][30:0]>31'h3a83126f);
 assign packet_valid=(state==EMIT);
 assign packet_data={rf[83],rf[82],rf[81],rf[80]};
 wire [31:0] linear_node=(rf[32]*GRID_N+rf[33])*GRID_N+rf[34]+(neighbor/9)*GRID_N*GRID_N+((neighbor/3)%3)*GRID_N+(neighbor%3);
 assign packet_node=linear_node[16:0]; // CHECK has already bounded each coordinate.
 initial $readmemh(ROM_FILE,rom);
 always @(posedge clk) insn<=rom[pc]; // Unconditional registered read permits block-ROM inference.
 fp_exec alu(.clk(clk),.rst(rst||abort),.req_valid(state==ISSUE),.req_ready(fp_ready),
 .req_op(fpop),.req_a(fpa),.req_b(fpb),.rsp_valid(fp_valid),
 .rsp_ready(state==WAIT_FP),.rsp_data(fp_result));
 always @(posedge clk) begin
  if(rst) begin
   state<=IDLE;busy<=0;done<=0;error<=0;error_code<=0;cycles<=0;
   initialized<=0;invalid<=0;pc<=0;
   rf[104]<=0;rf[105]<=32'h3f000000;rf[106]<=32'h3f800000;
   rf[107]<=32'h3fc00000;rf[108]<=32'h3f400000;rf[109]<=32'hc0000000;rf[110]<=32'h40000000;
  end else begin
   done<=0;
   if(busy) cycles<=cycles+1'b1;
   if(cfg_we && !busy && cfg_addr<30) begin
    rf[cfg_addr]<=cfg_data;initialized[cfg_addr]<=1;
    invalid[cfg_addr]<=(cfg_data[30:23]==8'hff);
   end
   if(abort && busy && state!=DRAIN) begin error<=1;error_code<=5;state<=DRAIN;end
   else case(state)
    IDLE: if(start && accumulator_idle) begin
     cycles<=0;error<=0;error_code<=0;
     if(initialized!=30'h3fffffff) begin done<=1;error<=1;error_code<=2;end
     else if((|invalid) || rf[26][31] || rf[27][31] || rf[28][31] || rf[26][30:0]==0 || rf[27][30:0]==0) begin done<=1;error<=1;error_code<=1;end
     else if(skip_particle) done<=1;
     else begin pc<=0;state<=FETCH;busy<=1;end
    end
    FETCH:state<=DECODE;
    DECODE:case(opcode)
     0:state<=DRAIN;
     6:begin
      if(rf[32][31] || rf[33][31] || rf[34][31] || rf[32]>=GRID_N-2 || rf[33]>=GRID_N-2 || rf[34]>=GRID_N-2) begin
       error<=1;error_code<=3;state<=DRAIN;
      end else begin pc<=pc+1'b1;state<=FETCH;end
     end
     7:state<=EMIT;
     8:begin rf[dst]<=pic?32'b0:rf[ra];pc<=pc+1'b1;state<=FETCH;end
     default:state<=ISSUE;
    endcase
    ISSUE:if(fp_ready) state<=WAIT_FP;
    WAIT_FP:if(fp_valid) begin
     if(opcode!=4 && fp_result[30:23]==8'hff) begin error<=1;error_code<=4;state<=DRAIN;end
     else begin rf[dst]<=fp_result;pc<=pc+1'b1;state<=FETCH;end
    end
    EMIT:if(packet_ready) begin pc<=pc+1'b1;state<=FETCH;end
    DRAIN:if(accumulator_idle) begin done<=1;busy<=0;state<=IDLE;end
    default:state<=IDLE;
   endcase
  end
 end
endmodule
