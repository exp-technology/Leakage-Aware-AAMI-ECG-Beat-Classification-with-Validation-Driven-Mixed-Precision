# impl_power.tcl - Vivado batch: synth + implement the hls4ml-exported RTL and
# report post-implementation utilization, timing, and (vectorless) power.
# Driven by env vars: RTL_DIR, PART, OUTDIR, CLK_NS  (see step5_power.py).
set rtl  $::env(RTL_DIR)
set part $::env(PART)
set out  $::env(OUTDIR)
set clk  $::env(CLK_NS)
set top  myproject

file mkdir $out
read_verilog [glob $rtl/*.v]
# out_of_context: this is an IP core (AXI-Stream ports), not a top with I/O pins
synth_design -top $top -part $part -mode out_of_context
create_clock -name ap_clk -period $clk [get_ports ap_clk]
opt_design
place_design
route_design

report_utilization        -file $out/utilization.rpt
report_timing_summary     -file $out/timing.rpt
report_power              -file $out/power.rpt
puts "IMPL_POWER_DONE"
