# MPW IO-cell regression

This case uses the `run_1129/inputs/mpw_top.v` snapshot from the supplied
MPC/MPW example. It contains the full counter, ALU and shift cores and a
`top` module with ten `PDISDU` input cells and ten `PDBSDU` output cells.
The RTL and timing inputs are copied without logic changes; hashes are in
`UPSTREAM.json`. No implementation output from the reference run is included.

The ICS55 v2 flow targets 20 MHz on `clock`. PDK library paths resolve against
`ECC_PDK_ROOT`. `prepare.sh` sets the IO definition's absolute path in the
copied project, so use the preparation-aware ECC `nix/scripts/run-designs.sh`
as shown in the repository README.

The lit case requires a signoff archive, successful flow steps, passing quality
gates, and all twenty signal IO cells in the synthesis statistics.

## Reference settings and tool limitation

The supplied example deliberately uses
`floorplan.pdn_generator.io_core_connect.fail_on_unresolved = false` and
`emir.allow_unmapped_pg_pins = true` for the two chip tops. These settings are
preserved explicitly. The EMIR model and incomplete IO power coverage are for
flow regression, not production signoff. The three MPC cores do not use these
allowances.

The reference's 2026-11-29 run with Sizer commit
`8b6c9593e6d75e6ba395c8505013561ff0183301` failed at `preplace`: it counted
IO and macro libraries as additional standard-cell VT groups and rejected more
than three libraries. This CI case keeps all required libraries and does not
skip that step. That Sizer version is therefore expected to fail this case
until its library classification is fixed.
