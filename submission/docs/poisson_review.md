# Why the six-month answer changed on Windows

Review of #16 at `bc2c25a`. Prices come from [IsThereAnyDeal](https://isthereanydeal.com), used with permission. Reviews and release dates come from Steam.

## What to do first

Use `27_poisson_fix.py` for new runs. It checks the release files before applying the age rule and starts the original estimator with UTF-8 forced on every platform. It leaves the original scripts and reference tables intact. Calling the original script directly still needs `python -I -X utf8` and manual input checks.

Some Steam descriptions contain characters the default Windows reader cannot decode. The original reader catches the error and treats the game as having no release date. The age rule deliberately keeps undated games. That lets recent launches back in and reverses the upper payoff. In the reviewed archive, 1,153 metadata files failed CP1252 decoding. All decoded as UTF-8. The check also rejects malformed records and unparseable nonblank dates so we can inspect them before deciding how to proceed.

| Run | Upper payoff | Lower payoff | Discount-month elasticity |
| --- | ---: | ---: | ---: |
| All eligible games | −2.076 | −2.619 | −0.197 |
| Six months with the Windows decoding failure | −1.868 | −2.481 | −0.387 |
| Six months with UTF-8 | +0.965 | −0.835 | −2.248 |
| Six months, additionally excluding unknown dates as a sensitivity check | +0.960 | −0.839 | −2.241 |

Payoff is the four-month change in months of normal proxy revenue relative to the month before the discount. The two columns use different price assumptions. Elasticity describes review counts. Use the Windows row only to diagnose the error.

## Reproduce it

Keep the team's private inputs local. Under `submission/data/steam/` put both review histogram folders and both release folders, `appdetails/` and `appdetails_nl_2026-11-20/`. The smaller handoff lacks the latter two. They are under `steam_data/steam/` in the full archive. Keep the supplied ITAD panels under `submission/src/output/itad/panels/`. No fresh price download is required.

Run `uv sync --locked --group ppml` in `submission/`. From `submission/src/`, use fresh output names each time.

```sh
uv run --group ppml python -I -X utf8=0 27_check_dates.py
uv run --group ppml python -I 27_poisson_fix.py --data ../data --min-age-months 6 --boot-payoff 0 --boot-iv 0 --out output/q_check6
uv run --group ppml python -I 27_review_checks.py
uv run --group ppml python -I -X utf8 27_review_checks.py --data ../data
```

The first check uses invented files. The second should recover the UTF-8 row. The third checks the simulation comparison below. The fourth prints aggregate sensitivity, sample counts, concentration and solver checks. Save its console output locally for the review record. The extra exclusions are diagnostic scenarios only.

For full intervals, run the second command twice with fresh destinations, omit both bootstrap flags, and omit the age flag for the full sample. Compare `payoff_ppml.csv` (column `c_ppml_all`), `elasticity_poisson_iv.csv` (log, D+0), and `results.json` to the corresponding files under `../results/poisson/` and `../results/poisson_age6/`. Regenerate both figures with `27b_poisson_charts.py --all <full folder> --age <six-month folder>` under the same interpreter. Keep the baseline environment separate because installing pyfixest changes script 23's estimator.

The independent full runs of the original estimator with correct decoding matched all 1,000 payoff draw rows and 400 headline elasticity draws within numerical tolerance (absolute 1e-8 plus relative 1e-6). Both figures reproduced. The new launcher was separately checked on the short six-month run. It does not alter the statistical reporting below.

## Changes to discuss before presenting

1. **Name the sample precisely.** Say “Exclude known launches under six months.” Q3 was chosen after seeing the data. Show the original sample alongside it. Of 24,913 retained game/event pairs, 3,620 have unknown dates before all-zero removal. Of the 20,319 effective payoff pairs, 762 have unknown dates. The corresponding Windows pre-fit unknown count was 6,505. In the six-month elasticity run, 1,311 treated events before filtering become 1,011 after age filtering and 984 after removing all-zero histories. Label the stages separately in the output and charts.
2. **Explain the reversal.** Young games contribute about 80% of treated reviews in the preceding month, versus 35% for controls. Launch declines can look like discount effects. Removing just the ten highest-volume treated games still gives −1.563 upper payoff. Excluding known launches younger than three, nine or twelve months gives +0.638, +1.181 and +1.138. The lower scenario remains negative. These are exploratory point checks. At nine and twelve months one payoff group loses an arm. Show the original result even if the team focuses on established games.
3. **Make concentration reproducible.** Ranking 1,279 treated game/event pairs by month −1 reviews gives 54.1% and 85.2% for the largest 13 and 128. Q2 reports 41% and 82%. Please specify the original ranking, period and denominator or use the calculation printed by the check. Treat this as an unresolved definition difference.
4. **Keep month +1 diagnostic.** Starting the six-month log solver at −6.416, zero and five gives −18.695, +0.976 and +6.212, all with tiny equation errors. The original script tries one start. Correct Q1.3's nearest-root description. Save distinct solutions and suppress intervals for failed point estimates. In the unrestricted dollar D+1 row the point failed, yet the table gives an interval from 13 of 200 draws. Two unrestricted D+1 convergence flags changed on rerun. All jointly converged estimates agreed. Label those unstable rows before anyone uses the tables downstream.
5. **Correct the simulation comparison.** The Poisson check passes against a true elasticity of −3. The comparison in 27a drops individual zero months and then uses a shortcut requiring complete panels. Keeping only games positive throughout each event, as in the real comparison, gives means −2.956 and −2.953 over the same 20 simulations. Revise Q1.5's 15% claim. This leaves the actual balanced 2SLS estimates unchanged.
6. **Show uncertainty on slides 4 and 5.** Distinguish price scenarios from confidence intervals. Round directly from the tables. The full lower interval ends at −1.89 and the full log D+0 interval ends at +0.14. The latter includes zero. Compare against the same single instrument when discussing the method change. Discount visibility and delayed reviews can change reviews independently of price. A successful simulation cannot establish the real-world assumption. For #15, test both samples as scenarios and keep the no-discount option.

The original decisions remain in [Q0–Q4](DECISIONS.md). This review proposes wording and follow-up tests. It does not choose a new headline, change the study sample, or replace the separate README-only replication.
