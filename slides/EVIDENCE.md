# What the Steam results support

Proposed wording for the [ten-slide plan](../docs/analysis_plan.md). Each bold sentence can serve as a slide title. Use the rest for notes and checks. The links point to saved results. The final deck still needs the [team’s replication checks](../CLAUDE.md).

Price source for the 2019–26 analyses below: [IsThereAnyDeal](https://isthereanydeal.com), used with permission. Other inputs include Steam and the [Wannigamage et al. dataset](https://doi.org/10.17632/ycy3sy3vj2.1) (CC BY 4.0). Repeat the relevant credits on each slide that uses those data.

## Slides 1–2 · What we observe

**Discounted games climb the US revenue chart. Whether publishers earn more over four months depends on what buyers paid.** We observe posted prices, reviews, player counts and chart positions. Transactions and profit margins remain unobserved.

- **Rank calibration.** In [401 fully charted game-months across 47 games](../submission/results/rank_units/results.json), the fitted curve implies roughly twice the revenue proxy at rank 11 as at rank 69. The proxy multiplies monthly reviews by the mean posted daily price. The grid estimate is b = 0.39 (game bootstrap SE 0.043). Label the downward line a guide at −0.39. The separate linear fit has slope −0.43. Explain the bin sizes from [the plotted points](../submission/results/rank_units/binned.csv).
- **Estimated units.** [Valve](https://partner.steamgames.com/doc/store/top_sellers) includes add-ons and in-game spending in Top Sellers revenue. Check historical coverage. Filtering separate DLC entries alone cannot isolate base-game sales. A missing chart week tells us the game fell outside the observed ranks, assuming complete coverage.
- **Mechanical price response.** With a common scale A, log implied units = log A − b × log rank − log price. If rank stays fixed, the implied elasticity is already −1. In the same linear IV specification with identical rows, controls, weights, instruments and price, the implied unit elasticity equals the implied revenue elasticity minus one. Recheck this identity if weekly values are aggregated. Show both responses, the fraction still charted over event time, and review estimates on matched rows. Use the unit result as a sensitivity check since the calibration also uses reviews.
- **External evidence.** [Four of five primary disclosures](../submission/results/sales_validation/summary.json) have comparable review lift. Sales and reviews rose in all four. This small, self-selected comparison cannot calibrate a general conversion. See the [related literature](../reports/LITERATURE.md) for other designs.

## Slide 3 · Model 1, chart placement

**Games appear in the US top 100 more often around discounts.** In weeks 0–1 the estimated difference versus controls, relative to week −1, is +19.0 percentage points for publisher discounts and +12.4 for platform sales. The sample requires at least four chart weeks across the study. The publisher pretrend test rejects (p < 0.001). Publishers can choose whether to act when eligible. A fixed-size chart measures relative placement and cannot tell us how total units changed.

Check the [weekly results](../submission/results/itad/event_studies/revenue_rank_summary.csv) at `pooled / top100`, separately by design. Compare the [earlier reference window](../submission/results/itad/event_studies_refwindow/rank_refwindow_summary.csv) and [rule-timed events](../submission/results/rule_timed/rule_timed_summary.csv).

## Slide 4 · Model 2, four-month payoff

**The estimated payoff changes sign across price assumptions.** For 1,079 publisher events in the positive log sample, sum estimated proportional changes over months 0–3. Units are months of baseline revenue proxy. Brackets show 95% game-bootstrap intervals.

| Assumed price | Relative to months −3 and −2 | Relative to month −1 |
|---|---:|---:|
| Mean daily posted price | +0.76 [0.54, 1.01] | +1.45 [1.24, 1.65] |
| Mean list price with the month's largest discount applied | −1.12 [−1.28, −0.97] | −0.70 [−0.85, −0.55] |

Use [pooled payoff rows](../submission/results/itad/event_studies/payoff_pretrend_adjusted.csv), baselines `pre_dip_m3_m2` and `ref_m1`. The second price can differ from the observed daily minimum when list prices change. Both rows are scenarios. Avoid “at most” or “at least.” The intervals describe sampling uncertainty within each scenario. The pre-discount dip makes month −1 a favorable comparison. Keep this caveat visible on the elasticity slide too.

If adding [the Poisson analysis](https://github.com/donpedro98/mgt-634-final-project/pull/16), align reference months and display the original specification alongside any exploratory age rule. Identify zero handling, missing release dates, sample counts and successful draws. Do not pick a cutoff based on the payoff sign.

## Slide 5 · Model 3, price response

**Reviews respond strongly in the baseline model, but the instruments disagree.** The log-price IV elasticity is −3.65. A separate dollar fit gives a price sensitivity parameter of 0.152 per dollar. Hansen’s joint test rejects in both fits (p = 0.0029 and 0.0065, respectively). A strong first stage cannot establish that a discount affects reviews solely through price. Sale visibility and timing are plausible competing channels.

Check [all event months, pooled](../submission/results/itad/event_studies/alpha_by_tier.csv) by `spec`. For the clustered two-instrument fits, verify the returned test distribution before copying the legacy `first_stage_F` label. These statistics are Wald χ²(2). Show single-instrument diagnostics separately. Flag ambiguous or failed solutions and exclude them from policy inputs.

## Slide 6 · Model 4, discount depth

**A deeper discount raises modeled monthly revenue under two static scenarios.** With rivals fixed, 10 percentage points deeper gives median modeled changes of +5.32% and +7.90% for the dollar and log-price fits. The simulation uses rounded coefficients and changes price on discounted days. It leaves future sales and costs unresolved.

Check [plain logit, move +10](../submission/results/nested_logit/summary_v2/counterfactuals.csv), column `rev_alone_median`. Of 46,974 starting events, 43,946 permit the move under the simulation and 43,927 also fall within support. That is 93.51% of all events or 99.96% of feasible events. Recompute for each direction. See the [optimizer proposal](../docs/analysis_plan.md#3-dynamic-discount-optimization-course-session-21-price-optimization-dec-3-objective-functions-and-constraints) before making a schedule recommendation.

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

**The forecast improves on the training mean but underpredicts the Summer 2020 sale.** The validation-selected average scores 0.181 mean absolute error versus 0.260 in 1,142 cases, on the log scale. R² is 0.225. Actual minus predicted averages +0.096 log units. State when discount depth is known. Forecasts using realized depth require that input at prediction time. Earlier work already examined this sale, limiting generalization to new sales.

Check [average and train_mean](../submission/results/prediction_v2/test_scores.csv) and the [feature timing audit](../submission/results/prediction_v2/feature_availability.csv). Keep the validation choice and existing test scores frozen. Label exponentiated mean log lift as a geometric summary.

## Final pass

Allow about 90 seconds per main slide for 15 minutes speaking and five minutes of questions. Put the presenter, source row, units, sample and caveat in the notes. Check every claim against a fresh run and the decision log. Keep the independent README-only replication separate. Confirm credits, remove stale paths and inspect the rendered deck using the [slide guide](SLIDE_DESIGN.md).

## Follow-up checks before changing the models

These are exploratory diagnostics. Keep the published estimates in place until the team chooses a rule and independently repeats the relevant check.

- In Model 2, the lower price proxy combines a list price and the deepest monthly discount. Compare that with the minimum observed daily price by game and month from script 22. Joining those minima to the original positive payoff stack gave 2,174 differences larger than half a cent in 116,900 rows. Requiring positive values throughout again left 116,753 rows. The pre-dip lower payoff moved from about −1.120 to −1.109. Compare both rules on identical rows and rerun the game bootstrap before citing this.
- In Model 5, check the exact inequality in the gap bins. The short-gap count misses 70 gaps of exactly 27 days in the review calculation. Inspect shorter gaps after the change as well. Recount by half-year from the gap histogram before making a blanket statement about compliance.
- In Model 7, compare the first eligible day in the rival instrument with the full intervening days counted in Models 1 and 5. Moving eligibility one day later in the secondary specification changed the eligibility month for 2,103 of 63,910 custom spells. The rival estimate moved from 0.138 to 0.147 and its first-stage statistic from about 261 to 172. Repeat with a spell ending near month-end and test both rule transitions. The main estimate does not use this instrument.

These checks use the team's local panels and the specifications in scripts 23, 24 and nl_05_event_nested_logit. They are review observations for follow-up, outside the saved reference tables. Price source is IsThereAnyDeal (isthereanydeal.com), used with permission.
