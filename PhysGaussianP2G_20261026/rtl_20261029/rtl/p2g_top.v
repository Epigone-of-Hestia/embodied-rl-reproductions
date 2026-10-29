// FPGA evaluation core, NOT a board/DDR controller. External memory is 125000 x 128 bits at GRID_N=50.
module p2g_top #(parameter GRID_N=50,parameter ACC_LANES=1,parameter ROM_FILE="program.hex")(
 input clk,input rst,input cfg_we,input [4:0] cfg_addr,input [31:0] cfg_data,
 input start,input skip_particle,input clear_start,
 output busy,output done,output clear_done,output error,output [3:0] error_code,
 output [63:0] particle_cycles,output [63:0] packet_count,output [63:0] write_count,
 output [63:0] memory_wait_cycles,output [63:0] accumulate_cycles,
 output mem_req_valid,input mem_req_ready,output mem_req_write,
 output [16:0] mem_req_node,output [127:0] mem_req_data,
 input mem_rsp_valid,output mem_rsp_ready,input [127:0] mem_rsp_data
);
 wire e_busy,e_error,a_idle,a_fault,fempty,pvalid,pready,fvalid,fready;
 wire [3:0] e_code;wire [16:0] pnode;wire [127:0] pdata;wire [144:0] fdata;
 wire drained=a_idle&&fempty;
 assign busy=e_busy||!drained;
 assign error=e_error||a_fault;assign error_code=a_fault?4'd5:e_code;
 p2g_engine #(.GRID_N(GRID_N),.ROM_FILE(ROM_FILE)) engine(.clk(clk),.rst(rst),
 .cfg_we(cfg_we&&!busy),.cfg_addr(cfg_addr),.cfg_data(cfg_data),
 .start(start&&!busy&&!clear_start),.skip_particle(skip_particle),.abort(a_fault),
 .busy(e_busy),.done(done),.error(e_error),.error_code(e_code),.cycles(particle_cycles),
 .packet_valid(pvalid),.packet_ready(pready),.packet_node(pnode),.packet_data(pdata),.accumulator_idle(drained));
 packet_fifo fifo(.clk(clk),.rst(rst||a_fault),.in_valid(pvalid&&!a_fault),.in_ready(pready),
 .in_data({pnode,pdata}),.out_valid(fvalid),.out_ready(fready),.out_data(fdata),.empty(fempty));
 grid_accumulator #(.GRID_N(GRID_N),.ACC_LANES(ACC_LANES)) accum(.clk(clk),.rst(rst),
 .clear_start(clear_start&&!busy),.clear_done(clear_done),
 .packet_valid(fvalid),.packet_ready(fready),.packet_node(fdata[144:128]),.packet_data(fdata[127:0]),
 .idle(a_idle),.fault(a_fault),.mem_req_valid(mem_req_valid),.mem_req_ready(mem_req_ready),
 .mem_req_write(mem_req_write),.mem_req_node(mem_req_node),.mem_req_data(mem_req_data),
 .mem_rsp_valid(mem_rsp_valid),.mem_rsp_ready(mem_rsp_ready),.mem_rsp_data(mem_rsp_data),
 .packet_count(packet_count),.write_count(write_count),.wait_cycles(memory_wait_cycles),.calc_cycles(accumulate_cycles));
endmodule
