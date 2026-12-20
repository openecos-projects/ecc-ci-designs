# MPC core-to-chip regression

One CI job runs these projects in order:

1. Build `cores/case1_counter`, `cores/case2_alu`, and `cores/case3_shift`
   concurrently through Harden and signoff export.
2. Read each core's actual Harden directory from `home/flow.json`, then its
   `timing_models/manifest.json`. Require a LEF, default Liberty, and max/min
   models for all thirteen `ics55-v2` scenarios.
   - `MAX/125` and `WCL/-40` with `Cworst` and `RCworst`
   - `TYP/25` with `TYPICAL`
   - `MIN/-40` and `ML/125` with `Cworst`, `RCworst`, `Cbest`, and `RCbest`
3. Append those views to the top's standard-cell/IO libraries and run the top
   through the normal ECC runner and signoff export.

`prepare.sh`/`prepare.py` implement the first two stages and the configuration
handoff. They require Python 3.11+ and the preparation-aware ECC
`nix/scripts/run-designs.sh`. A failed core, failed signoff export, missing
model or unexpected timing scenario prevents the top from running. Existing
workspaces are rejected, and macro model paths must stay inside the current
core's workspace. No reference workspace or checked-in macro output is used.

The ICS55 9T (v2.0.0) top and cores all target 20 MHz on `clock`. `src/top.v` is the supplied
integration snapshot: bus connections are expanded to match Harden's scalar
macro ports. Manual placement retains the reference's three fixed positions
and 30 µm halo. Top placement checks remain enabled as generated core sizes
may change with tool versions.

The runner produces:

```text
<out-root>/mpc/
├── cores/<core>/default/       # current core workspace
├── cores/<core>/run.log
├── cores/<core>/signoff.tar.gz
├── macro_handoff.json          # exact LEF/LIB and scenario paths applied
├── default/                   # top workspace
└── signoff.tar.gz              # top signoff archive
```

`mpc.lit` checks all four flows and their quality gates, all four archives,
the three retained macro instances, twenty IO cells, and thirteen max/min macro
model groups. The IO power and EMIR allowances also apply to this top.
Sprint A's `ecc-sizer` fix (`7d7739e8`) excludes non-standard-cell IO and
macros from 3-VT grouping. The historical `preplace` failure can still occur
on CI jobs pinned to older Sizer builds until the pin is updated.
See [the MPW README](../mpw/README.md) for the reference settings and run history.

Inputs come from `/nfs/share/home/zengzhisheng/test/run_1129/inputs`;
`UPSTREAM.json` records their hashes. Only source inputs and portable
configuration are committed.
