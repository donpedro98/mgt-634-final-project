# Do Steam Discounts Pay Off?

MGT 634 Empirical Strategy with AI, Yale SOM, Fall 2026. Team Rocket: Megan Ballew, Conor Flanigan, Danny Nguyen, Don-Pedro Ume, Jacob Weisman.

This repository is the team's shared workspace. It starts from the package of 29 Nov 2026, whose results were computed on 20 Nov 2026. Treat it as a baseline: the analysis can change if we find better approaches.

Final materials are due before class on **Thu 10 Dec**. Presentations are on 10 and 15 Dec, about 15 minutes each, and every member presents.

## Setup (do this once, before you work on the project)

We use **Python 3.11**, managed by **uv**, on our own computers. Do not use `pip`, `conda` or `venv`; uv replaces all three and makes sure everyone runs the same package versions.

1. **Install Git** if you don't have it (macOS: `xcode-select --install`; Windows: [git-scm.com](https://git-scm.com/downloads), which also gives you Git Bash).
2. **Install uv** ([docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/)):
   - macOS or Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh` (or `brew install uv`)
   - Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
   - Close and reopen your terminal, then check with `uv --version`.
3. **Clone the repository** (accept the GitHub invitation first; the repository is private):
   ```bash
   git clone https://github.com/donpedro98/mgt-634-final-project.git
   cd mgt-634-final-project/submission
   ```
4. **Create the environment:** `uv sync`. You don't need to install Python yourself: uv downloads Python 3.11 if you don't have it and installs the exact package versions in `uv.lock`.
5. **Check it works:**
   ```bash
   cd src
   uv run python -I -c "import pandas, linearmodels, statsmodels, sklearn; print('ok')"
   ```

Run every script from `submission/src/` with `uv run python -I <script>.py ...`. `submission/README.md` lists the pipeline in order. On Windows, run the `.sh` helper scripts from Git Bash.

To add a package, run `uv add <package>` inside `submission/` and commit the changed `pyproject.toml` and `uv.lock` together, so everyone gets it on their next `uv sync`.

## Working together on GitHub

- **Before you start,** run `git pull` to get everyone's latest changes, then `uv sync` in case the environment changed.
- **Work on a branch** for anything bigger than a typo: `git switch -c <your-name>/<topic>`. Push it with `git push -u origin <branch>` and open a pull request so someone else can look before it goes into `main`.
- **Commit the code, not the data.** `.gitignore` already keeps out raw downloads, parquet panels, run outputs (`output/`, `logs/`) and the ITAD key. If `git status` shows a large data file, don't commit it.
- **Never change a result by hand.** Change the script, rerun it into a new `--out` folder, and log the decision in `submission/docs/DECISIONS.md` as a new dated entry.

## What to open first

1. **`slides/steam_discounts_slides.pptx`**: the 15-slide draft deck, with one slide per model (equation, assumption, regression table, chart). Speaker notes hold the extra numbers.
2. **`reports/steam_discounts_models_explained.pdf`**: a 20-page study guide.
   - It explains each of the eight models in plain words, then gives the equation and the regression table.
   - It ends with likely presentation questions and short answers.
3. **`reports/steam_discounts_full_report_v8.pdf`**: the full 40-page technical report, built by `07_build_report_v2.py`. It is optional for grading; the slides and the code folder are what we must submit.

## The study in seven lines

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
| `reports/` | Study guide, full report v8, original proposal |
| `submission/` | The code and data folder we submit: `README.md` (how to run), `pyproject.toml` and `uv.lock` (the environment), `src/` (every script), `results/` (all result tables and figures), `docs/` (decision logs, runbooks, ITAD permission) |
| `RECREATE_WITH_LLM.md` | Give this to your own AI assistant to verify our numbers, or rebuild the whole study from raw data |

## Want to recreate it yourself?

Follow Part A of `RECREATE_WITH_LLM.md`:

- **Mode 1 (about 30 minutes)** checks every headline number from the shipped results. No downloads and no ITAD key needed, and it runs on any laptop.
- **Mode 2** reruns everything from raw data. It takes about 8–10 hours, mostly rate-limited downloads, plus about 8 GB of disk. Some estimation steps were given 32–64 GB of memory when the team first ran them, so they may not fit on a laptop. The 2019–2026 part needs your own IsThereAnyDeal API key.

## Before 10 Dec: open items for the team

- **Review the decisions.** Everything decided after Checkpoint G is provisional (logged in `submission/docs/DECISIONS.md`); record any change as a new dated entry.
- **Literature slide:** Kevin asked for related papers using Steam or similar data. Not done yet.
- **Edit the deck together** and assign presenters. Every member must be ready to answer questions on any model.
- **Poisson (PPML) robustness:** not run yet. `uv sync --group ppml` installs `pyfixest`, which it needs. It's optional.
- **The full report** still says "[team names]" on its title line.

## Rules for the data

- IsThereAnyDeal gave permission for academic use in this project. **Do not share the raw ITAD price data** outside the team; our code downloads it with each person's own key. Keep this repository private.
- Credit IsThereAnyDeal (isthereanydeal.com) as the price source on any slide or page that uses its prices.
- Mendeley data are CC BY 4.0; Steam data come from Steam's public web API.
