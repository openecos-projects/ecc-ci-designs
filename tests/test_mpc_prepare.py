"""Test fresh macro handoff and failures without invoking physical-design tools."""

import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch


MPC = Path(__file__).resolve().parents[1] / "mpc"
SPEC = importlib.util.spec_from_file_location("mpc_prepare", MPC / "prepare.py")
prepare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare)


class MacroHandoffTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="mpc test ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "mpc"
        shutil.copytree(MPC, self.root, ignore=shutil.ignore_patterns("__pycache__"))

    def core_outputs(self, project):
        workspace = project / "default"
        (workspace / "home").mkdir(parents=True)
        (workspace / "home/flow.json").write_text(
            json.dumps(
                {
                    "steps": [
                        {
                            "name": "harden",
                            "directory": "35_harden_ecc",
                            "state": "Success",
                            "checklist_status": {"blocked": False},
                        }
                    ]
                }
            )
        )
        output = workspace / "35_harden_ecc/output"
        output.mkdir(parents=True)
        for extension in ("lef", "lib"):
            (output / f"{project.name}_harden.{extension}").write_text("macro view\n")
        models = []
        model_root = output / "timing_models"
        for corner, temperature, rc in sorted(prepare.SCENARIOS):
            directory = model_root / corner / rc
            directory.mkdir(parents=True)
            paths = {}
            for field, suffix in (("path", ""), ("min_path", "_min")):
                path = directory / f"{project.name}{suffix}.lib"
                path.write_text("timing model\n")
                paths[field] = str(path.relative_to(model_root))
            models.append(
                {"corner": corner, "temperature": temperature, "rc_corner": rc, **paths}
            )
        manifest = model_root / "manifest.json"
        manifest.write_text(json.dumps({"schema_version": 2, "models": models}))
        return manifest

    def fake_ecc(self, args, **kwargs):
        project = Path(args[args.index("--project") + 1])
        if args[1] == "run":
            self.core_outputs(project)
        elif args[1:3] == ["signoff", "export"]:
            Path(args[args.index("--output") + 1]).write_text("signoff archive\n")
        elif args[1:3] == ["param", "apply"]:
            for name in prepare.CORES:
                self.assertTrue(
                    (self.root / "cores" / name / "signoff.tar.gz").is_file()
                )
            self.applied = {}
            for index, value in enumerate(args):
                if value == "--set":
                    key, raw = args[index + 1].split("=", 1)
                    self.applied[key] = json.loads(raw) if raw.startswith("[") else raw
        else:
            self.fail(f"Unexpected ECC invocation: {args}")
        return subprocess.CompletedProcess(args, 0)

    def test_handoff_waits_for_all_exports_and_matches_scenarios(self):
        config = tomllib.loads((self.root / "ecc.toml").read_text())
        with patch.object(prepare.subprocess, "run", side_effect=self.fake_ecc):
            prepare.main("/test/ecc", self.root)
        values = json.loads((self.root / "macro_handoff.json").read_text())
        self.assertEqual(values, self.applied)
        base = config["pdk"]["overrides"]
        for field, extension in (("lefs", "lef"), ("libs", "lib")):
            expected = base[field] + [
                str(
                    self.root
                    / "cores"
                    / name
                    / "default/35_harden_ecc/output"
                    / f"{name}_harden.{extension}"
                )
                for name in prepare.CORES
            ]
            self.assertEqual(values[f"pdk.{field}"], expected)
        selected = [group for group in values["sta.liberty"] if "min_path" in group]
        self.assertEqual(len(selected), 13)
        worst = {"Cworst", "RCworst"}
        all_rc = worst | {"Cbest", "RCbest"}
        expected_rc = {
            ("MAX", 125): worst,
            ("WCL", -40): worst,
            ("TYP", 25): {"TYPICAL"},
            ("MIN", -40): all_rc,
            ("ML", 125): all_rc,
        }
        actual_rc = {}
        bases = {group["corner"]: group for group in config["params"]["sta"]["liberty"]}
        for group in selected:
            corner = group["corner"]
            rc = group.get("rc_corner", "TYPICAL")
            actual_rc.setdefault((corner, group["temperature"]), set()).add(rc)
            self.assertEqual(group["temperature"], bases[corner]["temperature"])
            for field, suffix in (("path", ""), ("min_path", "_min")):
                base_paths = bases[corner]["path"] if field == "path" else []
                self.assertEqual(
                    group[field],
                    base_paths
                    + [
                        str(
                            self.root
                            / "cores"
                            / name
                            / "default/35_harden_ecc/output/timing_models"
                            / corner
                            / rc
                            / f"{name}{suffix}.lib"
                        )
                        for name in prepare.CORES
                    ],
                )
        self.assertEqual(actual_rc, expected_rc)

    def test_rejects_mismatched_base_temperature(self):
        config = tomllib.loads((self.root / "ecc.toml").read_text())
        liberty = config["params"]["sta"]["liberty"]
        ml = next(group for group in liberty if group["corner"] == "ML")
        ml["temperature"] = -40
        handoff = {}
        for name in prepare.CORES:
            project = self.root / "cores" / name
            self.core_outputs(project)
            handoff[name] = prepare.macro_outputs(project)
        with self.assertRaisesRegex(RuntimeError, "ML: expected temperature 125"):
            prepare.handoff_parameters(config, handoff, self.root)

    def test_failed_core_blocks_top_configuration(self):
        def fail_one(args, **kwargs):
            if "case2_alu" in args[args.index("--project") + 1] and args[1] == "run":
                return subprocess.CompletedProcess(args, 1)
            return self.fake_ecc(args, **kwargs)

        with patch.object(prepare.subprocess, "run", side_effect=fail_one):
            with self.assertRaisesRegex(RuntimeError, "top blocked.*case2_alu"):
                prepare.main("/test/ecc", self.root)
        self.assertFalse(hasattr(self, "applied"))
        self.assertFalse((self.root / "macro_handoff.json").exists())

    def test_existing_workspace_is_not_reused(self):
        (self.root / "cores/case1_counter/default").mkdir()
        with patch.object(prepare.subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "fresh project"):
                prepare.main("/test/ecc", self.root)
            run.assert_not_called()

    def test_rejects_missing_min_model(self):
        project = self.root / "cores/case1_counter"
        manifest = self.core_outputs(project)
        models = json.loads(manifest.read_text())["models"]
        (manifest.parent / models[0]["min_path"]).unlink()
        with self.assertRaises(FileNotFoundError):
            prepare.macro_outputs(project)

    def test_rejects_incomplete_scenarios(self):
        project = self.root / "cores/case1_counter"
        manifest = self.core_outputs(project)
        document = json.loads(manifest.read_text())
        document["models"].pop()
        manifest.write_text(json.dumps(document))
        with self.assertRaisesRegex(RuntimeError, "unexpected timing scenarios"):
            prepare.macro_outputs(project)

    def test_rejects_external_macro_model(self):
        project = self.root / "cores/case1_counter"
        manifest = self.core_outputs(project)
        document = json.loads(manifest.read_text())
        external = self.root / "old.lib"
        external.write_text("old macro\n")
        document["models"][0]["path"] = str(external)
        manifest.write_text(json.dumps(document))
        with self.assertRaisesRegex(RuntimeError, "external macro output"):
            prepare.macro_outputs(project)


if __name__ == "__main__":
    unittest.main()
