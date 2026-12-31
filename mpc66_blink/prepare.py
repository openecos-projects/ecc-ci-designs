"""Validate the five-port macro and attach ECC's MPC record to the CI project."""

import argparse
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


CELL = "mpc66_blink"
INTERFACE = "mpc66-v1"
CONTRACT = "mpc66_v1"
RTL = Path("src/mpc66_blink.v")
BUS = r"\[\s*65\s*:\s*0\s*\]\s*"
PORTS = (
    r"input\s+(?:wire\s+)?clock",
    r"input\s+(?:wire\s+)?reset",
    rf"input\s+(?:wire\s+)?{BUS}io_in",
    rf"output\s+(?:(?:wire|reg)\s+)?{BUS}io_out",
    rf"output\s+(?:(?:wire|reg)\s+)?{BUS}io_oe",
)


def project_file(root: Path, name: object) -> Path:
    if not isinstance(name, str) or not name.strip() or "\0" in name:
        raise ValueError("expected a non-empty relative file path")
    path = Path(name)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"expected a safe relative path: {name}")
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise ValueError(f"expected an existing file inside the project: {name}")
    return resolved


def read_object(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def validate_macro(root: Path, macro_path: Path) -> None:
    macro = read_object(macro_path)
    if macro.get("interface") != INTERFACE:
        raise ValueError(f"macro.json interface must be {INTERFACE}")
    if macro.get("cell") != CELL or macro.get("top") != CELL:
        raise ValueError(f"macro.json cell and top must both be {CELL}")
    rtl = macro.get("rtl")
    sources = rtl.get("sources") if isinstance(rtl, dict) else None
    if not isinstance(sources, list) or not sources:
        raise ValueError("macro.json rtl.sources must be a non-empty array")
    source_paths = [project_file(root, source) for source in sources]
    source = project_file(root, str(RTL))
    if source not in source_paths:
        raise ValueError(f"macro.json rtl.sources must include {RTL}")

    # The smoke RTL uses an ANSI-style header. Check every port in that header.
    verilog = source.read_text(encoding="utf-8")
    verilog = re.sub(r"//[^\n]*|/\*.*?\*/", " ", verilog, flags=re.DOTALL)
    headers = re.findall(rf"\bmodule\s+{CELL}\s*\(([^)]*)\)\s*;", verilog)
    if (
        len(headers) != 1
        or re.search(r"\binout\b", verilog)
        or not re.fullmatch(r"\s*,\s*".join(PORTS), headers[0].strip())
    ):
        raise ValueError(
            f"{RTL} must declare the five {INTERFACE} ports in order: "
            "input clock, input reset, input [65:0] io_in, "
            "output [65:0] io_out, output [65:0] io_oe"
        )


def main(ecc: str, root: Path) -> None:
    root = root.resolve()
    macro = root / "macro.json"
    resolved_macro = project_file(root, macro.name)
    validate_macro(root, resolved_macro)

    manifest = root / "project.json"
    project = read_object(manifest)
    base_design = project.get("base_design")
    if not isinstance(base_design, dict):
        raise ValueError("project.json must contain base_design from ecc init")

    with TemporaryDirectory(prefix=".mpc66-init-", dir=root) as temporary:
        stage = Path(temporary) / "project"
        # Without --mpc-root, ECC confines the macro path to its own parent.
        # The macro belongs to the live project, outside the temporary project.
        subprocess.run(
            [
                ecc, "init", str(stage),
                "--project-name", CELL,
                "--design-name", CELL,
                "--mpc-contract-version", CONTRACT,
                "--mpc-interface", INTERFACE,
                "--mpc-cell", CELL,
                "--mpc-macro-json", str(macro),
                "--plain",
            ],
            cwd=root,
            check=True,
        )
        mpc = read_object(stage / "project.json").get("mpc")
        expected = {
            "contract_version": CONTRACT,
            "interface_name": INTERFACE,
            "cell_name": CELL,
            "macro_path": str(resolved_macro),
        }
        if not isinstance(mpc, dict) or any(mpc.get(key) != value for key, value in expected.items()):
            raise ValueError("ecc init emitted an unexpected mpc66_v1 record")

        project["mpc"] = {**mpc, "macro_path": str(macro)}
        base_design["clock"] = "clock"
        updated = Path(temporary) / "project.json"
        updated.write_text(json.dumps(project, indent=2) + "\n", encoding="utf-8")
        updated.chmod(manifest.stat().st_mode & 0o777)
        updated.replace(manifest)

    subprocess.run(
        [ecc, "project", "reconcile", "--project", str(root), "--plain"],
        cwd=root,
        check=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ecc", help="path to the ecc executable")
    args = parser.parse_args()
    try:
        main(args.ecc, Path(__file__).resolve().parent)
    except subprocess.CalledProcessError as exc:
        parser.exit(exc.returncode, f"prepare.py: {exc}\n")
    except (OSError, RuntimeError, ValueError) as exc:
        parser.exit(1, f"prepare.py: {exc}\n")
