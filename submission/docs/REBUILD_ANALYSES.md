# Rerun the newer analyses from local data

Run these commands from `submission/src/` with Python 3.11 and [uv](https://docs.astral.sh/uv/) available. If Python is available only through uv, replace the initial `python` with `uv run --no-sync python` after the usual project setup.

## Try it with just the repository

```sh
python -I rebuild_analyses.py --steps policy --saved-moments --out output/policy1
```

This reruns the joint discount policy model from the shipped estimates and moments. Compare `output/policy1/dynamic_discount/scenarios.csv` with [the saved scenarios](../results/dynamic_discount/scenarios.csv). The pooled recommendation should be 43% off for 14 days with 34 days between sales. The [slide guide](SLIDE_REPLICATION.md) explains the comparisons and sensitivity cases.

## Run all five analyses

With the prepared inputs below, the full command is

```sh
python -I rebuild_analyses.py --out output/rebuild1
```

Add `--dry-run` first to list the commands and check input paths without starting a fit or creating the destination. This checks file presence, not sample coverage, contents or package availability. Add `--offline` if uv already has the locked packages and Python cached. The analyses never download study data or need an API key.

Use a **new output directory** for each real run. Keep it under the ignored `output/` tree. Each job writes its own tables and a log under `logs/`. The runner stops on a failed command or missing expected output. Keep partial runs for diagnosis and retry with a fresh name. The two Poisson fits include the full bootstraps and can take substantially longer than the other steps.

To run just the rank analyses, add `--steps rank u2`. You can supply absolute paths or paths relative to your working directory. The defaults below assume the [standard project layout](../README.md).

| Step | Local inputs | Output folders |
| --- | --- | --- |
| `rank` | `--panels output/panels_v2` containing `game_month.parquet`, plus the weekly chart at `output/itad/topsellers_2019_2026.parquet` (override with `--topsellers`) | `rank_units` |
| `u2` | ITAD daily and weekly panels, spells and sale windows | `rank_units_u2` |
| `poisson` | ITAD monthly panel, spells, sale windows and Steam files | `poisson` and `poisson_age6` |
| `policy` | ITAD weekly panel and spells for step 29a, or `--saved-moments` to skip 29a | `discount_moments` when computed, then `dynamic_discount` |
| `depth` | ITAD monthly panel, spells, sale windows, Steam files and `--nl-panel output/nested_logit/panel/demand_month.parquet` | `discount_opt` |

Set `--itad` to the directory containing `panels/` and the weekly chart (default `output/itad`). Set `--data` to the parent of `steam/` (default `../data`). Use the original authorized snapshots, including both review histogram folders and both appdetails folders. Missing release dates can affect the age restriction. Keep private inputs, logs and outputs local.

## What a successful run establishes

The runner executes the existing scripts with their standard settings. It keeps separate locked baseline and Poisson environments under the destination’s `.envs/` so installing the optional estimator cannot change a baseline fit. It leaves the project's working environment alone.

The jobs reproduce the individual published specifications. They still read the reference tables under `submission/results/`. In particular, step 29 uses saved upstream coefficients and step 30 reads the shipped age-restricted Poisson elasticity even when you rerun Poisson in the same invocation. Step 29 uses newly computed moments unless you select the saved ones. Changing an upstream estimate requires a separate analysis of how to propagate it.

Compare the new tables against the corresponding saved results before quoting them. Check sample sizes and convergence alongside estimates. A successful exit confirms that the jobs wrote the expected files. It does not certify numerical agreement. For raw panel preparation, simulations, figures and the deck, follow the [pipeline](../README.md) and [slide guide](SLIDE_REPLICATION.md).

For example, after the public run above, compare the entire scenario table, allowing for small floating-point differences. Run this from `submission/src/` with the project environment installed.

```sh
uv run --locked --no-sync python -I -c "import pandas as p; p.testing.assert_frame_equal(p.read_csv('output/policy1/dynamic_discount/scenarios.csv'), p.read_csv('../results/dynamic_discount/scenarios.csv'), rtol=1e-6, atol=1e-8)"
```

The comparison exits silently on a match. If it fails, inspect the differing rows and the run log before using the new estimates. To test the runner itself without private data or model fits, run `python -I test_rebuild_analyses.py`.
