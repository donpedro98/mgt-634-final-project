## What this changes

<!-- One or two sentences: what you changed and why. Link the slide, model or open item it relates to.
     If this finishes a task on the project board, add a line: Closes #<issue number> -->

## How to check it

<!-- The exact commands the reviewer should run from submission/src/, and what they should see.
     Example: uv run python -I 15_saturation.py --out output/saturation_rerun2 --extra-specs
              then compare output/saturation_rerun2/saturation_results.csv with results/saturation_v2/ -->

## Judgment calls

<!-- Any choice someone could reasonably have made differently, and where it is logged in submission/docs/DECISIONS.md.
     Write "None" if there are none. -->

## Author checklist

- [ ] My branch is up to date with `main`, and I ran `uv sync` in `submission/`.
- [ ] The scripts I changed run from `submission/src/` with `uv run python -I` without errors.
- [ ] No data files, parquet files, run outputs or keys are in this pull request.
- [ ] Every new number in the slides, report or docs comes from a file I can point to.
- [ ] Judgment calls are logged as a new dated entry in `submission/docs/DECISIONS.md` (or there are none).
- [ ] Code or results from outside sources are credited.

## Reviewer checklist

<!-- For the reviewer: tick each box by editing this description once you have checked it.
     The "PR checklist" status stays pending (yellow) until every box is ticked. New commits untick this section. -->

- [ ] I read the whole change and it does what "What this changes" says.
- [ ] I pulled the branch, ran `uv sync`, and ran the commands in "How to check it"; they worked and gave the results described.
- [ ] Every number in slides, reports or write-ups matches the file it comes from.
- [ ] Nothing in `submission/results/` was edited, and new runs went to new `--out` folders.
- [ ] No data files, ITAD prices, parquet files or keys were committed.
- [ ] If packages changed, `pyproject.toml` and `uv.lock` changed together.
- [ ] Judgment calls are logged in `DECISIONS.md`, and I agree with them or raised my concerns in a comment.
- [ ] Charts and tables are readable and credit their sources (IsThereAnyDeal for its prices).
- [ ] I could explain this change in the presentation.
