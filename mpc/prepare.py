#!/usr/bin/env python3
"""Build the three MPC cores, then hand their fresh macro views to the top."""

import concurrent.futures
import copy
import json
from pathlib import Path
import subprocess
import sys
import tomllib


CORES = ("case1_counter", "case2_alu", "case3_shift")
SCENARIOS = (
    {("MAX", 125, rc) for rc in ("Cworst", "RCworst")}
    | {("WCL", -40, rc) for rc in ("Cworst", "RCworst")}
    | {("TYP", 25, "TYPICAL")}
    | {("MIN", -40, rc) for rc in ("Cworst", "RCworst", "Cbest", "RCbest")}
    | {("ML", 125, rc) for rc in ("Cworst", "RCworst", "Cbest", "RCbest")}
)


def macro_outputs(project):
    workspace = (project / "default").resolve()
    flow = json.loads((workspace / "home/flow.json").read_text())
    steps = flow["steps"]
    if not steps or any(
        step["state"] != "Success" or step["checklist_status"]["blocked"]
        for step in steps
    ):
        raise RuntimeError(f"{project.name}: not all flow steps passed")
    harden = next(step for step in steps if step["name"] == "harden")
    output = workspace / harden["directory"] / "output"

    def artifact(path):
        resolved = path.resolve(strict=True)
        if (
            not resolved.is_relative_to(workspace)
            or not resolved.is_file()
            or not resolved.stat().st_size
        ):
            raise RuntimeError(f"Missing or external macro output: {path}")
        return str(resolved)

    model_root = output / "timing_models"
    manifest = json.loads(Path(artifact(model_root / "manifest.json")).read_text())
    models = {}
    for model in manifest["models"]:
        key = (model["corner"], model["temperature"], model["rc_corner"])
        if key in models:
            raise RuntimeError(f"{project.name}: duplicate timing scenario {key}")
        models[key] = {
            field: artifact(model_root / model[field]) for field in ("path", "min_path")
        }
    if set(models) != SCENARIOS:
        raise RuntimeError(
            f"{project.name}: unexpected timing scenarios: {set(models)}"
        )
    return {
        "lef": artifact(output / f"{project.name}_harden.lef"),
        "lib": artifact(output / f"{project.name}_harden.lib"),
        "models": models,
    }


def build_core(ecc, project):
    log = project / "run.log"
    with log.open("w") as stream:
        for command in (
            ["run"],
            ["signoff", "export", "--output", str(project / "signoff.tar.gz")],
        ):
            args = [
                ecc,
                *command,
                "--project",
                str(project),
                "--workspace",
                "default",
                "--plain",
            ]
            result = subprocess.run(args, stdout=stream, stderr=subprocess.STDOUT)
            if result.returncode:
                raise RuntimeError(
                    f"{project.name}: {' '.join(command[:2])} failed; see {log}"
                )
    archive = project / "signoff.tar.gz"
    if not archive.is_file() or not archive.stat().st_size:
        raise RuntimeError(f"{project.name}: missing signoff archive")
    return macro_outputs(project)


def handoff_parameters(config, handoff, root):
    base = config["pdk"]["overrides"]
    liberty = copy.deepcopy(config["params"]["sta"]["liberty"])
    bases = {group["corner"]: copy.deepcopy(group) for group in liberty}
    for corner, temperature, rc in sorted(SCENARIOS):
        if corner == "TYP":
            group = next(group for group in liberty if group["corner"] == "TYP")
        else:
            group = copy.deepcopy(bases[corner])
            group["rc_corner"] = rc
        if group["temperature"] != temperature:
            raise RuntimeError(
                f"{corner}: expected temperature {temperature}, "
                f"got {group['temperature']}"
            )
        group["path"].extend(
            handoff[name]["models"][(corner, temperature, rc)]["path"] for name in CORES
        )
        group["min_path"] = [
            handoff[name]["models"][(corner, temperature, rc)]["min_path"]
            for name in CORES
        ]
        if corner != "TYP":
            liberty.append(group)
    return {
        "pdk.lefs": base["lefs"] + [handoff[name]["lef"] for name in CORES],
        "pdk.libs": base["libs"] + [handoff[name]["lib"] for name in CORES],
        "sta.liberty": liberty,
        "floorplan.io_placer.io_cell.definition_file_path": str(
            root / "inputs/io_cell_definition.json"
        ),
    }


def main(ecc, root):
    # The CI runner copies a clean project. Refuse to reuse previous results
    # when invoked manually, too; no --resume or --overwrite is used here.
    for project in (root, *(root / "cores" / name for name in CORES)):
        if (project / "default").exists() or (project / "signoff.tar.gz").exists():
            raise RuntimeError(f"Preparation requires a fresh project: {project}")

    config = tomllib.loads((root / "ecc.toml").read_text())
    handoff = {}
    failures = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(CORES)) as pool:
        jobs = {
            pool.submit(build_core, ecc, root / "cores" / name): name for name in CORES
        }
        for job in concurrent.futures.as_completed(jobs):
            name = jobs[job]
            try:
                handoff[name] = job.result()
                print(f"PASS {name} (Harden and signoff export)", flush=True)
            except (OSError, ValueError, KeyError, StopIteration, RuntimeError) as exc:
                failures.append(name)
                print(f"FAIL {name}: {exc}", file=sys.stderr, flush=True)
    if failures:
        raise RuntimeError(
            f"MPC top blocked by failed cores: {', '.join(sorted(failures))}"
        )

    values = handoff_parameters(config, handoff, root)
    args = [ecc, "param", "apply", "--project", str(root), "--plain"]
    for key, value in values.items():
        args.extend(
            ["--set", f"{key}={value if isinstance(value, str) else json.dumps(value)}"]
        )
    result = subprocess.run(args)
    if result.returncode:
        raise RuntimeError("MPC top parameter configuration failed")
    (root / "macro_handoff.json").write_text(json.dumps(values, indent=2) + "\n")
    print(
        "PASS MPC preparation (three fresh macros, thirteen max/min timing scenarios)",
        flush=True,
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: prepare.py ECC_BINARY")
    try:
        main(
            str(Path(sys.argv[1]).resolve(strict=True)), Path(__file__).resolve().parent
        )
    except (
        OSError,
        ValueError,
        KeyError,
        StopIteration,
        RuntimeError,
    ) as exc:
        sys.exit(str(exc))
