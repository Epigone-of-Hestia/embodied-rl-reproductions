load_package project
load_package sta
set revision [lindex $quartus(args) 0]
project_open p2g_$revision
foreach model {slow fast} {
 create_timing_netlist -model $model
 read_sdc
 update_timing_netlist
 report_timing -setup -from [all_registers] -to [all_registers] -npaths 10 -detail full_path -file ../results/internal_${revision}_${model}_setup.rpt
 report_timing -hold -from [all_registers] -to [all_registers] -npaths 10 -detail full_path -file ../results/internal_${revision}_${model}_hold.rpt
 delete_timing_netlist
}
project_close
