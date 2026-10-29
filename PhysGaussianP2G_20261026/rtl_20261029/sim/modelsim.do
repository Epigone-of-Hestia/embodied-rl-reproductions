onerror {quit -code 1}
if {[file exists msim_work]} {vdel -lib msim_work -all}
vlib msim_work
vmap work msim_work
vlog -sv +incdir+. ../rtl/*.v ../vendor/*.v tb_p2g.v
vsim -t 1ps -voptargs=+acc work.tb_p2g
run -all
quit -code 0
