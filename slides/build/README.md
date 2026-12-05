# Deck build

Scripts that build `slides/steam_discounts_presentation.pptx`, the 10-slide talk (plus references and three appendix slides) laid out in `docs/analysis_plan.md` and drawn to `slides/SLIDE_DESIGN.md`. The old 15-slide draft, `slides/steam_discounts_slides.pptx`, is left as it was.

| File | What it does |
|---|---|
| `deck_data.py` | Reads every number on the deck from `submission/results/` and records the file it came from |
| `deck_charts.py` | Draws the six slide charts in the course chart style, at 1/1.5 of their slot |
| `build_deck.py` | Builds the `.pptx`; each slide's speaker notes list the results file behind every number |
| `charts/` | The charts as built (PDF, SVG, 600 dpi PNG) |

## Review copy

The talk has ten slides and allows five minutes for questions. The notes propose two slides per speaker. Confirm the rotation as a team before presenting. Slides 11–14 are for references and questions.

The December 5 review used the saved estimates in `submission/results/`. See [the evidence notes](../EVIDENCE.md) and the D2 entry in [the decision log](../../submission/docs/DECISIONS.md). No model was refitted to change a slide.

## Rebuild without overwriting a teammate’s edits

From `submission/`, run the following in Bash or Git Bash. Choose a fresh folder for each comparison. The chart script uses the bundled Liberation Sans files. PowerPoint also needs Georgia and Liberation Sans available on the export machine.

```bash
uv sync --locked --group deck
MCK_SANS="Liberation Sans" uv run --locked --group deck python -I -X utf8 ../slides/build/deck_charts.py --results results --out work/review/charts
uv run --locked --group deck python -I -X utf8 ../slides/build/build_deck.py --results results --charts work/review/charts --out work/review/talk.pptx
```

For an exact comparison using the checked-in chart images, pass `--charts ../slides/build/charts` to the deck builder. Rendering can vary by platform. The builder refuses to overwrite a deck.

Compare the slide text, notes and charts with the current team copy. Preserve any manual changes. Export the reviewed PowerPoint to PDF using PowerPoint’s Save As PDF command. Check that the eleven linked labels on slide 11 open the same sources in both formats. The Cao and Wang link leads to the author’s abstract.

When updating the team copy, keep the source, changed charts, PowerPoint and exported PDF together. Follow the [design and review instructions](../SLIDE_DESIGN.md).
