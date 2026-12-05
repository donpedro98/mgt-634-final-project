"""Offline launcher tests with temporary inputs. Run python -I test_rebuild_analyses.py."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rebuild_analyses as rebuild


class Launcher(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.out = self.root / "new run"
        capture = redirect_stdout(StringIO())
        capture.__enter__()
        self.addCleanup(capture.__exit__, None, None, None)
        mock = patch.object(subprocess, "run")
        self.launch = mock.start()
        self.addCleanup(mock.stop)

    def args(self, *extra):
        return rebuild.parse(["--out", str(self.out), "--data", str(self.root / "data"),
                              "--itad", str(self.root / "itad"), "--panels", str(self.root / "panels"),
                              "--nl-panel", str(self.root / "demand.parquet"), *extra])

    @staticmethod
    def fixture(path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture", encoding="utf-8")

    def test_saved_policy_dry_run_needs_no_private_inputs(self):
        args = self.args("--steps", "policy", "--saved-moments", "--dry-run")
        jobs, _, steam = rebuild.plan(args)
        self.assertEqual(steam, [])
        self.assertEqual([j.name for j in jobs], ["dynamic_discount"])
        self.assertIn(str(rebuild.RESULTS / "dynamic_discount/moments.json"), jobs[0].command(args))
        rebuild.run(args)
        self.assertFalse(self.out.exists())
        self.launch.assert_not_called()

    def test_reports_all_missing_inputs_before_starting(self):
        self.fixture(self.root / "data/steam/appdetails/_failed_last_run.json")
        with self.assertRaises(ValueError) as err:
            rebuild.run(self.args())
        for name in ("game_month.parquet", "game_day_itad.parquet", "demand.parquet", *rebuild.STEAM_DIRS):
            self.assertIn(name, str(err.exception))
        self.assertFalse(self.out.exists())
        self.launch.assert_not_called()

    def test_protects_reference_and_existing_outputs(self):
        self.out.mkdir()
        for path in (self.out, rebuild.RESULTS / "new", rebuild.SRC / "../results/other"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                rebuild.run(self.args("--steps", "policy", "--saved-moments", "--out", str(path)))
        self.launch.assert_not_called()

    def test_depth_alone_checks_the_scripts_it_imports(self):
        jobs, files, _ = rebuild.plan(self.args("--steps", "depth"))
        self.assertEqual([j.name for j in jobs], ["discount_opt"])
        for script in ("15_saturation.py", "23_itad_event_studies.py", "27_poisson.py"):
            self.assertIn(rebuild.SRC / script, files)

    def test_full_plan_routes_inputs_and_isolates_ppml(self):
        args = self.args("--offline", "--topsellers", str(self.root / "weekly chart.parquet"))
        jobs, files, steam = rebuild.plan(args)
        self.assertEqual([j.name for j in jobs], ["rank_units", "rank_units_u2", "poisson", "poisson_age6",
                                                  "discount_moments", "dynamic_discount", "discount_opt"])
        self.assertIn(self.root / "weekly chart.parquet", files)
        self.assertIn(str(self.out / "discount_moments/moments.json"), jobs[5].command(args))
        self.assertIn(rebuild.RESULTS / "poisson_age6/elasticity_poisson_iv.csv", files)
        for path in files:
            # Never create or modify real project files, even if a fixture is missing.
            if self.root in path.parents:
                self.fixture(path)
        for folder in steam:
            self.fixture(folder / "42.json")
        expected = {j.name: j.outputs for j in jobs}

        def execute(cmd, *, cwd, env, stdout, stderr):
            self.assertEqual(cwd, rebuild.SRC)
            self.assertEqual(cmd[:4], ["uv", "run", "--locked", "--offline"])
            self.assertIn("-I", cmd)
            self.assertIn("utf8", cmd)
            dest = Path(cmd[cmd.index("--out") + 1])
            self.assertEqual(dest.parent, self.out)
            poisson = dest.name.startswith("poisson")
            self.assertEqual("--group" in cmd, poisson)
            group = "ppml" if poisson else "baseline"
            self.assertEqual(Path(env["UV_PROJECT_ENVIRONMENT"]), self.out / ".envs" / group)
            self.assertNotIn("VIRTUAL_ENV", env)
            if poisson:
                self.assertEqual(cmd[cmd.index("--min-age-months") + 1], "6" if dest.name.endswith("6") else "0")
            for name in expected.pop(dest.name):
                self.fixture(dest / name)
            return subprocess.CompletedProcess(cmd, 0)

        self.launch.side_effect = execute
        rebuild.run(args)
        self.assertEqual(expected, {})
        self.assertEqual(len(list((self.out / "logs").glob("*.log"))), 7)

    def test_stops_on_failed_command_and_keeps_log(self):
        self.fixture(self.root / "itad/panels/spells_itad.parquet")
        self.fixture(self.root / "itad/panels/game_week_itad.parquet")
        self.launch.return_value.returncode = 7
        with self.assertRaisesRegex(RuntimeError, "discount_moments exited with 7"):
            rebuild.run(self.args("--steps", "policy"))
        self.launch.assert_called_once()
        self.assertIn("29a_discount_policy_moments.py", (self.out / "logs/discount_moments.log").read_text())

    def test_missing_output_is_not_success(self):
        self.launch.return_value.returncode = 0
        with self.assertRaisesRegex(RuntimeError, "Missing or empty output"):
            rebuild.run(self.args("--steps", "policy", "--saved-moments"))


if __name__ == "__main__":
    unittest.main()
