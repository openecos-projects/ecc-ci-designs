# ECC five-field input derived from the supplied 20 MHz .sdc files.
# Original files remain unchanged. Values use ns and pF.
# ECC adds its golden rules after these fields, including hold uncertainty
# of 0.1 ns, which overrides the source's 0.25 ns. This run is a flow test.
primary_clocks = '''
create_clock -name clock -period 50.0 -waveform {0.0 25.0} [get_ports {clock}]
'''

generated_clocks = '''
'''

clock_groups = '''
'''

io_constraints = '''
set_clock_uncertainty -setup 0.20 [get_clocks {clock}]
set_clock_uncertainty -hold 0.25 [get_clocks {clock}]
set_clock_transition 0.15 [get_clocks {clock}]
set data_inputs [remove_from_collection [all_inputs] [get_ports {clock}]]
set data_outputs [all_outputs]
set_input_delay -clock [get_clocks {clock}] -max 3.0 $data_inputs
set_input_delay -clock [get_clocks {clock}] -min 1.0 $data_inputs
set_output_delay -clock [get_clocks {clock}] -max 1.0 $data_outputs
set_output_delay -clock [get_clocks {clock}] -min 0.0 $data_outputs
set_input_transition 0.20 $data_inputs
set_load 0.20 $data_outputs
'''

timing_exceptions = '''
# Reset is timed as an ordinary input; no false paths were added.
'''
