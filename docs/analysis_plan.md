# Analysis plan to 10 Dec 2026

Written 2 Dec 2026 after Kevin's feedback on the project. Owners and dates are proposals: change them in a pull request.

## What Kevin said

> It would be better to get downloads instead of reviews and/or players. There are several academic papers that use similar data, perhaps some focus on Steam too. Have AI search and also search scholar.google.com.

## What it changes

Valve does not publish downloads or unit sales for Steam games, so any "copies sold" figure is an estimate. We will **convert Steam's weekly revenue ranks into estimated units**, the approach the literature uses when sales are not public (Chevalier and Goolsbee 2003 for Amazon book ranks; Garg and Telang 2013 for app-store downloads). We already have the weekly US top-100 revenue chart for every week from 2019 to 2026, and ITAD's daily prices turn estimated revenue into estimated units.

Commercial "copies sold" data (Gamalytic; VG Insights, now Sensor Tower) were considered and not chosen: both vendors say their estimates are built largely from review counts, so they would mostly repackage our current outcome, review-based estimates cannot see discounts, and a licence would likely bar putting the data in this public repository. SteamSpy's owner counts became unreliable after Valve made game libraries private by default in 2018. Steam's weekly chart stops at about rank 100 (a test request for ranks 101 to 200 returned one row), so the chart cannot be extended.

**To confirm with Kevin:** that rank-based unit estimates are the kind of downloads data he meant.

## The 10 slides

| # | Slide | Content |
|---|---|---|
| 1 | Question | Should publishers discount, how deep and how often? Should Valve change its rules? |
| 2 | How sales are measured, and the literature | Why a simple regression misleads; ranks to units; where our study fits among related papers |
| 3 | Do discounts sell? | Event study on estimated units (top sellers) and the top-100 chance; rule-timed check |
| 4 | Do they pay off? | Payoff bounds, estimated with Poisson |
| 5 | How price-sensitive are buyers? | IV elasticity on estimated units next to the review-based −3.65; Poisson IV |
| 6 | What discount is optimal? | Static model says "deeper"; dynamic optimum under Steam's rules |
| 7 | Discount fatigue and spacing | Depth and recency effects; no business stealing within genre (λ ≈ 0) as one line |
| 8 | Valve's 2022 rule change | Natural experiment; synthetic control if time allows |
| 9 | What could be wrong | Robustness table |
| 10 | Recommendations | For publishers and for Valve |

Backup slides for Q&A: the nested logit details, the prediction model, and the Iteration 1 player results.

## Analyses, in priority order

Each analysis gets its own branch and pull request (see `README.md`).

### 1. Ranks to estimated units (course: demand estimation; validation)

1. Fit how revenue falls with rank. Under a power law, revenue = A × rank^(−b); Liebowitz and Zentner (2024) show the log-log line is often curved, so also fit a quadratic in log rank.
2. **Calibrate the slope b with public data only**, in the spirit of Garg and Telang (2013): within a game, monthly reviews are proportional to units (the reviews-per-sale ratio is a game constant absorbed by game fixed effects), so monthly reviews × price paid tracks revenue up to a game constant. Regress it on the game's ranks that month with game and month fixed effects.
3. **Set the level A** only for statements in dollars or copies, from public sales disclosures and the reviews-to-sales multiplier (about 30 to 60 units per review, an industry rule of thumb). Elasticities and percentage effects need only b.
4. Estimated units = estimated revenue ÷ price paid (ITAD daily prices).
5. Rerun Model 1 (event study) and Model 3 (IV elasticity) on log estimated units. Agreement with −3.65 supports the review-based results; disagreement is a finding.

Caveat: a week outside the top 100 is not zero sales, only below rank 100. The units outcome exists only for charted weeks, so restrict to events where the game stays charted, or model the cut-off.

### 2. Poisson estimation (course: session 17, log 2SLS vs Poisson IV)

Rerun the payoff (Model 2) with fixed-effects Poisson (`uv sync --group ppml` installs `pyfixest`) so zero-review months stay in, and the elasticity as a Poisson IV adapted from session 17's `poisson_iv.py`. Show the just-identified estimate from each instrument, since Hansen's J rejects (p 0.006).

### 3. Dynamic discount optimization (course: session 21 price optimization; Dec 3 objective functions and constraints)

Combine the elasticity (gain now), discount fatigue (−3 pp per 10 points of previous depth), the gain from longer gaps, and the pre-discount dip into a revenue function, and solve for depth and spacing under Steam's rules: discounts of 10% to 90%, at least 28 days between discounts (30 in our data from 2023), at most 14 days per custom discount, seasonal sales exempt. Bootstrap from the standard errors for a range. Runs from the shipped results. Precedent: Li, Huang and Sinha (2020) optimize promotion schedules for paid apps and find shorter, more frequent promotions raise lifetime revenue by about 10%.

Points from the Session 21 lecture on price optimization to build in:

- **The elasticity moves with the price.** Under logit demand, a deeper discount changes shares and so the elasticity. Re-evaluate it at each candidate price and iterate (price → shares → elasticity → price) until the optimum settles, rather than holding −3.65 fixed. Report the number of steps and check the curvature around the optimum.
- **Sales a discount takes from the publisher's own other games** count against it. The nested logit finds no stealing within a genre (λ ≈ 0), which supports optimizing each game on its own. State that as an assumption on the slide, since a publisher's games could still compete across genres.
- **Today against tomorrow.** The lecture's point is that the profit-optimal price today can cost growth later. Discount fatigue and the four-month payoff are our measures of that cost, so show the revenue given up at each step away from the short-run optimum, not only the optimum itself.
- **For Valve, a platform-wide sale is not one game's discount.** Buyers trade between games when every price falls, so a platform elasticity overstates what one game gains (the lecture's Expedia example). Keep game-level and platform-level recommendations separate (inference for our setting).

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
| Jeong, Cho and Chung (2026), *Production and Operations Management* | Epic Games Store giveaways raised Steam sales; synthetic control |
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
