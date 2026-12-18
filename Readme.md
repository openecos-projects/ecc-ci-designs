# ECC CI Usage

This repository contains 16 ECC CI designs: `aes`, `APU`, `BM64`,
`Bstage-rv32e-64B-icache`, `Cstage-rv32e-axi`, `Dstage-rv32e`,
`Estage-minirv`, `Fstage-scpu`, `gcd_icg`, `mpc`, `mpw`, `picorv32a`, `usb`, `xtea`,
`y_huff`, and `zipdiv`.

Each selected design is a standalone ECC project with an `ecc.toml` in its
design directory. Paths in `ecc.toml` are relative to that directory.

The five ysyx cores (`Bstage` through `Fstage`) use the `NPC` top module,
the `clock` port, and the ICS55 `rtl2gds` flow with a 50 MHz target and
35% core utilization. Each core runs as a separate project with its
SystemVerilog sources under `src/`; the multi-file cores list them through
`src/filelist.f`, while the single-file `Fstage-scpu` core names its source
directly in `ecc.toml`.

`gcd_icg` runs the ICS55 v2 gate-level GCD through `rtl2gds`. Its regression checks both integrated clock gates after synthesis and the final signoff export.

[`mpw`](mpw/README.md) runs a complete chip with 20 IO cells at 20 MHz.
[`mpc`](mpc/README.md) builds three cores in parallel, exports their macro
views, and then runs the chip top with those freshly generated LEF and
thirteen-scenario max/min Liberty models. The cores live inside `mpc/cores/`,
so MPC is one CI matrix entry with an explicit dependency barrier.

Run a design with:

```bash
ecc check --project ecc-ci-designs/aes
ecc run --project ecc-ci-designs/aes --overwrite
```

The CI environment must provide the ICS55 PDK root through `ECC_PDK_ROOT`
(or the runner's `--pdk-root` option).

## Flow e2e checks (lit)

This repository also hosts the `ecc-flow-e2e` lit suite (`lit.cfg.py` at the
root). Each `<name>/<name>.lit` file checks the workspace produced by running
the design through an `ecc` binary (typically the PyInstaller bundle) with
ecc's `nix/scripts/run-designs.sh`:

```bash
# in an ecc checkout
bash nix/scripts/run-designs.sh --ecc <ecc-binary> --designs-dir <this-repo> \
    --out-root /tmp/e2e
ECC_FLOW_WORKSPACES=/tmp/e2e bash nix/scripts/signoff-lit.sh <this-repo>
```

A `<name>.lit` case starts with `; REQUIRES: flow-<name>` and uses `%flows`
(the run output root), `%filecheck` and `%jq`. Pin report structure, not
numbers — see `xtea/` for the reference layout (`checks/*.check` +
`xtea.lit`). Adding a design normally means adding one self-contained directory.

Designs with a `prepare.sh` require an ECC `run-designs.sh` that supports
preparation hooks. The runner initializes and copies the project, then invokes
`bash ./prepare.sh <absolute-ecc-binary>` from the output project directory
with `ECC_PDK_ROOT` set to an absolute path. A failed hook fails that design;
other designs continue. MPW uses it to resolve the IO definition path, and MPC
also builds its cores and configures the macro handoff. Preparation and flow
logs are retained together; MPC additionally keeps each core's `run.log` and
`signoff.tar.gz`.

Run both new cases from an ECC checkout with the updated runner:

```bash
bash nix/scripts/run-designs.sh --ecc <ecc-binary> --designs-dir <this-repo> \
    --design mpw --design mpc --jobs 2 --pdk-root <ics55-v2-pdk> \
    --out-root /tmp/e2e
ECC_FLOW_WORKSPACES=/tmp/e2e bash nix/scripts/signoff-lit.sh <this-repo> \
    --filter 'mpw|mpc'
```

MPC's preparation uses Python 3.11+ and launches three core processes within
its design job. The ECC repo's `.github/e2e.toml` controls PR smoke selection;
`.github/revision.toml` pins this design repository. Publish the design changes
and update that commit/checksum together with the runner and smoke-list changes
before enabling the cases in remote CI.

The preparation checks can be exercised without EDA tools:

```bash
python3 -m unittest discover -s tests -v
```

The baseline gates every design carries (`<name>.lit`):

- `home/flow.json`: every step is `Success`
- `home/checklist.json`: at least one `quality_gate` item exists and all of
  them are `state=pass` and unblocked — this is what enforces DRC/LVS clean
  and STA setup/hold closure (`quality.drc.clean`, `quality.lvs.clean`,
  `quality.sta.setup_closed`, `quality.sta.hold_closed`)

---

# OpenLane CI Designs

These are designs used in the testing of OpenLane 2 or higher.

They are not meant to serve as a reference *per se*. Matter of fact is, some of
them are pretty bad. But they do exercise crucial functionality in OpenLane.

# License

Each design has its own license. You may check the source headers for the files
for said license.

If a file lacks a license and/or something is unclear, feel free to file an issue
in the [OpenLane repository](https://github.com/efabless/openlane2).
