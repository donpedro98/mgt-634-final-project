# Do Steam Discounts Pay Off?

MGT 634 Empirical Strategy with AI, Yale SOM, Fall 2026. Team Rocket: Megan Ballew, Conor Flanigan, Danny Nguyen, Don-Pedro Ume, Jacob Weisman.

This repository is the team's shared workspace. It starts from the package of 29 Nov 2026, whose results were computed on 20 Nov 2026. Treat it as a baseline: the analysis can change if we find better approaches.

Final materials are due before class on **Thu 10 Dec**. Presentations are on 10 and 15 Dec: 20 minutes per group, including 5 minutes of Q&A (the syllabus), and every member presents.

## Setup (do this once, before you work on the project)

We use **Python 3.11**, managed by **uv**, on our own computers. Do not use `pip`, `conda` or `venv`; uv replaces all three and makes sure everyone runs the same package versions.

1. **Install Git** if you don't have it (macOS: `xcode-select --install`; Windows: [git-scm.com](https://git-scm.com/downloads), which also gives you Git Bash).
2. **Install uv** ([docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/)):
   - macOS or Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh` (or `brew install uv`)
   - Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
   - Close and reopen your terminal, then check with `uv --version`.
3. **Clone the repository** (accept the GitHub invitation first, so you can push branches):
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

`main` holds the reviewed version of the project. Nobody commits to it directly: every change goes through a branch and a pull request that a teammate reviews.

1. **Claim a task on the [project board](https://github.com/users/donpedro98/projects/1) before you start any work on it** ("Tasks and owners" lists every task, its owner, status and due date; "By status" shows the same tasks as columns). A task is claimed when it has an assignee or its status is **In progress**.
   - **Check first.** If a task is claimed, it belongs to that person: pick another one. If you want to help with it or split it, comment on its issue and wait until the owner agrees.
   - **Claim it before you write any code, slides or text.** Open the card, click **⋯ → Convert to issue** and choose this repository so it gets an issue number, assign it to yourself and set its status to **In progress**.
   - **If your work isn't on the board yet** (a new analysis, a check, a write-up), add a card and claim it first, so others can see it. Reviewing an open pull request doesn't need a card.
   - **If you stop working on a task,** unassign yourself and set it back to **Todo** so someone else can pick it up.

   On 4 Dec two of us built the same analysis at the same time because one of us didn't check the board first. Claiming takes a minute and saves a day.
2. **Start from the latest `main`** and make a branch named after you and the topic:
   ```bash
   git switch main
   git pull
   git switch -c megan/literature-slide
   cd submission && uv sync      # in case the environment changed
   ```
3. **Do the work** (analysis, slides, write-ups) and commit as you go:
   ```bash
   git status                    # check that no data files are listed
   git add <files>
   git commit -m "Add literature slide with five Steam pricing papers"
   ```
4. **Push the branch and open a pull request** into `main`:
   ```bash
   git push -u origin megan/literature-slide
   gh pr create                  # or use the "Compare & pull request" button on GitHub
   ```
   The description opens with our template. Fill in what changed, how to check it and any judgment calls, then tick the author checklist.
   If the pull request finishes a task on the board, write `Closes #<issue number>` in "What this changes" (for example `Closes #14`). The task then moves to **In review** when the pull request opens, and to **Done** when it merges; GitHub closes the issue for you.
5. **Review.** GitHub automatically asks every other member to review (`.github/CODEOWNERS`), so they get an email. At least one other member must look at the change and either **approve** it or **request changes**. The reviewer pulls the branch (`git fetch && git switch <branch>`), runs the commands under "How to check it", and ticks each box in the reviewer checklist by editing the description.
6. **Merge** once it is approved and the **PR checklist** status is green. It stays pending (yellow) until every box in the description is ticked; it only turns red if the description is missing the checklists. If new commits are pushed during review, it unticks the reviewer checklist and GitHub dismisses the approval, so the reviewer checks the new code too.
7. After merging, delete the branch, then `git switch main && git pull` before starting the next piece of work.

**Getting emails.** You are emailed about a pull request when you are asked to review it (every new one, through `CODEOWNERS`) and then about every comment and review on it. To also hear about everything else in the repository, click **Watch → All Activity** at the top of the repository page. If emails still don't arrive, check that **Email** is ticked for "Participating, @mentions and custom" under GitHub Settings → Notifications.

Rules to keep in mind:

- **Claim before you start.** Check the board, and claim the task (assign yourself, In progress) before you begin. Never start on a task someone else has claimed.
- **Commit the code, not the data.** `.gitignore` already keeps out raw downloads, parquet panels, run outputs (`output/`, `logs/`) and the ITAD key. If `git status` shows a large data file, don't commit it.
- **Never change a result by hand.** Change the script, rerun it into a new `--out` folder, and log the decision in `submission/docs/DECISIONS.md` as a new dated entry.
- **You can't approve your own pull request.** Ask someone else.

## Using an AI assistant

The course expects us to use AI tools. `CLAUDE.md` holds the rules for any AI coding assistant working in this repository (Claude Code reads it automatically; with other tools, tell the assistant to read it first). It covers uv, the data rules, how to verify the shipped numbers, how to rerun the study from raw data, the reference numbers to compare against, and the branch and pull request rules. When the team agrees a new rule, add it to the "Team rules" section of `CLAUDE.md` through a pull request.

**Working with the assistant.** These habits come from the course's Session 9 guide to reproducible analysis with an AI agent:

- **Give it the question and the context:** what you are trying to answer, and which files describe the data (`submission/README.md`, `submission/docs/DECISIONS.md`). It can't infer how the data were collected from the numbers alone.
- **Ask it to report before it fixes:** "List every problem you find and how many rows each touches; don't change anything yet." You make the judgment calls; if you don't, it makes them for you, often without saying so.
- **One change at a time:** change, run, look at the numbers, then the next change.
- **Ask for a plan before a large change, and read it.** Afterwards, ask what it did: "Which rows did that remove, and why?"
- **Start a fresh session when the task changes** or the conversation gets long. The project's state lives in files, so nothing is lost.
- **Use a separate agent for an independent check:** a review of a script against `DECISIONS.md`, or a replication that follows the README with no other information. Read its report critically; agents state mistakes as confidently as findings.

To check every headline number yourself (about 30 minutes, no downloads, any laptop), open Claude Code in the repository and ask it to follow "Verifying the shipped results" in `CLAUDE.md`. A full rerun from raw data takes about 8–10 hours plus about 8 GB of disk, and the 2019–2026 part needs your own IsThereAnyDeal API key. Some estimation steps were given 32–64 GB of memory when the team first ran them, so they may not fit on a laptop.

## What to open first

1. **Ten-slide presentation.** Once the deck merges, use the [PowerPoint on main](https://github.com/donpedro98/mgt-634-final-project/blob/main/slides/steam_discounts_presentation.pptx) or the [PDF on main](https://github.com/donpedro98/mgt-634-final-project/blob/main/slides/steam_discounts_presentation.pdf).
   - Until then, open the December 5 review copy in [PowerPoint](https://github.com/donpedro98/mgt-634-final-project/blob/6ef1b3049851964e1c5b1193caa4d9c7612a8271/slides/steam_discounts_presentation.pptx) or [PDF](https://github.com/donpedro98/mgt-634-final-project/blob/6ef1b3049851964e1c5b1193caa4d9c7612a8271/slides/steam_discounts_presentation.pdf). The PDF was exported from PowerPoint. The team still needs to confirm speakers, check the final fonts and refresh the export after any edits ([#28](https://github.com/donpedro98/mgt-634-final-project/issues/28)).
   - The [slide replication guide](submission/docs/SLIDE_REPLICATION.md) maps the estimates to saved tables and explains how to rebuild the deck. The older 15-slide `steam_discounts_slides.pptx` is historical.
2. **`reports/steam_discounts_models_explained.pdf`**: a 20-page study guide.
   - It explains each of the eight models in plain words, then gives the equation and the regression table.
   - It ends with likely presentation questions and short answers.
3. **`reports/steam_discounts_full_report_v8.pdf`**: the full 40-page technical report, built by `07_build_report_v2.py`. It is optional for grading; the slides and the code folder are what we must submit.

## What the presentation estimates

[IsThereAnyDeal](https://isthereanydeal.com/) mapped 3,673 games for 2019–2026. Of these, 3,648 had nonempty price histories. We linked prices to Steam's weekly top-100 revenue chart and monthly reviews. Samples vary by analysis. See the [slide guide](submission/docs/SLIDE_REPLICATION.md) for files, assumptions and calculations.

- **Sales.** The estimated chance of a top-100 week rises by 19 percentage points during the first two weeks of publisher-timed discounts. Pre-trends complicate causal interpretation.
- **Payoff.** The pre-registered Poisson analysis finds a loss under both price assumptions. In the later restriction to games at least six months old, the bounds span −0.83 to +0.97 months of normal revenue relative to month −1.
- **Elasticity.** The pooled review-based IV estimate is −3.65. Estimates using inferred units depend on how we convert chart ranks to revenue.
- **Discount policy.** The pooled model that chooses discount depth, duration and spacing favors about 43% off. The preferred discount ranges from 43% to 58% across the selected estimates of how a deeper sale affects the next one ([D3.4](submission/docs/DECISIONS.md)). Holding timing fixed, the depth-only model favors 44% with the review elasticity and 33% with the Poisson elasticity.
- **Valve's rule.** Sale timing shifted. The comparison shows no detectable relative frequency change, and the groups already differed in their trends.
- **Fatigue.** A ten-point deeper previous discount predicts about three percentage points less top-100 lift.
- **Nested logit.** The within-genre estimate is near zero and fails the nesting check.
- **Prediction.** The validation-selected average explains about 22% of test variation in first-week player lift in the 2019–20 study.

## Folder map

| Folder | Contents |
|---|---|
| `slides/` | Draft deck (`.pptx` to edit, `.pdf` to view) and `SLIDE_DESIGN.md`, the rules every slide follows: read it before you touch the deck |
| `reports/` | Study guide, full report v8, original proposal |
| `submission/` | The code and data folder we submit: `README.md` (how to run), `pyproject.toml` and `uv.lock` (the environment), `src/` (every script), `results/` (all result tables and figures), `docs/` (decision logs, runbooks, ITAD permission) |
| `submission/style/` | The chart style every exhibit uses (McKinsey look from the course; see `CLAUDE.md`, "Charts") |
| `docs/` | Team planning documents, starting with `analysis_plan.md` (what we run before 10 Dec) |
| `CLAUDE.md` | Rules and reference for AI coding assistants (see "Using an AI assistant") |
| `.github/` | Pull request template, the PR checklist check, and the branch protection script |

## Before 10 Dec: open items for the team

- **Review the decisions.** Everything decided after Checkpoint G is provisional (logged in `submission/docs/DECISIONS.md`); record any change as a new dated entry.
- **Literature slide:** Kevin asked for related papers using Steam or similar data. The search is done: `reports/steam_discounts_related_literature.pdf` (20 papers, with a suggested three-line related-work text for the slide; table version in `reports/LITERATURE.md`). Still to do: a Google Scholar check of the citations, reading the two "found, not yet read" papers, and writing the slide.
- **Edit the deck together** and assign presenters. Every member must be ready to answer questions on any model.
- **The full report** still says "[team names]" on its title line.
- **Checkpoints K and M (team decisions):** Model 8 v2 (`submission/results/prediction_v2/`) needs an agreed headline and the forecasts for its table. The sales check (`submission/results/sales_validation/`) needs a yes or no on one line for the credibility slide and the case table in the appendix. The proposals are in `submission/docs/DECISIONS.md`, P4 and V4.
- **Model 8b is not run yet.** Model 8 v2 covers 2019–20 only (first-week player lift, Mendeley data). Model 8b, a top-100 lift prediction for 2019–2026, is pre-registered in `submission/docs/DECISIONS.md` (P-spec 3.2) but has not been run (step P5 of `submission/docs/process/PREDICTION_RUNBOOK.md`).

## Rules for the data

- IsThereAnyDeal gave permission for academic use in this project. **Do not share the raw ITAD price data** outside the team; our code downloads it with each person's own key. The repository is public for now, so anything committed is visible to everyone: never commit raw ITAD data.
- Credit IsThereAnyDeal (isthereanydeal.com) as the price source on any slide or page that uses its prices.
- Mendeley data are CC BY 4.0; Steam data come from Steam's public web API.
