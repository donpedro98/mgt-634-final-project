# Analysis plan to 10 Dec 2026

Written 2 Dec 2026 after Kevin's feedback on the project. Owners and dates are proposals: change them in a pull request.

## What Kevin said

> It would be better to get downloads instead of reviews and/or players. There are several academic papers that use similar data, perhaps some focus on Steam too. Have AI search and also search scholar.google.com.

## What it changes

Valve does not publish game-level downloads or units. We observe chart placement, review counts and posted prices. We propose a rank-based unit proxy, following work on book and app ranks. See the [slide evidence guide](../slides/EVIDENCE.md) for model results, their limits and the checks to make before presenting them. Price source for 2019–26: [IsThereAnyDeal](https://isthereanydeal.com), used with permission.

Commercial "copies sold" data (Gamalytic; VG Insights, now Sensor Tower) were considered and not chosen: both vendors say their estimates are built largely from review counts, so they would mostly repackage our current outcome, review-based estimates cannot see discounts, and a licence would likely bar putting the data in this public repository. SteamSpy's owner counts became unreliable after Valve made game libraries private by default in 2018. Steam's weekly chart stops at about rank 100 (a test request for ranks 101 to 200 returned one row), so the chart cannot be extended.

**To confirm with Kevin:** that rank-based unit estimates are the kind of downloads data he meant.

## The 10 slides

| # | Slide | Content |
|---|---|---|
| 1 | Question | Should publishers discount, how deep and how often? Should Valve change its rules? |
| 2 | How sales are measured, and the literature | Why a simple regression misleads; ranks to units; where our study fits among related papers |
| 3 | Do discounts sell? | Event study on estimated units (top sellers) and the top-100 chance; rule-timed check |
| 4 | Do they pay off? | Four-month payoff scenarios, alternative comparison months and Poisson sensitivity |
| 5 | How price-sensitive are buyers? | Review elasticity, instrument disagreement and sensitivity to estimator and sample |
| 6 | What discount is optimal? | Static scenarios and what a dynamic schedule would require |
| 7 | Discount fatigue and spacing | Previous depth, recency and uncertainty about substitution within genres |
| 8 | Valve’s 2022 rule change | Group comparisons, failed pretrend test and possible synthetic control |
| 9 | What could be wrong | Robustness table |
| 10 | Recommendations | For publishers and for Valve |

Backup slides for Q&A: the nested logit details, the prediction model, and the Iteration 1 player results.

## Analyses, in priority order

Each analysis gets its own branch and pull request (see `README.md`).

### 1. Ranks to estimated units (course: demand estimation; validation)

1. Fit how revenue falls with rank. Under a power law, revenue = A × rank^(−b); Liebowitz and Zentner (2024) show the log-log line is often curved, so also fit a quadratic in log rank.
2. **Calibrate b with public data.** Assume that each game’s reviews per sale are stable over time and its average daily posted price tracks the average transaction price. Then reviews times that posted-price measure proxy for revenue up to a game factor. Use game and month effects. Check sensitivity to curvature and background reviews.
3. **Set the level A** only for statements in dollars or copies, from public sales disclosures and the reviews-to-sales multiplier (about 30 to 60 units per review, an industry rule of thumb). Elasticities and percentage effects need only b.
4. Divide inferred revenue by a clearly defined posted-price measure to obtain a unit proxy. Explain how changing add-on revenue, timing and missing chart weeks affect it.
5. Compare the Model 1 and 3 results across chart-implied revenue, inferred units and reviews on the same rows. Dividing by price embeds a negative price response. See the [algebra and proposed checks](../slides/EVIDENCE.md). Record sample effects before choosing a chart-coverage rule.

Caveat: a week outside the top 100 is not zero sales, only below rank 100. The units outcome exists only for charted weeks, so restrict to events where the game stays charted, or model the cut-off.

### 2. Poisson estimation (course: session 17, log 2SLS vs Poisson IV)

Use a separate Poisson environment (`uv sync --group ppml`) for payoff and elasticity checks that allow zero-review months. Keep the baseline environment for the original fits. Hansen’s J rejects in both baseline equations (p = 0.0065 for dollars and 0.0029 for log price). Report the instruments separately, including failed or ambiguous fits. Label any age rule chosen after looking at results as exploratory and show the original sample too.

### 3. Dynamic discount optimization (course: session 21 price optimization; Dec 3 objective functions and constraints)

Proposed checks for [issue #15](https://github.com/donpedro98/mgt-634-final-project/issues/15). Li, Huang and Sinha (2020) provide a [mobile promotion example](https://doi.org/10.1287/isre.2020.0928). The team still needs to choose the horizon, policy scenarios and empirical support before estimating a schedule.

1. **Define the objective.** Compare total modeled publisher revenue over the same horizon, including a no-sale option and follow-up months. Specify what happens at the horizon. Keep costs separate unless observed. Avoid counting the initial response twice by adding the entire four-month payoff on top of contemporaneous lift. A chart probability change needs a defensible translation before it enters a revenue objective.
2. **Separate dates and rules.** Reconstruct historical schedules with the rules in force at the time. For prospective schedules, [Valve’s discount guide](https://partner.steamgames.com/doc/marketing/discounts) checked 3 Dec 2026 gives a general 10–95% range, 1–14 days and a 30-day cooldown. Respect currency price floors. Mark any narrower cap as a modeling choice. Only designated seasonal offers get the discount cooldown exception. Release and price-increase cooldowns still apply. Exclude launches unless modeling their special rules. Qualify feasibility where regional prices are missing.
3. **Test boundaries.** Document whether the clock counts complete days between inclusive sale endpoints. Check 26/27/28 and 29/30/31 intervening days, month ends, historical transitions and official versus custom seasonal offers. Reconcile the rival instrument’s date convention with the gap measures. Verify zero change, a binding price floor and an infeasible candidate.
4. **Show how choices move.** Keep separate scenarios for the baseline fit, stable single-instrument estimates and any reviewed exploratory Poisson fit. Compare no carryover with explicitly assumed timing effects. Keep failed solutions out. Use joint game resampling where possible to preserve covariance. Label independent parameter ranges as sensitivity exercises. Report nearby schedules and how often the boundary wins. If rankings reverse, show what drives the reversal.

Points from the Session 21 lecture on price optimization to build in:

- **The elasticity moves with the price.** Under logit demand, a deeper discount changes shares and so the elasticity. Re-evaluate it at each candidate price and iterate (price → shares → elasticity → price) until the optimum settles, rather than holding −3.65 fixed. Report the number of steps and check the curvature around the optimum.
- **Other titles can lose sales.** A near-zero nesting estimate leaves ordinary substitution possible. Compare a single-title scenario against an explicit diversion assumption for other games from the publisher.
- **Today against tomorrow.** The lecture's point is that the profit-optimal price today can cost growth later. Discount fatigue and the four-month payoff are our measures of that cost, so show the revenue given up at each step away from the short-run optimum, not only the optimum itself.
- **Separate game and platform objectives.** A change in one title’s demand can reflect switching. A platform recommendation needs a market-wide counterfactual.

### 4. Optional: synthetic control for the 2022 rule change (course: session 14)

The DiD fails its pre-trend test. Build a synthetic version of the 154 constrained games from the 1,308 others on the pre-period path, with placebo tests, as in session 14's `sc_newhaven.py`.

## Data access

Analyses 1, 2 and 4 need the game-level panels, which are not in this repository. They were built on the SOM cluster; Danny, please confirm they are still there and share them privately with the team (for example on Yale Box). **Never commit them**: the repository is public and ITAD's terms forbid sharing raw prices outside the team. The rank download and the slope calibration for 2019–20 need only public data (Steam's chart, Steam review histograms, Mendeley prices), so they can start now.

## Literature

Found by web search and AI; read each paper before citing it.

| Paper | Relevance |
|---|---|
| Chevalier and Goolsbee (2003), *Quantitative Marketing and Economics* | Sales ranks converted to quantities to estimate elasticities |
| Garg and Telang (2013), *MIS Quarterly* | Inferring app downloads from public ranks, calibrated with public data |
| Liebowitz and Zentner (2024), *Journal of Economics & Management Strategy* | Limits of rank-based estimates; a nonlinear fix |
| Ghose and Han (2014), *Management Science* | App demand from downloads; a 50% discount maximizes revenue for paid apps |
| Li, Huang and Sinha (2020), *Information Systems Research* | Demand model, then optimal promotion schedule for paid apps |
| Nair (2007), *Quantitative Marketing and Economics* | Forward-looking buyers and video game pricing |
| Dana and Williams (2022), *Marketing Science* | Intertemporal price discrimination |
| [Jeong, Cho and Chung](https://doi.org/10.1177/10591478261421045), *Production and Operations Management* | Steam sales rose during an Epic giveaway week in a synthetic-control comparison |
| Reimers, Riedl and Waldfogel (2025), NBER WP 33401 | Steam ownership and usage data for 50,000 consumers |
| Lin et al. (2018), *Empirical Software Engineering* | Steam reviews with SteamSpy owner counts and discounts |
| "Endogenous Consumer Reviews and Promotion Incentives" (working paper) | Steam Summer Sale event study; elasticity about −2.2 |

**Google Scholar** blocks automated searches, so a team member should run these by hand and check the "Cited by" lists of Garg and Telang (2013), Ghose and Han (2014) and Nair (2007):

- `"Steam" "video games" discount sales`
- `"sales rank" downloads demand estimation`
- `"temporary price discount" digital goods demand`
- `forward-looking consumers "video game" pricing`

## Timeline

| When | What |
|---|---|
| 2–3 Dec | Email Kevin to confirm the units approach. Danny confirms the panels. Ranks-to-units calibration starts (Don-Pedro). |
| By 5 Dec | Analyses 1–3 merged through reviewed pull requests. Literature read and the slide 2 table chosen. |
| 6–7 Dec | 10-slide deck finalized. |
| 8–9 Dec | Rehearse; every member presents. |
| 10 Dec | Materials due before class. |

Talk length: 20 minutes per group including 5 for Q&A, as the syllabus says (team decision, 3 Dec 2026). That leaves about 15 minutes for the 10 slides, so about 90 seconds a slide.
