# This is an out-of-context core evaluation. No board or DDR pinout is claimed.
foreach port {rst cfg_we cfg_addr[*] cfg_data[*] start skip_particle clear_start busy done clear_done error error_code[*] particle_cycles[*] packet_count[*] write_count[*] memory_wait_cycles[*] accumulate_cycles[*] mem_req_valid mem_req_ready mem_req_write mem_req_node[*] mem_req_data[*] mem_rsp_valid mem_rsp_ready mem_rsp_data[*]} {
 set_instance_assignment -name VIRTUAL_PIN ON -to $port
}
