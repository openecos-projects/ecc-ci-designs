"""Audit the portable ICS55 designs and exercise both ECC MPC init contracts."""

import importlib.util
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch


REPO = Path(__file__).resolve().parents[1]
BLINK = REPO / "mpc66_blink"


def find_ecc_source():
    if root := os.environ.get("ECC_REPO_ROOT"):
        return Path(root).expanduser().resolve()
    sibling = REPO.parent / "ecc"
    if (sibling / "chipcompiler").is_dir():
        return sibling
    return REPO.parent / "ecos-studio/ecc"


def find_user_kit():
    if root := os.environ.get("MPC_USER_KIT_ROOT"):
        return Path(root).expanduser().resolve()
    for parent in (REPO.parent, REPO.parent.parent):
        kit = parent / "mpc-user-kit"
        if kit.is_dir():
            return kit
    return REPO.parent / "mpc-user-kit"


ECC_SOURCE = find_ecc_source()
USER_KIT = find_user_kit()
UV = shutil.which("uv")
VT_FLAVORS = ("SVT", "LVT", "HVT")
STD_CELL_CORNERS = {
    "MAX": "ss_v1p08_125c",
    "WCL": "ss_v1p08_-40c",
    "TYP": "tt_v1p2_25c",
    "MIN": "ff_v1p32_-40c",
    "ML": "ff_v1p32_125c",
}

SPEC = importlib.util.spec_from_file_location("mpc66_prepare", BLINK / "prepare.py")
prepare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


class DesignManifestTest(unittest.TestCase):
    def test_ics55_9t_manifests_and_declared_inputs(self):
        top_level = sorted(REPO.glob("*/ecc.toml"))
        cores = sorted(REPO.glob("mpc/cores/*/ecc.toml"))
        self.assertEqual(len(top_level), 17)
        self.assertEqual(len(cores), 3)
        for manifest in top_level + cores:
            with self.subTest(manifest=manifest.relative_to(REPO)):
                config = tomllib.loads(manifest.read_text(encoding="utf-8"))
                self.assertEqual(config["pdk"]["name"], "ics55")
                self.assertEqual(config["pdk"]["root"], "")
                design = config["design"]
                for key in ("rtl", "filelist", "sdc", "netlist", "def", "spef"):
                    if key not in design:
                        continue
                    paths = design[key]
                    if isinstance(paths, str):
                        paths = [paths]
                    for entry in paths:
                        path = manifest.parent / entry
                        self.assertTrue(path.is_file(), f"design.{key}: missing {path}")
                        if key == "filelist" or path.suffix == ".f":
                            # These manifests use simple filelists of relative source paths.
                            entries = shlex.split(path.read_text(encoding="utf-8"), comments=True)
                            for source_path in entries:
                                self.assertTrue(
                                    (path.parent / source_path).is_file(), f"{path}: missing {source_path}"
                                )

    def test_gcd_icg_uses_9t_rows_and_clock_gates(self):
        root = REPO / "gcd_icg"
        design = tomllib.loads((root / "ecc.toml").read_text(encoding="utf-8"))["design"]
        layout = (root / design["def"]).read_text(encoding="utf-8")
        sites = {line.split()[2] for line in layout.splitlines() if line.startswith("ROW ")}
        self.assertEqual(sites, {"SC9T_site"})
        for path in (*design["rtl"], design["netlist"]):
            with self.subTest(path=path):
                lines = (root / path).read_text(encoding="utf-8").splitlines()
                self.assertEqual(sum(line.lstrip().startswith("CKGTX0P5_9TSVT ") for line in lines), 2)

    def test_chip_library_overrides_use_9t_and_io(self):
        for name in ("mpw", "mpc"):
            config = tomllib.loads((REPO / name / "ecc.toml").read_text(encoding="utf-8"))
            overrides = config["pdk"]["overrides"]
            groups = {"libs": overrides["libs"], "lefs": overrides["lefs"]}
            groups.update({group["corner"]: group["path"] for group in config["params"]["sta"]["liberty"]})
            self.assertEqual(set(groups), {"libs", "lefs", *STD_CELL_CORNERS})
            for label, paths in groups.items():
                with self.subTest(design=name, group=label):
                    expected = set()
                    for vt in VT_FLAVORS:
                        base = f"IP/STD_cell/ICsprout55_SC9T_BASIC_{vt}"
                        if label == "lefs":
                            expected.add(f"{base}/lef/ICsprout55_9T{vt}_basic.lef")
                        else:
                            corner = STD_CELL_CORNERS["MAX" if label == "libs" else label]
                            expected.add(f"{base}/liberty/ICsprout55_9T{vt}_{corner}_basic_nldm.lib")
                    self.assertEqual({path for path in paths if not path.startswith("IP/IO/")}, expected)
                    self.assertTrue(any(path.startswith("IP/IO/") for path in paths))

    def test_lit_registration(self):
        for manifest in sorted(REPO.glob("*/ecc.toml")):
            name = manifest.parent.name
            with self.subTest(design=name):
                with (manifest.parent / f"{name}.lit").open(encoding="utf-8") as case:
                    self.assertEqual(case.readline().strip(), f"; REQUIRES: flow-{name}")
        self.assertIn('"export-signoff-csv.sh"', (REPO / "lit.cfg.py").read_text(encoding="utf-8"))


class PrepareTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="mpc66 prepare ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "mpc66_blink"
        shutil.copytree(BLINK, self.root)
        self.manifest = self.root / "project.json"
        self.initial = {"base_design": {"clock": "clk"}, "root_path": str(self.root)}
        write_json(self.manifest, self.initial)
        self.macro = self.root / "macro.json"
        self.record = {
            "contract_version": "mpc66_v1",
            "interface_name": "mpc66-v1",
            "cell_name": "mpc66_blink",
            "macro_path": str(self.macro),
            "resource_id": "mpc:mpc-user-kit",
        }

    def fake_init(self, args, **kwargs):
        stage = Path(args[2])
        self.assertTrue(stage.is_relative_to(self.root))
        self.assertEqual(args[:2], ["/test/ecc", "init"])
        self.assertEqual(
            args[3:],
            [
                "--project-name", "mpc66_blink", "--design-name", "mpc66_blink",
                "--mpc-contract-version", "mpc66_v1", "--mpc-interface", "mpc66-v1",
                "--mpc-cell", "mpc66_blink", "--mpc-macro-json", str(self.macro), "--plain",
            ],
        )
        self.assertEqual(kwargs, {"cwd": self.root, "check": True})
        stage.mkdir()
        write_json(stage / "project.json", {"mpc": self.record})

    def test_promotes_verified_record_and_reconciles_live_project(self):
        def fake_ecc(args, **kwargs):
            if args[1] == "init":
                self.fake_init(args, **kwargs)
            else:
                self.assertEqual(
                    args, ["/test/ecc", "project", "reconcile", "--project", str(self.root), "--plain"]
                )
                self.assertEqual(kwargs, {"cwd": self.root, "check": True})
                self.assertEqual(
                    read_json(self.manifest),
                    {**self.initial, "mpc": self.record, "base_design": {"clock": "clock"}},
                )

        with patch.object(prepare.subprocess, "run", side_effect=fake_ecc) as ecc:
            prepare.main("/test/ecc", self.root)
        self.assertEqual(ecc.call_count, 2)
        self.assertFalse(list(self.root.glob(".mpc66-init-*")))

    def test_rejects_malformed_macro_before_ecc(self):
        valid = read_json(self.macro)
        cases = {
            "syntax": "{",
            "non_object": "[]",
            "interface": json.dumps({**valid, "interface": "mpc66_v1"}),
            "empty_cell": json.dumps({**valid, "cell": "", "top": ""}),
            "top_mismatch": json.dumps({**valid, "top": "wrong"}),
            "missing_sources": json.dumps({**valid, "rtl": {}}),
        }
        self.root.joinpath("src/escape.v").symlink_to(BLINK / "src/mpc66_blink.v")
        for bad_source in (
            None, str(BLINK / "src/mpc66_blink.v"), "../escape.v", "src/escape.v", "src/missing.v"
        ):
            cases[f"source {bad_source}"] = json.dumps(
                {**valid, "rtl": {"sources": ["src/mpc66_blink.v", bad_source]}}
            )
        for label, data in cases.items():
            with self.subTest(case=label), patch.object(prepare.subprocess, "run") as ecc:
                self.macro.write_text(data, encoding="utf-8")
                with self.assertRaises(ValueError):
                    prepare.main("/test/ecc", self.root)
                ecc.assert_not_called()
        self.assertEqual(read_json(self.manifest), self.initial)

    def test_rejects_port_mismatch_before_ecc(self):
        source = self.root / "src/mpc66_blink.v"
        rtl = source.read_text(encoding="utf-8")
        changes = (
            ("[65:0] io_in", "[64:0] io_in"),
            ("output wire [65:0] io_out", "inout wire [65:0] io_out"),
            ("[65:0] io_oe", "[65:0] io_oe, input wire extra"),
            ("endmodule", "inout wire extra;\nendmodule"),
        )
        for old, new in changes:
            with self.subTest(port=new), patch.object(prepare.subprocess, "run") as ecc:
                source.write_text(rtl.replace(old, new), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "five mpc66-v1 ports"):
                    prepare.main("/test/ecc", self.root)
                ecc.assert_not_called()

    def test_rejects_unexpected_staged_record(self):
        self.record["macro_path"] = str(self.root / "other.json")
        with patch.object(prepare.subprocess, "run", side_effect=self.fake_init) as ecc:
            with self.assertRaisesRegex(ValueError, "unexpected mpc66_v1 record"):
                prepare.main("/test/ecc", self.root)
        ecc.assert_called_once()
        self.assertEqual(read_json(self.manifest), self.initial)
        self.assertFalse(list(self.root.glob(".mpc66-init-*")))

    def test_failed_init_propagates_without_promoting(self):
        with patch.object(prepare.subprocess, "run") as ecc:
            ecc.side_effect = subprocess.CalledProcessError(7, ["/test/ecc", "init"])
            with self.assertRaises(subprocess.CalledProcessError) as error:
                prepare.main("/test/ecc", self.root)
        self.assertEqual(error.exception.returncode, 7)
        ecc.assert_called_once()
        self.assertEqual(read_json(self.manifest), self.initial)
        self.assertFalse(list(self.root.glob(".mpc66-init-*")))

    def test_failed_reconcile_propagates(self):
        failure = subprocess.CalledProcessError(8, ["/test/ecc", "project", "reconcile"])

        def fake_ecc(args, **kwargs):
            if args[1] == "init":
                self.fake_init(args, **kwargs)
            else:
                raise failure

        with patch.object(prepare.subprocess, "run", side_effect=fake_ecc) as ecc:
            with self.assertRaises(subprocess.CalledProcessError) as error:
                prepare.main("/test/ecc", self.root)
        self.assertIs(error.exception, failure)
        self.assertEqual(ecc.call_count, 2)
        self.assertFalse(list(self.root.glob(".mpc66-init-*")))


def make_ics55_9t_pdk(root):
    files = {
        "VERSION": "ics55-v2\n",
        "IP/IO/gds/IC055L_GPIO3P3V_CDG_6M_0901.gds": "gds\n",
        "IP/IO/gds/IC055L_PAD_1P6M_5IM_T4M2.gds": "gds\n",
        "prtech/techLEF/N551P6M_ecos.lef": "VERSION 5.8 ;\n",
        "techfile/icsprout55.layermap": "# Synthetic layer map for preflight\n",
        "techfile/itf/ICsprout55_lefdef.map": "# Synthetic LEF/DEF layer map for RCX\n",
    }
    for rc in ("TYP", "RCbest", "RCworst", "Cbest", "Cworst"):
        files[f"techfile/itf/ICsprout55_{rc}.itf"] = "# Synthetic process file\n"
        files[f"techfile/signoff/ICsprout55_{rc}.captab"] = "# Synthetic capacitance table\n"
    # ics55-9t-standard includes both the core and STA NLDM corners.
    for vt in VT_FLAVORS:
        flavor = f"IP/STD_cell/ICsprout55_SC9T_BASIC_{vt}"
        files[f"{flavor}/gds/ICsprout55_9T{vt}_basic.gds"] = "gds\n"
        files[f"{flavor}/lef/ICsprout55_9T{vt}_basic.lef"] = "VERSION 5.8 ;\n"
        for corner in STD_CELL_CORNERS.values():
            files[f"{flavor}/liberty/ICsprout55_9T{vt}_{corner}_basic_nldm.lib"] = (
                f"library(test_{vt}) {{ }}\n"
            )
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


@unittest.skipUnless((ECC_SOURCE / "chipcompiler").is_dir() and UV, "requires ECC checkout and uv")
class LiveMpcCliTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="live mpc cli ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.ecc = self.root / "ecc"
        pdk = self.root / "ics55 9T"
        make_ics55_9t_pdk(pdk)
        self.env = {
            **os.environ,
            "PYTHONPATH": str(ECC_SOURCE),
            "PYTHONDONTWRITEBYTECODE": "1",
            "ECC_PDK_ROOT": str(pdk),
        }
        offline_ecc = [UV, "run", "--offline", "--no-project", "--python", "3.11"]
        for package in ("click", "typer", "pydantic", "pyjson5", "pyyaml", "tomli-w", "rosettakit", "packaging"):
            offline_ecc.extend(["--with", package])
        # This checkout exposes the CLI module as chipcompiler.cli.main.
        offline_ecc.extend(["python", "-m", "chipcompiler.cli.main"])
        self.ecc.write_text(f"#!/bin/sh\nexec {shlex.join(offline_ecc)} \"$@\"\n", encoding="utf-8")
        self.ecc.chmod(0o755)

    def run_command(self, *args, cwd=None):
        result = subprocess.run(
            args, cwd=cwd or self.root, env=self.env, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60,
        )
        self.assertEqual(result.returncode, 0, f"{shlex.join(map(str, args))}\n{result.stdout}")

    def test_mpc66_v1_prepare_and_check(self):
        project = self.root / "mpc66_blink"
        self.run_command(self.ecc, "init", project, "--design-name", "mpc66_blink", "--plain")
        shutil.copytree(BLINK, project, dirs_exist_ok=True)
        self.run_command("bash", "./prepare.sh", self.ecc, cwd=project)
        manifest = read_json(project / "project.json")
        self.assertEqual(manifest["mpc"]["contract_version"], "mpc66_v1")
        self.assertEqual(manifest["mpc"]["interface_name"], "mpc66-v1")
        self.assertEqual(manifest["mpc"]["cell_name"], "mpc66_blink")
        self.assertEqual(manifest["mpc"]["macro_path"], str(project / "macro.json"))
        self.assertEqual(manifest["base_design"]["clock"], "clock")
        self.assertEqual(manifest["base_design"]["frequency_mhz"], 50.0)
        self.run_command(self.ecc, "check", "--project", project, "--plain")

    @unittest.skipUnless(USER_KIT.is_dir(), "requires mpc-user-kit checkout")
    def test_mpc66_v1_loads_real_user_kit_template(self):
        project = self.root / "user project"
        self.run_command(self.ecc, "init", project, "--mpc-interface", "mpc66-v1",
                         "--mpc-root", USER_KIT, "--plain")
        manifest = read_json(project / "project.json")
        self.assertEqual(manifest["mpc"]["contract_version"], "mpc66_v1")
        self.assertEqual(manifest["mpc"]["interface_name"], "mpc66-v1")
        self.assertEqual(manifest["mpc"]["path"], str(USER_KIT.resolve()))
        self.assertEqual(manifest["mpc"]["macro_path"], str((USER_KIT / "macro.json.in").resolve()))
        self.assertEqual(manifest["base_design"]["clock"], "clock")

    def test_legacy_spec_v0_loads_design_and_core_template(self):
        kit = self.root / "legacy kit"
        spec = kit / "spec/spec.json.in"
        spec.parent.mkdir(parents=True)
        template = {"minimum_area": 100}
        write_json(
            spec,
            {
                "resource_id": "mpc:mpc-frame",
                "version": "0.1.0",
                "number": 1,
                "designs": [{"design_name": "frame", "core_template": template}],
            },
        )
        project = self.root / "legacy project"
        self.run_command(
            self.ecc, "init", project, "--mpc-resource-id", "mpc:mpc-frame",
            "--mpc-display-name", "MPC Frame", "--mpc-version", "0.1.0",
            "--mpc-root", kit, "--mpc-design-index", "0", "--plain",
        )
        mpc = read_json(project / "project.json")["mpc"]
        self.assertEqual(mpc["contract_version"], "legacy_spec_v0")
        self.assertEqual(mpc["resource_id"], "mpc:mpc-frame")
        self.assertEqual(mpc["display_name"], "MPC Frame")
        self.assertEqual(mpc["installed_version"], "0.1.0")
        self.assertEqual(mpc["spec_path"], str(spec))
        self.assertEqual(mpc["design"], {"index": 0, "design_name": "frame"})
        self.assertEqual(mpc["core_template"], template)
