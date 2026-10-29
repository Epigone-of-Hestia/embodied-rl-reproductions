create_clock -name core_clk -period 20.000 [get_ports clk]
derive_clock_uncertainty
set_input_delay -clock core_clk -max 2.000 [remove_from_collection [all_inputs] [get_ports {clk rst}]]
set_input_delay -clock core_clk -min 0.000 [remove_from_collection [all_inputs] [get_ports {clk rst}]]
set_output_delay -clock core_clk -max 2.000 [all_outputs]
set_output_delay -clock core_clk -min 0.000 [all_outputs]
set_false_path -from [get_ports rst]
