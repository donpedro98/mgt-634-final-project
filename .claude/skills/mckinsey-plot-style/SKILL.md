---
name: mckinsey-plot-style
description: The team's matplotlib chart style (McKinsey Global Institute look, from the MGT 634 session 8 course folder). Use for EVERY chart, graph, plot, or table exhibit made in this project, before writing any plotting code. Covers the style file, helper module, palette, fonts, layout, legend, annotations, and how to organize data for a clean exhibit.
---

# McKinsey plot style (team chart style)

Every chart in this project follows the McKinsey Global Institute look captured in
`submission/style/`. The reference exhibit and slide samples it was matched to are McKinsey's
material, so they are not in this public repository; the measurements below and the module
encode everything needed. These preferences override the generic
`dataviz` skill defaults (palette, fonts, legend placement) whenever they conflict.

## Files (all in `submission/style/`)

| File | Purpose |
|---|---|
| `mckinsey.mplstyle` | rcParams: white background, fonts, sizes, grid, ticks, palette cycle |
| `mck_style.py` | Palette constants and helpers: `apply`, `title`, `legend_row`, `style_value_axis`, `style_year_axis`, `stacked_area`, `marker`, `callout`, `note`, `rule`, `arrow`, `leader`, `bar_table`, `table`, `sup`, `fmt`, `save`, `show` |
| `fonts/LiterataCallout-Bold.ttf` | Last-resort headline-number serif, used only where neither Georgia nor Gelasio is installed (Literata, optical size 48, weight 650, open font license in `fonts/Literata-OFL.txt`). Registered automatically when `mck_style` is imported. Georgia itself is not bundled because its license does not allow redistribution; it ships with macOS and Windows. |
| `fonts/LiberationSans-*.ttf` | Fallback for all text where Helvetica Neue is not installed (Linux, HPC). Same letter widths as Helvetica. |

## Setup and running

Always use `uv` (never pip, conda, or venv). The environment is `submission/pyproject.toml`
(run `uv sync` in `submission/`); it has matplotlib, numpy and pillow.

```bash
cd submission && uv add <extra-package>    # only if a new dependency is needed
cd submission/src && uv run python -I my_chart.py
```

Every script starts with:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "style"))

import matplotlib.pyplot as plt
import mck_style as mck

mck.apply()                      # loads style/mckinsey.mplstyle
```

A script in `submission/src/` (or any folder one level below `submission/`) reaches the style
module through that path insert. Adjust `parents[1]` if the script sits deeper. A script
inside `style/` can import `mck_style` directly. In a Jupyter
notebook, insert the path to `style/` relative to the notebook instead of using `__file__`.

and ends with `mck.save(fig, "name")`, which writes a vector PDF (the deliverable), an
SVG and a 600 dpi PNG, as described under **Output quality** below.

## Colors (sampled from the reference pixels)

Data series, in this order (the reference stacks them bottom to top):

| Constant | Hex | Role |
|---|---|---|
| `CYAN` | `#01A9F4` | The hero series (the thing the story is about). Always first/bottom. |
| `NAVY` | `#051D2C` | Second series; near-black navy |
| `BLUE` | `#2151FF` | Electric blue |
| `DEEP_BLUE` | `#1537BA` | Deep blue |
| `TURQUOISE` | `#1EE9DB` | Turquoise |
| `GRAY` | `#CCCCCC` | "Rest of world" / "Other". Always last/top. |

Neutrals: all text and annotations `#000000`; tick labels and baseline `#656565`;
gridlines `#9D9D9D`; minor ticks `#A1A1A1`; bar-table row rules `#C8C8C8`. Background is
pure white everywhere (figure and axes). No other colors, no gradients, no transparency.

When a second panel breaks the same data down further (e.g. countries), color each item
by the group it belongs to in the main panel, so color means the same thing across panels.

## Typography

- McKinsey's brand fonts are Bower (a serif drawn for McKinsey by Radim Peško in 2019) and
  McKinsey Sans; both are proprietary. Substitutes: **Helvetica Neue** for all text, and
  **Georgia Bold** (`mck.SERIF`) only for big headline numbers (`$570`, `54%`).
- Why Georgia Bold: McKinsey's own PowerPoint exhibits set action titles and headline
  numbers in Georgia Bold (a McKinsey slide sample, not in this repository). Scored by
  pixel overlap against that slide's `~82%` and `54%`, Georgia Bold reaches 0.83 and 0.50,
  against 0.42 and 0.26 for Literata Callout (this skill's earlier choice) and at most
  0.52 and 0.34 for Charter, Iowan Old Style, PT Serif, Baskerville, Hoefler Text and
  Superclarendon. Keep Georgia's old-style figures (the `5` and `4` drop below the
  baseline); the reference has them too.
- `mck_style` picks the first installed serif from Georgia, Gelasio (open source, same letter
  widths as Georgia; install it from Google Fonts on Linux) and the bundled Literata Callout,
  and exposes it as `mck.SERIF`. Set `MCK_SERIF` to force a family.
- Helvetica Neue only exists on macOS. `mck_style` picks the first installed family from
  Helvetica Neue, Liberation Sans (bundled), Arial, Helvetica, DejaVu Sans, and exposes it
  as `mck.SANS`. Set `MCK_SANS="Liberation Sans"` when previewing on a Mac to see the
  layout a Linux machine will render.
- Never use Baskerville, Times, Bodoni or any other system serif for headline numbers.
- Sizes on a 7.28 x 5.75 in figure: body/ticks/legend/bar labels 8 pt; title 9.5 pt;
  notes 8.8 pt italic.
- Headline callout block (`mck.callout`), measured from the reference's
  "$130 / trillion / 4.0×", with the unit and stat lines moved 2.4 pt lower so they clear
  the descenders of Georgia's old-style figures:

  | Line | Font | Size | Baseline offset |
  |---|---|---|---|
  | Number (`$130`, `1.77`) | Georgia, bold | 16.8 pt (`SIZE_BIG`) | 0 |
  | Unit (`trillion`, `estimated slope`) | Helvetica Neue, bold | 9.5 pt (`SIZE_UNIT`) | 12.5 pt below |
  | Stat (`4.0×`, `R² = 0.58`) | Helvetica Neue, bold italic | 8.5 pt (`SIZE_STAT`) | 24.0 pt below |

  Always build callouts with `mck.callout` so these values stay fixed. Never restyle the
  pieces by hand, and never scale the block up to fill space.
- Title pattern: **bold subject**, superscript footnote number, then units and qualifiers
  in regular weight on the same line. Example:
  `mck.title(fig, "Household net worth,", "$ trillion (at market exchange rate, nominal values)", footnote=1)`
- Footnote markers are superscripts on the title and legend labels (`mck.sup(text, n)`).
- Sentence case everywhere. No axis titles: units live in the chart title.

## Layout

- Title flush left at the top, legend directly under it, plot below. Everything aligned
  to the same left edge.
- Legend: one horizontal row of small **square** swatches with black labels, no frame,
  ordered the same as the stack (bottom series first). Use `mck.legend_row`, not
  `ax.legend`, when the legend sits above the plot.
- Value axis: no spines except a gray bottom baseline. Gray tick labels on the left.
  Thin gray horizontal gridlines at major steps only, overhanging the plot edge slightly.
  Short gray minor ticks between gridlines on both left and right edges
  (`mck.style_value_axis(ax, major=100)`).
- Time axis: short tick every year, longer labeled tick every 5 years
  (`mck.style_year_axis(ax, 1996, 2025)`).
- Multi-panel exhibits: main chart on the left (about 46% of width), a supporting
  "table of bars" on the right (about 32%), each with its own bold 8 pt heading.

## Marks

- Stacked areas: flat fills with no outlines, no seams, no white gaps (`mck.stacked_area`).
- Bars: horizontal, sorted largest on top, bar height 0.72 of the row. Category labels in
  a left-aligned text column, value labels printed directly to the right of each bar
  (inside the end of the longest bar). Thin gray rule between rows. No x axis, no
  gridlines (`mck.bar_table`).
- Number format: integers at 10 and above, one decimal below 10 (`175`, `6.4`, `0.9`).
- Tables of numbers (regression output, per-group estimates) use `mck.table`: bold header
  over a black rule, thin gray rules between rows, labels left-aligned, numbers
  right-aligned, title and footnote as on a chart. Tables keep the precision the reader
  needs (2 or 3 decimals) rather than the chart number format.
- Any black line that crosses a dark fill (error whiskers, dotted reference lines over a
  navy or deep-blue bar) gets a thin white halo so it stays visible:
  `path_effects=[matplotlib.patheffects.withStroke(linewidth=2.2, foreground="white")]`.
  This stays vector. Check at 12x zoom that every line still reads on every fill.
- Keep value labels clear of gridlines: pick gridline steps so no label sits on a line
  (e.g. use steps of 2.5 when labels fall at 2.8 and 3.9).

## Annotations (tell the story on the chart)

- Put the key numbers on the chart as headline callouts: big bold serif figure, bold
  "trillion" (unit) below, bold italic secondary stat (e.g. `4.0×`) below that
  (`mck.callout`). Every line of the block (number, unit and stat) has a white backing,
  so gridlines break around the whole callout and never run through its text.
  `mck.callout` draws all the backings first and all the text on top, so one line's
  backing never clips a descender of the line above (Georgia's old-style `5` drops low).
- Mark the exact data point with a small black dot and a dotted drop line to the
  baseline (`mck.marker`). The dot draws above callout backings, so it is never clipped,
  but still leave a visible gap between a callout's last line and the dot.
- Connect related callouts with a thin black arrow (`mck.arrow`) labeled in italics,
  e.g. "4.2× increase" (`mck.note`). Use a thin curved elbow (`mck.leader`) to tie a
  label to a point, and short straight rules (`mck.rule`) between a label and its value.
- Use the `×` character for multiples, never `x`.

## Data organization and neatness

- One clear message per exhibit; the headline numbers carry it.
- Order series by importance: hero series at the bottom in cyan, the catch-all "rest"
  series last in gray.
- Sort categorical bars descending. Keep labels short; details go in footnotes.
- Direct labels over legends wherever possible (bars always get value labels).
- Generous white space; nothing overlaps; no chart borders, no drop shadows, no 3D.

## Output quality (charts must stay sharp at any zoom)

A PNG is a grid of pixels, so it always blurs when zoomed far enough, whatever its dpi.
The deliverable is therefore a **vector** file, which the viewer redraws at every zoom
level. `mck.save(fig, "name")` (any extension is ignored) writes three files:

| File | Type | Use |
|---|---|---|
| **`name.pdf`** | Vector, TrueType fonts embedded (`pdf.fonttype: 42`) | **Primary deliverable.** Open this one. Sharp at any zoom, in Preview, slides and print. |
| `name.svg` | Vector, text converted to outlines (`svg.fonttype: path`) | Web pages, Word and PowerPoint. Looks identical even where the fonts are not installed. |
| `name.png` | 600 dpi raster, opaque RGB, dpi tag embedded | Only for tools that cannot take vector files. |

All three use a white background and a tight bounding box with 0.15 in padding. `save`
also clears macOS's `com.apple.quarantine` flag, which can stop Preview opening charts
saved in synced folders such as OneDrive.

Quality rules:

- Never set `rasterized=True` on any artist, and never draw with `imshow` or other image
  artists unless the data really is an image. Either one embeds pixels in the PDF, and
  those blur on zoom.
- Keep `text.hinting: no_hinting` (set in the style file). With hinting on, the PNG
  renderer nudges letter widths, so text laid out by `mck.title` and `mck.legend_row`
  lands differently in the PDF (the title lost its space, "X,n = 100").
- Keep the figure at its designed size (7.28 x 5.75 in for a two-panel exhibit, about
  7.28 x 4.6 in for a single chart). Every font size and line width is calibrated to it.
  Never enlarge the figure to get a bigger image; the PDF already scales without limit.
- Never save through `plt.savefig` directly, and never export JPEG.
- Verify the **PDF**, not only the PNG. Render it with pdfium without adding it to the
  project, then read the images at full resolution:

  ```bash
  uv run --with pypdfium2 python -c "
  import pypdfium2 as p; pg = p.PdfDocument('name.pdf')[0]
  pg.render(scale=200/72).to_pil().save('/tmp-dir/full.png')   # whole chart
  pg.render(scale=12).to_pil().save('/tmp-dir/zoom.png')        # 12x zoom: must be crisp"
  ```

  Write these renders to a temporary directory outside the project. Check: no clipped or overlapping text,
  title and legend spacing intact, no gridline through a label, callouts clear of the
  data, nothing touching the edge, and crisp edges at 12x. Do not check zoom with
  `sips`: it renders PDFs at 72 dpi and enlarges the pixels, so it looks blurry even when
  the PDF is fine.
- To show the user a chart, run `mck.show("name")` or `open "<absolute path>.pdf"`
  (always the PDF, never the PNG). Then confirm a Preview window appeared with
  `osascript -e 'tell application "Preview" to get name of every window'`. If none
  appears, run `xattr -d com.apple.quarantine <file>` and open it again.

## Checklist before saving

1. `mck.apply()` was called and `mck.save` writes the file.
2. Title follows the bold-subject / regular-units pattern; no axis titles.
3. Colors come only from the palette above, in order, gray last.
4. Legend is a square-swatch row above the plot in stack order (or bars are directly labeled).
5. Gridlines are horizontal only; minor ticks between them; only the bottom spine shows.
6. Value axis limits are round numbers (usually starting at 0) so the gridlines land on
   labeled values.
7. Key numbers are called out with `mck.callout` (Georgia Bold number, Helvetica Neue
   unit and stat); nothing overlaps (render and look at the PNG).
8. The output came from `mck.save` (PDF + SVG + 600 dpi PNG). The PDF was rendered and
   inspected at full size and at 12x zoom, and the PDF is what the user is shown.
