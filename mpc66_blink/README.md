# MPC66 user macro smoke test

`mpc66_blink` runs the ICS55 9T RTL-to-GDS flow at 50 MHz. Its
`mpc66-v1` interface has scalar inputs `clock` and `reset`, a 66-bit
input `io_in`, and two 66-bit outputs `io_out` and `io_oe`. Active-high
asynchronous reset clears all output enables. Otherwise bits 0–15 drive
a heartbeat, a selectable-rate blink pattern, and a registered input echo.

From an ECC checkout, run the design and its signoff checks:

```bash
bash nix/scripts/run-designs.sh --ecc <ecc-binary> --designs-dir <ci-designs> \
    --design mpc66_blink --pdk-root <ics55-9t-pdk> --out-root /tmp/e2e
ECC_FLOW_WORKSPACES=/tmp/e2e bash nix/scripts/signoff-lit.sh <ci-designs> \
    --filter mpc66_blink
```

The runner initializes a project copy and invokes `prepare.sh` with the ECC
binary. The hook uses Python 3.10+ to validate the descriptor and RTL ports,
then uses ECC to attach and reconcile the `mpc66_v1` project metadata.
