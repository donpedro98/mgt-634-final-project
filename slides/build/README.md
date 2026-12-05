# Deck build

Scripts that build `slides/steam_discounts_presentation.pptx`, the 10-slide talk (plus references and three appendix slides) laid out in `docs/analysis_plan.md` and drawn to `slides/SLIDE_DESIGN.md`. The old 15-slide draft, `slides/steam_discounts_slides.pptx`, is left as it was.

| File | What it does |
|---|---|
| `deck_data.py` | Reads every number on the deck from `submission/results/` and records the file it came from |
| `deck_charts.py` | Draws the six slide charts in the course chart style, at 1/1.5 of their slot |
| `build_deck.py` | Builds the `.pptx`; each slide's speaker notes list the results file behind every number |
| `charts/` | The charts as built (PDF, SVG, 600 dpi PNG) |

## Inputs not yet on `main`

Three result folders come from open pull requests: `rank_units_u2/` (#23), `dynamic_discount/` (#24) and `discount_opt/` (#25). Until they merge, build from a folder that combines `submission/results/` with those branches' folders:

```bash
R=/tmp/deckres; mkdir -p $R && cp -r submission/results/. $R/
for spec in jacob/u2-ranks-to-units:rank_units_u2 jacob/a3-dynamic-discount:dynamic_discount \
            don-pedro/discount-optimization:discount_opt; do
  git fetch origin ${spec%%:*}
  git archive origin/${spec%%:*} submission/results/${spec##*:} | tar -x -C /tmp
  cp -r /tmp/submission/results/${spec##*:} $R/
done
```

After they merge, pass `--results results` instead. The deck reads these exact commits: #23 at `8f5c053`, #24 at `759367f`, #25 at `f1ff4e2`. If a PR changes, rebuild the charts and check the slides that use it (3, 5, 6, 9, 10).

## Build

From `submission/` (python-pptx is in the `deck` dependency group; `uv run --group deck` installs it, and a plain `uv sync` removes it again):

```bash
MCK_SANS="Liberation Sans" uv run --group deck python -I ../slides/build/deck_charts.py --results $R --out ../slides/build/charts
uv run --group deck python -I ../slides/build/build_deck.py --results $R --charts ../slides/build/charts \
    --out ../slides/steam_discounts_presentation.pptx
```

`build_deck.py` refuses to overwrite an existing deck. This is the first build: once anyone edits the deck by hand, change it in place (SLIDE_DESIGN.md, section 12) instead of rebuilding.

## Known gaps

- The PDF next to the deck was exported with LibreOffice on Linux, where Georgia is not installed; Gelasio (same letter widths) stood in for it, and λ fell back to DejaVu Serif. Export again from PowerPoint on a machine with Georgia and Liberation Sans before sharing (SLIDE_DESIGN.md, section 12).
- Presenters are "TBD" in the speaker notes.
- The references slide has no links yet (SLIDE_DESIGN.md, section 6 asks for one per source).
