"""Rerun the newer estimates from local panels and the documented shipped inputs.

Run from submission/src, for example:
  python -I rebuild_analyses.py --out output/rebuild1 --dry-run
  python -I rebuild_analyses.py --out output/rebuild2 --steps policy --saved-moments

This runs the existing estimators with their original defaults. It does not
download study data, refit upstream models, draw charts or verify numerical
agreement. Step 30 still reads the shipped age-restricted Poisson coefficient.
"""
import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import shlex
import subprocess
import sys


SRC = Path(__file__).resolve().parent
RESULTS = SRC.parent / "results"
STEPS = ("rank", "u2", "poisson", "policy", "depth")
STEAM_DIRS = ("review_histograms", "review_histograms_2026-11-20",
              "appdetails", "appdetails_nl_2026-11-20")


def absolute(value):
    return Path(value).expanduser().resolve()


def parse(argv):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", required=True, type=absolute, help="new local folder for results, logs and environments")
    p.add_argument("--steps", nargs="+", choices=STEPS, default=STEPS, help="default: all")
    p.add_argument("--data", type=absolute, default=SRC.parent / "data", help="folder containing steam/")
    p.add_argument("--panels", type=absolute, default=SRC / "output/panels_v2", help="folder containing game_month.parquet")
    p.add_argument("--itad", type=absolute, default=SRC / "output/itad", help="folder containing panels/ and the weekly chart")
    p.add_argument("--topsellers", type=absolute, help="override the weekly chart file for rank")
    p.add_argument("--nl-panel", type=absolute, default=SRC / "output/nested_logit/panel/demand_month.parquet")
    p.add_argument("--saved-moments", action="store_true", help="reuse shipped policy moments instead of running 29a")
    p.add_argument("--dry-run", action="store_true", help="print plan and check input paths without writing or running uv")
    p.add_argument("--offline", action="store_true", help="also prohibit uv from downloading Python or packages")
    a = p.parse_args(argv)
    if a.saved_moments and "policy" not in a.steps:
        p.error("--saved-moments requires the policy step")
    return a


@dataclass
class Job:
    name: str
    script: str
    args: list
    outputs: tuple
    ppml: bool = False

    def environment(self, out):
        return out / ".envs" / ("ppml" if self.ppml else "baseline")

    def command(self, a):
        uv = ["uv", "run", "--locked"]
        if a.offline:
            uv.append("--offline")
        if self.ppml:
            uv.extend(["--group", "ppml"])
        args = ["python", "-I", "-X", "utf8", "-u", self.script, *self.args, "--out", a.out / self.name]
        return uv + list(map(str, args))


def plan(a):
    """Collect external inputs separately from intermediates produced in this run."""
    jobs = []
    files = {SRC.parent / "pyproject.toml", SRC.parent / "uv.lock"}
    steam = []
    panels = a.itad / "panels"
    events = RESULTS / "itad/event_studies"
    saturation = RESULTS / "saturation_v2/saturation_results.csv"
    itad = ["--itad", a.itad]
    raw = [*itad, "--data", a.data]
    if "rank" in a.steps:
        chart = a.topsellers or a.itad / "topsellers_2019_2026.parquet"
        files.update([a.panels / "game_month.parquet", chart])
        jobs.append(Job("rank_units", "25_rank_to_units.py",
                        ["--panels", a.panels, "--topsellers", chart], ("results.json", "binned.csv")))
    if "u2" in a.steps:
        reference = events / "revenue_rank_summary.csv"
        files.update([panels / "game_week_itad.parquet", panels / "game_day_itad.parquet",
                      panels / "spells_itad.parquet", panels / "sale_windows_itad.csv", reference])
        jobs.append(Job("rank_units_u2", "28_rank_units_event_study.py", [*itad, "--reference", reference],
                        ("summary.json", "units_event_study_summary.csv", "units_iv_elasticity.csv",
                         "coefs_units.csv", "reproduction_top100.csv")))
    if {"poisson", "depth"}.intersection(a.steps):
        files.update([panels / "game_month_itad.parquet", panels / "spells_itad.parquet",
                      panels / "sale_windows_itad.csv", events / "alpha_events_by_month_all_event_months.csv"])
        steam = [a.data / "steam" / name for name in STEAM_DIRS]
    if "poisson" in a.steps:
        files.add(events / "payoff_events_by_month.csv")
        for name, age in (("poisson", "0"), ("poisson_age6", "6")):
            jobs.append(Job(name, "27_poisson.py", [*raw, "--min-age-months", age],
                            ("results.json", "payoff_ppml.csv", "elasticity_poisson_iv.csv",
                             "coefs_payoff_ppml.csv", "bootstrap_draws_payoff.csv", "bootstrap_draws_iv.csv"),
                            ppml=True))
    if "policy" in a.steps:
        files.update([events / "alpha_by_tier.csv", events / "coefs_rank_publisher.csv",
                      events / "coefs_payoff.csv", saturation])
        if a.saved_moments:
            moments = RESULTS / "dynamic_discount/moments.json"
            files.add(moments)
        else:
            files.update([panels / "spells_itad.parquet", panels / "game_week_itad.parquet"])
            jobs.append(Job("discount_moments", "29a_discount_policy_moments.py",
                            [*itad, "--results", RESULTS], ("moments.json",)))
            moments = a.out / "discount_moments/moments.json"
        jobs.append(Job("dynamic_discount", "29_dynamic_discount.py", ["--results", RESULTS, "--moments", moments],
                        ("results.json", "scenarios.csv", "path_depth.csv", "path_gap.csv",
                         "bootstrap_draws.csv", "fatigue_depth_scale.csv")))
    if "depth" in a.steps:
        files.update([a.nl_panel, events / "alpha_by_tier.csv", saturation,
                      RESULTS / "poisson_age6/elasticity_poisson_iv.csv"])
        jobs.append(Job("discount_opt", "30_discount_depth_robustness.py", [*raw, "--nl-panel", a.nl_panel],
                        ("results.json", "scenarios.csv", "depth_paths.csv", "iteration.csv", "bootstrap.csv")))
    # Some estimators import earlier scripts directly from disk.
    if {"u2", "poisson", "depth"}.intersection(a.steps):
        files.add(SRC / "23_itad_event_studies.py")
    if "depth" in a.steps:
        files.update([SRC / "27_poisson.py", SRC / "15_saturation.py"])
    files.update(SRC / job.script for job in jobs)
    return jobs, files, steam


def nonempty(path):
    return path.is_file() and path.stat().st_size > 0


def check(out, files, steam):
    errors = []
    if out == RESULTS.resolve() or RESULTS.resolve() in out.parents:
        errors.append("Never write into submission/results.")
    if out.exists():
        errors.append(f"Choose a fresh --out. Already exists: {out}")
    for path in sorted(files):
        if not nonempty(path):
            errors.append(f"Missing or empty input: {path}")
    for folder in steam:
        if not any(p.stem.isdigit() and nonempty(p) for p in folder.glob("*.json")):
            errors.append(f"No numbered Steam JSON files in {folder}")
    if errors:
        raise ValueError("\n".join(errors))


def run(a):
    jobs, files, steam = plan(a)
    for job in jobs:
        print(f"UV_PROJECT_ENVIRONMENT={job.environment(a.out)}")
        print(shlex.join(job.command(a)), flush=True)
    check(a.out, files, steam)
    if a.dry_run:
        print("Input paths checked. No models or dependency checks ran.")
        return

    a.out.mkdir(parents=True, exist_ok=False)
    # Keep local paths, logs and derived data out of Git even with a custom destination.
    (a.out / ".gitignore").write_text("*\n", encoding="utf-8")
    logs = a.out / "logs"
    logs.mkdir()
    for job in jobs:
        # Script 23 changes estimators if pyfixest is importable. Never reuse
        # the caller's environment or install the PPML group in the baseline.
        env = os.environ.copy()
        env.pop("VIRTUAL_ENV", None)
        env["UV_PROJECT_ENVIRONMENT"] = str(job.environment(a.out))
        cmd = job.command(a)
        log = logs / (job.name + ".log")
        print(f"Running {job.name}. See {log}", flush=True)
        with log.open("x", encoding="utf-8") as stream:
            print(f"UV_PROJECT_ENVIRONMENT={job.environment(a.out)}", file=stream)
            print(shlex.join(cmd), file=stream, flush=True)
            result = subprocess.run(cmd, cwd=SRC, env=env, stdout=stream, stderr=subprocess.STDOUT)
        if result.returncode:
            raise RuntimeError(f"{job.name} exited with {result.returncode}. See {log}")
        for filename in job.outputs:
            path = a.out / job.name / filename
            if not nonempty(path):
                raise RuntimeError(f"Missing or empty output {path}. See {log}")
    print(f"Finished writing {a.out}. Compare estimates with submission/results before using them.")


if __name__ == "__main__":
    try:
        run(parse(None))
    except (OSError, RuntimeError, ValueError) as exc:
        sys.exit(str(exc))
