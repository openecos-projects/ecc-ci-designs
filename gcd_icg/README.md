# gcd_icg

This ICS55 v2 regression runs the `rtl2gds` preset on a mapped GCD netlist. Its two `CKGTX0P5_9TSVT` instances gate the A and B register banks. The lit test checks the number of gates in the new synthesis output, that both instances sit on the final STA's propagated clock paths, and the exported signoff archive. Pre-CTS clocks are ideal, so the worst post-synthesis data paths are not required to contain a clock-gate cell.

The inputs under `v2/` come from one 100 MHz run of ECC's `test/fixtures/gcd/gcd.v` against public PDK commit `b021e8329b29a8407550563ed769f7f7a15a8683`. `gcd_synthesis.v` is the synthesis-stage netlist with source paths shortened. `gcd.v`, `gcd.def` and `gcd.spef` are from RC extraction of the same routed layout, using the TYPICAL 25 °C SPEF. `gcd.sdc` is the workspace's typical pre-CTS constraint file with ideal clocks for placement, kept for reference only: it is ECC output, not an ECC input.

`ecc.toml` selects `v2/timing_inputs.tcl` for the 100 MHz clock and IO constraints on the mapped data ports. The file contains five TOML strings of SDC commands. ECC adds its timing rules and generates the native pre- and post-CTS scenario scripts.
