# What the Steam results support

Proposed wording for the [ten-slide plan](../docs/analysis_plan.md). Each bold sentence can serve as a slide title. Use the rest for notes and checks. The links point to saved results. The final deck still needs the [team’s replication checks](../CLAUDE.md).

Price source for the 2019–26 analyses below: [IsThereAnyDeal](https://isthereanydeal.com), used with permission. Other inputs include Steam and the [Wannigamage et al. dataset](https://doi.org/10.17632/ycy3sy3vj2.1) (CC BY 4.0). Repeat the relevant credits on each slide that uses those data.

## Slides 1–2 · What we observe

**Discounted games climb the US revenue chart. Whether publishers earn more over four months depends on what buyers paid.** We observe posted prices, reviews, player counts and chart positions. Transactions and profit margins remain unobserved.

- **Rank calibration.** In [401 fully charted game-months across 47 games](../submission/results/rank_units/results.json), the fitted curve implies roughly twice the revenue proxy at rank 11 as at rank 69. The proxy multiplies monthly reviews by the mean posted daily price. The grid estimate is b = 0.39 (game bootstrap SE 0.043). Distinguish the grid estimate from the separate linear slope of −0.43. Explain the bin sizes from [the plotted points](../submission/results/rank_units/binned.csv).
- **Estimated units.** [Valve](https://partner.steamgames.com/doc/store/top_sellers) includes add-ons and in-game spending in Top Sellers revenue. Check historical coverage. Filtering separate DLC entries alone cannot isolate base-game sales. A missing chart week tells us the game fell outside the observed ranks, assuming complete coverage.
- **Mechanical price response.** With a common scale A, log implied units = log A − b × log rank − log price. If rank stays fixed, the implied elasticity is already −1. In the same linear IV specification with identical rows, controls, weights, instruments and price, the implied unit elasticity equals the implied revenue elasticity minus one. Recheck this identity if weekly values are aggregated. Show both responses, the fraction still charted over event time, and review estimates on matched rows. Use the unit result as a sensitivity check since the calibration also uses reviews. The [rank conversion](../submission/results/rank_units_u2/) depends on the assumed rank for uncharted weeks.
- **External evidence.** [Four of five primary disclosures](../submission/results/sales_validation/summary.json) have comparable review lift. Sales and reviews rose in all four. This small, self-selected comparison cannot calibrate a general conversion. See the [related literature](../reports/LITERATURE.md) for other designs.

## Slide 3 · Model 1, chart placement

**Games appear in the US top 100 more often around discounts.** In weeks 0–1 the estimated difference versus controls, relative to week −1, is +19.0 percentage points for publisher discounts and +12.4 for platform sales. The sample requires at least four chart weeks across the study. The publisher pretrend test rejects (p < 0.001). Publishers can choose whether to act when eligible. A fixed-size chart measures relative placement and cannot tell us how total units changed.

Check the [weekly results](../submission/results/itad/event_studies/revenue_rank_summary.csv) at `pooled / top100`, separately by design. Compare the [earlier reference window](../submission/results/itad/event_studies_refwindow/rank_refwindow_summary.csv) and [rule-timed events](../submission/results/rule_timed/rule_timed_summary.csv).

## Slide 4 · Model 2, four-month payoff

**The original Poisson sample shows losses under both price assumptions. After excluding recent launches with known dates, the sign depends on price.** Sum the estimated changes over months 0–3 and express them in months of baseline revenue. Both estimates use reviews to proxy sales. Brackets give 95% game-bootstrap intervals.

| Poisson sample | Price assumption | Relative to months −3 and −2 | Relative to month −1 |
|---|---|---:|---:|
| [Pre-registered, 1,260 treated events](../submission/results/poisson/payoff_ppml.csv) | Mean daily posted price | −2.24 [−2.63, −1.49] | −2.08 [−2.47, −1.03] |
| Same | Deepest monthly discount | −2.76 [−3.04, −2.27] | −2.62 [−2.91, −1.89] |
| [Exploratory, 969 treated events](../submission/results/poisson_age6/payoff_ppml.csv) | Mean daily posted price | +1.22 [0.74, 1.91] | +0.97 [0.34, 1.70] |
| Same | Deepest monthly discount | −0.68 [−1.06, −0.22] | −0.83 [−1.20, −0.40] |

The team added the six-month rule **after seeing the results**. A few recent hits accounted for much of the review volume before discounts. The rule excludes games younger than six months at the start of the event month and keeps games with missing dates. Show both samples. See [Q3–Q5](../submission/docs/DECISIONS.md) and the [age filter counts](../submission/results/poisson_age6/results.json).

Read the `c_ppml_all` rows for `R_upper` and `R_lower`. These fits allow zero-review months. Use `n_treated_units` for the fitted sample and `boot_draws_ok` for successful draws (500 in each row). Round the saved values directly, including −0.83470995 to −0.83.

**Log-OLS comparison.** For 1,079 publisher events in the positive log sample, the price scenarios also give opposite signs.

| Assumed price | Relative to months −3 and −2 | Relative to month −1 |
|---|---:|---:|
| Mean daily posted price | +0.76 [0.54, 1.01] | +1.45 [1.24, 1.65] |
| Mean list price with the month's largest discount applied | −1.12 [−1.28, −0.97] | −0.70 [−0.85, −0.55] |

Use [pooled payoff rows](../submission/results/itad/event_studies/payoff_pretrend_adjusted.csv), baselines `pre_dip_m3_m2` and `ref_m1`. The second price can differ from the observed daily minimum when list prices change. Both rows are scenarios. Avoid “at most” or “at least.” The intervals describe sampling uncertainty within each scenario. The pre-discount dip makes month −1 a favorable comparison in this log fit. Keep this caveat visible on the elasticity slide too.

## Slide 5 · Model 3, price response

**Reviews respond strongly in the baseline model, but the instruments disagree.** The log-price IV elasticity is −3.65. A separate dollar fit gives a price sensitivity parameter of 0.152 per dollar. Hansen’s joint test rejects in both fits (p = 0.0029 and 0.0065, respectively). A strong first stage cannot establish that a discount affects reviews solely through price. Sale visibility and timing are plausible competing channels.

Check [all event months, pooled](../submission/results/itad/event_studies/alpha_by_tier.csv) by `spec`. For the clustered two-instrument fits, verify the returned test distribution before copying the legacy `first_stage_F` label. These statistics are Wald χ²(2). For the clustered single-instrument fits in script 27, the analogous `tsls_first_stage_F` is Wald χ²(1). Check `f.dist` in the fitted model.

With the current-month instrument alone, the Poisson IV log-price estimate is −0.20 in the [original sample](../submission/results/poisson/elasticity_poisson_iv.csv) and −2.25 in the [exploratory sample](../submission/results/poisson_age6/elasticity_poisson_iv.csv). Read `piv_all_months_coef` for `log / D+0`. The next-month instrument gives unstable fits, including multiple roots. Leave it out of policy calculations.

## Slide 6 · Model 4, discount depth

**The dynamic model favors 43–58% off for 14 days, depending on discount fatigue. The depth-only model gives 44%.**

In the [pooled fatigue scenarios](../submission/results/dynamic_discount/fatigue_depth_scale.csv), the baseline (`as_shipped`) favors 43% off with a 34-day gap. With weaker fatigue (`review_clean_spec`), the preferred discount rises to 58% and the gap to 53 days. Both sales last 14 days. These endpoints show sensitivity to the fatigue estimate. The [depth-only calculation](../submission/results/discount_opt/scenarios.csv) holds the sale at seven days and the gap at 31 days. Its baseline logit without fatigue favors 44% off.

**Static comparison.** With rivals fixed, 10 percentage points deeper gives median modeled changes of +5.32% and +7.90% for the dollar and log-price fits. The simulation uses rounded coefficients and changes price on discounted days. It leaves future sales and costs unresolved.

Check [plain logit, move +10](../submission/results/nested_logit/summary_v2/counterfactuals.csv), column `rev_alone_median`. Of 46,974 starting events, 43,946 permit the move under the simulation and 43,927 also fall within support. That is 93.51% of all events or 99.96% of feasible events. Multiply the full event count (the −10 row) by `share_inside_support` to recover the supported count. See the [simulation code](../submission/src/nl_06_implications.py).

## Slide 7 · Models 6 and 7, repeat sales and rivals

**Chart lift tends to be smaller after a deep discount and larger after a longer gap.** Across 22,207 weekly events, 10 points deeper last time corresponds to 3.01 percentage points less lift (SE 0.28 points). Going from 30 to 60 days corresponds to +5.16 points. These are associations. The frequency finding varies with the outcome and specification.

Check [all_events, top100_lift_wk0_1](../submission/results/saturation_v2/saturation_results.csv). Multiply the previous-depth coefficient and SE by 1,000 and the gap coefficient by 100 × log(61/31). Show the estimation count for each outcome.

**We find little evidence of extra substitution within the chosen genres.** [N3, row 1_main](../submission/results/nested_logit/n3/results.csv) gives λ = −0.027 [−0.096, 0.042] for 1,077 treated events. The point estimate fails the nesting restriction. Even λ = 0 permits switching between products. The model cannot determine whether other games from the same publisher lost sales. Keep the secondary rival instrument in backup with its uncertainty and timing convention.

## Slide 8 · Model 5, the 2022 rule change

**We see no clear differential increase in discount days.** The estimate is −0.071 days per month (SE 0.217) for 154 previously constrained games versus 1,308 others. Groups were defined using prior gaps and already followed different trends (p < 0.001). A policy effect remains uncertain.

Check [all, discount_days](../submission/results/itad/cooldown/did_summary.csv). Distinguish discount days from starts or lift per sale. For any timing graphic, inspect the [gap histogram](../submission/results/itad/cooldown/gap_hist_by_halfyear.csv). State the time bin and gap range. Avoid claiming short gaps disappeared or that the modal gap jumped directly from 28 to 30 days. Check the 27-day boundary against the actual comparison before labeling counts.

## Slides 9–10 · Caveats and action

Show one row each for placement, payoff, elasticity and policy, with the sensitivity or failed assumption beside the estimate. For publishers, propose testing depth and spacing against a no-sale option with transaction revenue and follow-up sales. For Valve, compare market-wide outcomes under alternative calendars. One game gaining rank cannot establish a platform gain.

## Backup · Model 8, first-week player lift

**The forecast improves on the training mean but underpredicts the Summer 2020 sale.** The validation-selected average scores 0.181 mean absolute error versus 0.260 in [1,142 cases](../submission/results/prediction_v2/summary.json), on the log scale. R² is 0.225. Actual minus predicted averages +0.096 log units. State when discount depth is known. Forecasts using realized depth require that input at prediction time. Earlier work already examined this sale, limiting generalization to new sales.

Check [average and train_mean](../submission/results/prediction_v2/test_scores.csv) and the [feature timing audit](../submission/results/prediction_v2/feature_availability.csv). Keep the validation choice and existing test scores frozen. Label exponentiated mean log lift as a geometric summary.

## Final pass

Allow about 90 seconds per main slide for 15 minutes speaking and five minutes of questions. Put the presenter, source row, units, sample and caveat in the notes. Check every claim against a fresh run and the decision log. Keep the independent README-only replication separate. Confirm credits, remove stale paths and inspect the rendered deck using the [slide guide](SLIDE_DESIGN.md).

## Review notes, 5 December 2026

These are proposed checks for future work. They leave the [agreed plan](../docs/analysis_plan.md) intact.

- **Payoff.** Compare the deepest-discount proxy with the actual daily minimum on identical rows. Report how many observations change and repeat the game bootstrap.
- **Calendar.** Check whether the gap bins include exactly 27 intervening days. Test month boundaries and both historical rule changes. Compare the rival instrument’s first eligible day with the convention in the event study.
- **Feasibility.** Apply the rules in force on each date. For a proposed sale, check [Valve’s discount guide](https://partner.steamgames.com/doc/marketing/discounts), including regional price floors, launch restrictions and price increases. Distinguish designated seasonal offers from custom discounts that happen to overlap them.
- **Revenue.** Compare each candidate with no sale over the same horizon. Account for later purchases and possible switching among a publisher’s titles. Adding the entire four-month payoff to immediate lift would count the first response twice. Show nearby schedules and how results change with carryover assumptions.
