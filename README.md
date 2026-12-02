# Do Steam Discounts Pay Off? Team package

MGT 634 Empirical Strategy with AI, Yale SOM, Fall 2026.
Team: Megan Ballew, Conor Flanigan, Danny Nguyen, Don-Pedro Ume, Jacob Weisman.
Package built 29 Nov 2026 from the cluster state of 20 Nov 2026. Nothing has changed on the cluster since then.

Final materials are due before class on **Thu 10 Dec**. Presentations are on 10 and 15 Dec, about 15 minutes each, and every member presents.

## What to open first

1. **`slides/steam_discounts_slides.pptx`**: the 15-slide draft deck, with one slide per model (equation, assumption, regression table, chart). Speaker notes hold the extra numbers.
2. **`reports/steam_discounts_models_explained.pdf`**: a 20-page study guide.
   - It explains each of the eight models in plain words, then gives the equation and the regression table.
   - It ends with likely presentation questions and short answers.
3. **`reports/steam_discounts_full_report_v8.pdf`**: the full 40-page technical report the cluster built. It is optional for grading; the slides and the code folder are what we must submit.

## The study in six lines

We matched daily Steam prices for 3,673 games (2019–2026, from IsThereAnyDeal) to Steam's weekly top-100 revenue chart and monthly review counts. Then we estimated:

- **Event study (diff-in-diff):** a publisher's own discount raises the chance of a top-100 week by **+19 pp** (from 7.6%), with no slump afterwards.
- **Revenue payoff:** over four months, between **−1.12 and +0.76 months** of normal revenue. It depends on how many buyers would have paid full price.
- **IV (2SLS):** elasticity **−3.65**, about the same in every price tier. Iteration 1's "cheap games over-discount" result came from the model's functional form.
- **Natural experiment:** Valve's 2022 cool-down cut changed *when* constrained publishers discounted, not how often relative to others.
- **Fixed-effects regression:** a deeper last discount makes the next one work less (−3 pp per 10 points).
- **Nested logit:** discounts don't steal buyers from same-genre rivals (**λ ≈ 0**).
- **Prediction:** a discount's lift is hard to predict (out-of-sample **R² 0.11**).

## Folder map

| Folder | Contents |
|---|---|
| `slides/` | Draft deck (`.pptx` to edit, `.pdf` to view) |
| `reports/` | Study guide, full cluster report v8, original proposal |
| `submission/` | The code and data folder we submit: `README.md` (how to run), `src/` (every script), `results/` (all result tables and figures), `docs/` (decision logs, runbooks, ITAD permission) |
| `RECREATE_WITH_LLM.md` | Give this to your own AI assistant on the SOM cluster to verify our numbers, or rebuild the whole study from raw data |

## Want to recreate it yourself?

Follow Part A of `RECREATE_WITH_LLM.md`:

- **Mode 1 (about 30 minutes)** checks every headline number from the shipped results. No downloads and no ITAD key needed.
- **Mode 2** reruns everything on the cluster from raw data. It takes about 8–10 hours of jobs, and the 2019–2026 part needs your own IsThereAnyDeal API key.

## Before 10 Dec: open items for the team

- **Review the decisions.** Everything decided after Checkpoint G is provisional (logged in `submission/docs/DECISIONS.md`); record any change as a new dated entry.
- **Literature slide:** Kevin asked for related papers using Steam or similar data. Not done yet.
- **Edit the deck together** and assign presenters. Every member must be ready to answer questions on any model.
- **Poisson (PPML) robustness:** not run, because `pyfixest` isn't installed on the cluster. It's optional.
- **The full report** still says "[team names]" on its title line.

## Rules for the data

- IsThereAnyDeal gave permission for academic use in this project. **Do not share the raw ITAD price data** outside the team; our code downloads it with each person's own key.
- Credit IsThereAnyDeal (isthereanydeal.com) as the price source on any slide or page that uses its prices.
- Mendeley data are CC BY 4.0; Steam data come from Steam's public web API.
