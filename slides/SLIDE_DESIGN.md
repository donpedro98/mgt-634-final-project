# Slide design guide

How every slide in the final presentation deck is designed. Read it before you make or change a slide, whether you work by hand in PowerPoint or with an AI assistant. The look is that of a McKinsey exhibit deck: a serif action title that states the finding, a thin rule, one clear exhibit, and a quiet, consistent frame. The charts already follow the same style (`.claude/skills/mckinsey-plot-style/SKILL.md`, module in `submission/style/`), so slides and charts share one palette and one pair of typefaces.

Every number below (positions in inches, sizes in points, colors in hex) was measured from two earlier decks that a team member built in this style (their own unpublished work) and checked against McKinsey's published exhibits. Where those decks used a range, the range is shown. Where this guide adapts the system to this project (a five-person team on Windows and Mac machines, a short deadline, regression tables and equations), the section says so.

**What is required and what is a target.** Section 1 and the page frame in section 2 (margins, tracker, title, title rule, source line and page number) are required on every slide. Every other measurement in this guide is a target: get close, and spend the remaining time on the titles and the numbers rather than on the last 0.05 in.

**Contents:** 1 Non-negotiables · 2 The page · 3 Type · 4 Color · 5 Writing on slides · 6 Building blocks · 7 Layouts · 8 Charts on slides · 9 Tables, estimates and equations · 10 Mistakes not to repeat · 11 This deck · 12 Building and changing the deck · 13 Checks before a deck is shared

---

## 1. Non-negotiables

If you remember nothing else:

1. **The title states the finding, with a number when possible.** "A publisher's own discount raises the chance of a top-100 week by 19 points", never "Event study results". Read only the titles in order: they must tell the whole story.
2. **One message per slide.** Anything on the slide that does not support the title gets cut or moves to its own slide.
3. **Georgia Bold for titles and big numbers; Liberation Sans for everything else.** Install Liberation Sans first (section 3). Never Arial or Calibri next to Georgia.
4. **Navy `#051D2C`, cyan `#01A9F4` for the one thing the slide is about, greys for the rest, on white.** One accent per slide.
5. **Fill the slide.** Large empty areas are a defect. Size charts and tables to reach the bottom of the body area.
6. **Text is never small.** Body 13 pt, tables 12 pt, notes and sources 9.5 pt. Nothing on a slide is below 9.5 pt.
7. **No grey cards with a colored bar down one side, no drop shadows, no gradients, no 3D, no clip art.**
8. **Every number comes from a results file** (`CLAUDE.md`, "Results and numbers"). Never type one from memory.
9. **The slides never mention McKinsey, this guide or the style.** The style shows in the design and is never named.
10. **Check the rendered deck before it is shared** (section 13). A deck is never finished after one pass.

---

## 2. The page

**Canvas:** 16:9, 13.333 × 7.5 in. White background on every slide except the cover and full navy statement slides.

**Margins and body area:**

| Name | Value | Meaning |
|---|---|---|
| `L` | 0.5 in | Left edge of everything |
| `R` | 12.833 in | Right edge of everything (13.333 − 0.5) |
| `W` | 12.333 in | Usable width |
| `TOP` | 1.78 in | Top of the body: first panel header or first line of content |
| `BOT` | 6.72 in | Bottom of the body: charts, tables and lists end here |

**The frame.** Every content slide has the same frame, placed exactly:

| Element | Position (x, y, width, height in inches) | Style |
|---|---|---|
| Tracker (section name) | `L`, 0.26, title width, 0.30 | Liberation Sans 11 pt, grey `#595959`, sentence case, top left |
| Action title | `L`, 0.50, title width, 0.95; text anchored to the bottom | Georgia Bold 24 pt, black, left aligned, line spacing 0.93, at most two lines |
| Title rule | from `L` to the end of the title width, at y = 1.52 | Black, 0.75 pt |
| Notes and source | `L`, 6.86, title width − 0.6, 0.42; anchored to the bottom | Liberation Sans 9.5 pt, grey `#595959`, line spacing 1.0 |
| Page number | `R` − 0.6, 7.00, 0.6, 0.28; right aligned, anchored to the bottom | Liberation Sans 10 pt, grey `#595959` (light grey-blue `#D9E2E8` when it sits on a navy panel) |

- **Title width** is `W` (12.333 in), or the panel's x position minus `L` minus 0.3 to 0.45 when a navy side panel takes the right of the slide (section 6).
- **Put the title in the slide's real title placeholder**, not a loose text box, so PowerPoint's outline, accessibility and slide sorter see it.
- **Titles sit on the rule.** A one-line title therefore leaves a gap above it. Prefer a two-line title. On a slide whose title must be one line (appendix, references), move the tracker down to y = 0.74 so it sits just above the title.
- **The cover has no tracker, title rule, source line or page number.** Every other slide has a page number.

---

## 3. Type

**Two typefaces only:**

- **Georgia Bold:** action titles, big headline numbers, numbered-list headers, takeaway sentences, and the cover title. Georgia is the stand-in McKinsey's own PowerPoint exhibits use for its proprietary serif. Keep Georgia's old-style figures (the 3, 4, 5, 7 and 9 drop below the line); that is how the reference exhibits look.
- **Liberation Sans:** everything else, including numbers inside discs and tables. Regular for body text, bold for panel-header subjects and emphasis. The charts use it too (section 8), so slides and charts match. (Adaptation for this team: the earlier decks used Helvetica Neue, which exists only on macOS. Liberation Sans runs on every machine and has the same letter widths as Arial, which was drawn to match Helvetica, so the measurements here carry over closely. Still check line breaks in the render.)

**Never pair Georgia with Arial or Calibri:** it looks wrong. Equations are the only place a third font (Cambria Math) appears (section 9).

**Type scale (points):**

| Use | Size | Font |
|---|---|---|
| Cover title | 40 to 48 | Georgia Bold, white |
| Cover subtitle | 18 to 19 | Liberation Sans, `#D9E2E8` |
| Cover headline numbers | 44 to 48 | Georgia Bold, navy |
| Cover number descriptions | 14 to 15 | Liberation Sans |
| Action title | 24 | Georgia Bold |
| Statement slide sentence | 28 to 32 | Georgia Bold |
| Big number in a slide body or navy panel | 26 to 34 (30 is the default) | Georgia Bold |
| Numbered-column header | 16 | Georgia Bold |
| Takeaway sentence | 15 | Georgia Bold, navy (white on a navy panel) |
| Panel header | 14 | Liberation Sans: bold subject, regular units |
| Navy "ask" or conclusion bar | 14 | Liberation Sans, white, key phrase bold |
| Body text, bullets | 13 (12.5 to 13.5 to fit a layout) | Liberation Sans |
| Label rows | 12.5 | Liberation Sans |
| Tables, step descriptions | 12 (11.5 to 12.5 to fit a layout) | Liberation Sans |
| Dense tables (the appendix only) | 11 | Liberation Sans |
| Tracker | 11 | Liberation Sans, grey |
| Page number | 10 | Liberation Sans, grey |
| Notes, sources, references | 9.5 | Liberation Sans, grey |

**Spacing:** 6 pt after a paragraph in body text, 8 to 10 pt between bullets, line spacing 0.93 to 1.0 for serif lines. Text boxes have no inner margins (inset 0) so text aligns exactly with rules and chart edges.

**Installing the fonts (adaptation for this team).** Every member installs the same files before touching the deck, so every machine lays it out the same way and anyone can edit the layout or export the PDF:

- **Liberation Sans:** the four `.ttf` files in `submission/style/fonts/` (SIL Open Font License, in `LiberationSans-LICENSE.txt`). Windows: right-click each file, then Install. Mac: double-click each file, then Install Font in Font Book.
- **Georgia** ships with Windows and macOS. **Cambria Math** (equations only) ships with Windows and with Microsoft Office for Mac.
- **If a slide shows Arial or another font** where Liberation Sans belongs, the font is not installed on that machine. Install it before changing any layout; never fix line breaks that a substitute font caused.
- **Embed the fonts in the `.pptx`** so it shows correctly on whatever computer we present from: in PowerPoint, File → Options → Save (Windows) or PowerPoint → Preferences → Save (Mac), tick "Embed fonts in the file" and choose to embed all characters, so the copy stays editable. Liberation Sans's licence allows embedding.
- **The talk** is given from PowerPoint, to keep the speaker notes in presenter view, with the exported PDF at hand as the fallback.

---

## 4. Color

| Name | Hex | Role on slides |
|---|---|---|
| Navy | `#051D2C` | Side panels, conclusion bars, discs, bars for the main series, emphasis text, hyperlinks |
| Cyan | `#01A9F4` | The single item the slide is about: one bar, one row highlight, one number on a navy panel |
| Blue | `#2151FF` | A third chart series |
| Deep blue | `#1537BA` | A fourth chart series |
| Turquoise | `#1EE9DB` | A fifth chart series only |
| Chart grey | `#CCCCCC` | "Other", comparison or out-of-scope items in charts, always last |
| Body text | `#1A1A1A` | All running text |
| Grey | `#595959` | Trackers, sources, page numbers, step descriptions |
| Mid grey | `#8C8C8C` | Secondary labels; discs for lower-ranked rows |
| Numeral grey | `#A6A6A6` | Big list numerals |
| Rule grey | `#C8C8C8` | Thin rules between rows and under panel headers |
| Light grey | `#F2F2F2` | Rarely: a background band, never a card with a colored edge |
| Pale cyan | `#E1F4FD` | Highlighted table row (the headline estimate) |
| Panel text | `#D9E2E8` | Secondary text and rules on navy |
| White | `#FFFFFF` | Background; text on navy |

- **One accent per slide.** If cyan marks the headline estimate, nothing else on that slide is cyan.
- **No red or green to mean bad or good.** Use navy against grey, or Harvey balls (section 6). Negative numbers carry a minus sign, not a color.
- **Set the palette and fonts in the deck's theme**, so anything added by hand in PowerPoint matches: dark 1 black, light 1 white, dark 2 navy, light 2 `#F2F2F2`, accents 1 to 6 cyan, navy, blue, deep blue, turquoise, `#CCCCCC`; hyperlink and followed hyperlink both navy, so links match the deck; heading font Georgia, body font Liberation Sans.

---

## 5. Writing on slides

**Action titles**

- A full sentence that states the finding, with the number: "Discounts sell: a publisher's own discount adds 19 points to the chance of a top-100 week, with no slump after"
- At most two lines: about 65 characters per line at full width, about 45 beside a navy side panel. Check the render.
- Sentence case. No full stop at the end. No question titles; only the cover may pose the study's question.
- The tracker names the section ("Do discounts sell?", "Valve's 2022 rule change"), so the title does not have to.

**Panel headers** name the subject in bold and the units in regular weight, separated by a comma: **Chance of a top-100 week,** percentage points relative to week −1. Every chart and table has one. Units never go on axis titles.

**Body text**

- Bullets only where items are parallel; at most four per column, each at most two lines. Bold only the key phrase, not a lead-in on every bullet.
- Plain, specific words with numbers and names. If a sentence would fit any project, rewrite it.
- **No em dashes.** Use a comma, colon, semicolon or parentheses instead.
- No filler. Banned: delve, leverage (except financial leverage), robust (except "robust standard errors" and "robustness check"), seamless, unlock, game-changer, cutting-edge, landscape (figurative), tapestry, holistic, synergy, empower, transformative, revolutionize, navigate (figurative), foster, elevate, streamline, pivotal, crucial, "in today's world", "it's worth noting".
- Avoid the usual machine tells: "not just X, but Y", reflexive groups of three, and a summary sentence closing every block.
- No self-referencing phrases ("as we showed last week", "as discussed in class"). Do not cite class slides or session numbers; name a method plainly ("a difference-in-differences", "a nested logit").
- Write names in full: no abbreviations such as "Recur." or "Exog." in tables. Standard terms (IV, 2SLS, DiD, FE, SE) are fine; define each once in a note.

**Numbers**

- Every number on a slide comes from a file in `submission/results/` or `submission/src/output/`. Put the file path in the speaker notes so any member can trace it.
- Same precision as the source table, and only what the reader needs: −3.65 (0.16), not −3.6512.
- Thousands separators: 548,878. Use the true minus sign "−", not a hyphen. Use "×" for multiples, never "x". Use "pp" for percentage points, and say "points" in titles.
- Units on every number: $, %, pp, months, games.
- When a number is an inference or illustration rather than an estimate, say so in the note.

**Notes and sources** (bottom left, 9.5 pt):

- Start with "Note:" for definitions, samples and caveats, then "Source:" for data.
- Name the data: "Source: IsThereAnyDeal (isthereanydeal.com), used with permission; Steam Web API; Mendeley Steam Games Dataset (CC BY 4.0); team analysis." IsThereAnyDeal must be credited on every slide that uses its prices.
- Cite papers by author and year in the text, such as (Chevalier and Goolsbee, 2003), with full references on a references slide.
- Footnote markers are superscript numbers on the title or panel header, explained in the note.

---

## 6. Building blocks

All positions are in inches, all sizes in points. "Rule" means a straight line.

**Panel header.** Bold subject plus regular units, 14 pt, at the top of a panel. A rule-grey (`#C8C8C8`) 0.75 pt rule sits 0.36 below the header's top across the panel width. The panel's content starts 0.48 below the header's top. Every chart, table and list on a slide sits under one.

**Takeaway (the author's read of the evidence).** A black 0.75 pt rule across the panel, then 0.12 below it a short Georgia Bold 15 pt sentence in navy (line spacing 0.98). No box, no fill, no colored edge. Use it under a chart or a table for the one-sentence "so what".

**Navy side panel.** A full-height navy rectangle from x = 9.55 (anywhere from 8.75 to 9.6 when the panel holds more or less) to the right edge of the slide, with no margin.

- Inside it, text starts 0.4 right of the panel's edge and stops 0.4 short of the slide's edge (at x = 9.95, 2.98 wide, for a panel at 9.55).
- The panel's header ("So what", or a short label) is Liberation Sans Bold 14 pt white, anchored to the bottom of the title area (y 0.50 to 1.45), with a 0.5 pt rule in `#D9E2E8` at y = 1.52, level with the title rule.
- Below it, from `TOP`: big numbers in Georgia Bold 30 pt cyan, each with a 12 pt white description 0.55 below it, spaced 1.4 apart. Then a closing Georgia Bold 15 pt white sentence.
- On these slides the tracker, title and title rule stop 0.3 to 0.45 short of the panel, the source line is 0.6 narrower than the title, and the page number turns `#D9E2E8`.
- Use the panel for the slide's conclusion or the context that frames the exhibit. At most one panel per slide, and not on every slide.

**Navy conclusion bar ("the ask").** A full-width navy rectangle at the bottom of the body (typically y = 5.92, height 0.8, ending at `BOT`), with white Liberation Sans 14 pt text, the key phrase in bold, 0.2 inset on the left and right, centered vertically. Use it on the executive summary and the recommendations slide only.

**Big number.** Georgia Bold, 26 to 34 pt in a slide (30 by default; 44 to 48 on the cover), navy on white or cyan on navy. A short 12 to 15 pt description sits beside it or right under it. One idea per number; three at most on a slide.

**Numbered column header.**

- A navy disc 0.44 across with a white Liberation Sans Bold 15 pt number, and a Georgia Bold 16 pt header 0.16 to its right, both centered on one line 0.62 high.
- A rule-grey 0.75 pt rule sits 0.10 below the line, and the column's content starts 0.24 below the line.
- Lift the number by 4.5% of the disc's diameter (bottom inner margin), so it sits on the disc's optical center, and check it at zoom.

**Step (numbered bubble with heading and description).**

- A navy disc 0.46 across with the number in white Liberation Sans Bold 15 pt, then 0.22 to its right a heading (13 pt bold) and a description (12 pt, grey `#595959`).
- The heading and description are one block centered on the disc: the heading's box starts 0.296 above the disc's center and is 0.34 high; the description starts 0.054 below the center.
- Steps sit at a fixed pitch of 1.12, joined by a rule-grey 1.25 pt vertical line running between the discs. Use one active step in cyan at most.

**Label rows (key points).**

- Rows of "bold label | text", 12.5 pt, label column 1.6 wide, rows about 0.62 high.
- A black 0.75 pt rule sits above the first row and under the last, with rule-grey 0.5 pt rules between rows.
- Use them for short definitions and "what this tells us" lists.

**Harvey balls.**

- Circles 0.26 across in text, 0.28 to 0.30 in tables (0.24 in dense tables), outlined 1.0 pt navy on white, filled navy in quarters (0, ¼, ½, ¾, full), clockwise from 12 o'clock.
- Use them for ratings (strength of a threat, likelihood, impact) and explain them in the note: "full = high, half = medium, empty = low".

**Discs in tables.** Navy discs 0.42 across with white Liberation Sans Bold 14 pt numbers rank the rows. The top-ranked row's disc may be cyan; lower-ranked rows use mid grey `#8C8C8C`.

**Icons.**

- Only where they sit naturally: the cover and the executive summary, nowhere else.
- Simple line drawings in navy (1.75 pt lines, round caps), drawn as native PowerPoint shapes so they stay sharp. Cyan for at most the one item the slide is about.
- On a summary, put each icon to the left of its point, centered on the text, with thin rules between rows.
- No emoji, clip art or stock pictures.

**Hyperlinks.** On the references slide, each site name links to the exact page, in navy with an underline. A bare domain name that does not open the page is not a reference. Start a link on a new line if it would otherwise split across two lines or leave its full stop alone.

---

## 7. Layouts

Pick the layout that lets the exhibit carry the slide. Vary the rhythm: mix full-width exhibits, two-panel slides and one or two statement slides; do not repeat the same two-panel layout ten times.

| Layout | Use for | Geometry |
|---|---|---|
| **Cover** | Slide 1 | A navy panel from x = 0 to 5.9, full height; white to its right. On navy: an optional course line (12 pt bold, `#D9E2E8`, y = 0.55); the title (Georgia Bold 40 pt white, y = 2.05, width 5.0, line spacing 0.95); a subtitle (18 pt `#D9E2E8`, y = 4.35); a 0.5 pt `#D9E2E8` rule at y = 5.55 from `L` to 5.4; names, course and date (13 pt white, y = 5.7). On white, from x = 6.6 to `R`: "The study in three numbers" (14 pt bold, y = 0.55) over a black 0.75 pt rule at y = 0.95; then three rows from y = 1.25 to 1.46, each about 1.4 high: a 44 to 48 pt navy Georgia number (about 2.4 wide) and a 14 to 15 pt description about 2.45 to its right, with rule-grey 0.5 pt rules between rows; then a 12 to 13 pt grey note at y = 5.7. No tracker, no page number. |
| **Executive summary** | Slide 2 | Three numbered columns, each (`W` − 0.7) / 3 = 3.88 wide with 0.35 gaps, starting at `TOP` with numbered column headers. Bullets 13 pt with 10 pt between them, down to y = 5.75. A navy conclusion bar at y = 5.92, height 0.8, full width. |
| **One large exhibit** | The key result | One chart across the full width, from `TOP` to `BOT`, under a panel header, with a takeaway or two or three label rows at the right or bottom only if the chart leaves room. Let the exhibit carry the slide. |
| **Exhibit plus read-out** | A result and what it means | Chart on the left, about 6.0 to 6.6 wide; a gap of 0.5 to 1.0; on the right, a table or label rows under its own panel header, then a takeaway that ends at `BOT`. |
| **Two exhibits side by side** | Two views of one result | Two panels each (`W` − 0.5) / 2 = 5.92 wide with a 0.5 gap, each under its own panel header; one shared takeaway or none. |
| **Exhibit plus navy side panel** | A result with a strong "so what" | Exhibit and table within x = 0.5 to about 9.1; navy panel from about 9.55 (section 6). The title narrows to 8.6 for a panel at 9.55. |
| **Mechanism** | How a design or method works | Numbered steps on the left (about 4.5 wide, on a 1.12 pitch, joined by a vertical rule); a table or diagram on the right from about x = 5.45. |
| **Rated table plus "so what" panel** | Threats to validity, competing explanations | A table drawn from text boxes and rules, so Harvey balls sit exactly in their cells (rows about 0.93 high); a navy side panel with two or three big numbers and a closing sentence. |
| **Ranked table** | Risks or threats with likelihood, impact and the check that addresses them | Columns: disc, threat, likelihood (Harvey), impact (Harvey), what we did. Highlight the top rows in pale cyan; lower-ranked discs in mid grey. |
| **Statement slide** | A section break or the single most important sentence | Full navy or white; one Georgia Bold sentence, 28 to 32 pt; nothing else except, if needed, one supporting number. At most one or two in a deck. |
| **Numbered list in the serif** | Recommendations | Big Georgia Bold numerals (about 40 pt) in numeral grey on the left; each point in Georgia 18 pt with its key phrase in bold; optionally a navy panel on the right with two or three points in white. |
| **References** | Second to last | Two columns, 9.5 pt minimum (raise it if there is room), author-year entries in alphabetical order, each source linked to its exact page. Title on one line, tracker moved down. |
| **Appendix** | Backup for Q&A | Same frame, tracker "Appendix". Dense tables at 11 pt are acceptable here and nowhere else. |

Good patterns from real McKinsey exhibits to borrow:

- **Stacked bars with a big number and a short sentence beside each:** a large Georgia number, then two or three lines of bold-and-regular text.
- **A dense labeled exhibit with a full-height navy takeaway panel** on the right.
- **Side-by-side stacked columns with thin connector lines** between matching segments, labeled directly.
- **A dot plot or dumbbell** (circles on a line per row) to compare groups across rows.
- **A myth-versus-reality or before-versus-after table**: two columns of plain sentences with numbered rows.

---

## 8. Charts on slides

Follow the chart skill (`.claude/skills/mckinsey-plot-style/SKILL.md`) and module (`submission/style/`), with these slide-specific rules:

1. **Draw each chart at 1/1.5 of its slot and place it at exactly 1.5×.** For a slot w × h inches on the slide, create the figure with `figsize=(w / 1.5, h / 1.5)`. Placed at 1.5×, the chart's 8 pt text reads as 12 pt, matching the slide's table text.
2. **The chart's title goes on the slide as a panel header,** not inside the image (do not call `mck.title` for slide charts), so it lines up with other panels.
3. **Place the 600 dpi PNG** from `mck.save` at its natural size times 1.5 (width = pixel width ÷ 600 × 1.5 inches). `mck.save` pads the image by 0.15 in, so offset the picture by 0.15 × 1.5 = 0.225 in up and left: the chart's content then starts exactly where intended. A chart under a panel header at `TOP` on the left of a slide therefore sits at x = 0.275, y = 2.08.
4. **Send the picture to the back** of the slide's shape order, so its white padding never covers a header rule.
5. **Fill the slot.** The chart's bottom edge should land at `BOT`; empty space under a chart is a defect.
6. **Alt text:** every chart picture gets alt text saying what it shows, with its key numbers. That keeps the numbers with the slide.
7. **Charts come from scripts that read results files,** never retyped. A changed number means rerunning the chart script and swapping the picture in place, keeping its position and width.
8. **Charts are pictures,** so their data cannot be edited in PowerPoint. Ask the chart's owner, or rerun the script.
9. **Show what a fitted line means.** A chart with a fitted line or slope shows the coefficient and its standard error in units the reader understands, on the chart or in its note (the course's graphics lecture). A binned scatter hides outliers and bunching, so its note says the points are bin means and how many observations each holds.
10. **Draw slide charts in Liberation Sans on every machine.** The chart module uses Helvetica Neue on a Mac unless told otherwise, so set the font when you run a chart script for the deck: `MCK_SANS="Liberation Sans" uv run python -I <script>.py ...` (macOS and Git Bash on Windows). Windows machines without Helvetica Neue already fall back to the bundled Liberation Sans. Check a placed chart's text against the slide's text at zoom.

---

## 9. Tables, estimates and equations

This project shows regression results, so tables appear on many slides. (Adaptation for this project.)

**Table style:**

- **Header row:** bold, black, anchored to the bottom of its cell, with a black 1.0 pt rule under it.
- **Body rows:** separated by rule-grey 0.5 pt rules, with a black 0.75 pt rule under the last row. No vertical lines, no outer box, no fills except a highlight.
- **Alignment and margins:** labels left aligned, numbers right aligned, all in Liberation Sans 12 pt. Cell margins 0.07 in left and right, 0.03 top and bottom. Rows about 0.30 to 0.36 high.
- **The headline estimate's row** may be highlighted in pale cyan `#E1F4FD` (one per table) or bolded.
- **Standard errors** go in parentheses next to the estimate, "0.190 (0.007)", or in a separate column, never on a second line squeezed into the cell. Confidence intervals in brackets: [−0.10, 0.04].
- **Size:** at most about eight rows and five numeric columns on a content slide. The full table goes to the appendix and its file path to the speaker notes.
- **Notes** explain fixed effects, clustering and the sample: "Note: game × stack and week × stack fixed effects; standard errors clustered by game."
- **When shapes must sit in cells** (Harvey balls, discs), draw the table from text boxes and rules instead of a PowerPoint table, so each shape lands exactly in its cell.

**Equations:**

- Show the model only where the slide is about the method, as one line under a panel header such as **The model**.
- Use PowerPoint's equation editor (Cambria Math, the math font PowerPoint renders on both Mac and Windows), 16 to 18 pt, black. This is the one place a font other than Georgia and Liberation Sans appears.
- Define every symbol in plain 12 pt text right under it, and state the identifying assumption in one sentence.
- No beige or grey boxes around equations.
- Equations are typed by hand in PowerPoint. A script cannot easily create them, so redraw them after any rebuild.

---

## 10. Mistakes not to repeat

Each of these was found and corrected on an earlier deck in this style:

- **Too much white space.** Size every layout to fill the slide; stretch table rows so neighboring columns end at about the same height.
- **Text too small,** including trackers, notes and references. Keep the type scale in section 3; references slides need large text too.
- **Georgia with Arial looked wrong.** Use Georgia with Liberation Sans.
- **Numbers in discs sat low or off-center** next to their headers. Lift them as described (section 6) and check at zoom.
- **Abbreviated criteria names** ("Recur.", "Exog."). Write them in full.
- **Grey cards with a colored bar down one side** read as machine-made. Use a takeaway (thin rule and serif sentence) or a navy side panel.
- **Matrices drawn as charts** (risk matrices, frameworks) looked bad. Use a ranked table with Harvey balls, or a rated table with a navy "so what" panel.
- **Numbered bubbles not centered on their text.** Use the step layout, where heading and description form one block.
- **A gap above one-line titles.** Write two-line titles, or move the tracker down on one-line slides.
- **Icons forced onto slides where they did not belong.** Cover and executive summary only, and only where natural.
- **Sources that were not sources:** a résumé, a class discussion, a spreadsheet nobody else can open. Cite only documents a reader can open, and do not cite class slides.
- **Self-referencing phrases** ("as I did in the last assignment"). Remove them.
- **Bare site names as references.** Link each to the exact page.
- **One QA pass called "done".** Errors survived a pass that was called complete. Repeat every pass after every fix: raising one table's font size once wrapped its numbers.

---

## 11. This deck

- **Length:** about 10 slides for the talk, plus backup slides in an appendix for Q&A. The slot is 20 minutes, including 5 of Q&A (the syllabus), so the talk itself runs about 15 minutes: about 90 seconds a slide. The proposed slide-by-slide content is in `docs/analysis_plan.md`; change it there through a pull request.
- **Audience and goal:** the instructor and the class, in a group presentation where every member presents. The deck must stand on its own when read after the talk.
- **Speaker notes** (an addition for this team; the earlier decks had none): each slide's notes name its presenter, give the talking points, and list the results file behind every number on the slide.
- **No logo.** Do not invent one for the team.
- **The current draft** (`slides/steam_discounts_slides.pptx`, built before this guide) uses Calibri, an olive and rust palette and beige model boxes. Its content and numbers are a starting point, but every slide must be redrawn to this guide.
- **File names:** keep one working deck in `slides/` (`steam_discounts_presentation.pptx`, with `steam_discounts_presentation.pdf` exported next to it). Do not keep "final", "v2" or "Danny's copy" files: git keeps the history.

---

## 12. Building and changing the deck

**Who edits.** A `.pptx` file is binary, so git cannot merge two people's changes to it. Only one person edits the deck at a time:

1. Say so in the team chat or the pull request ("I'm editing the deck until 6 pm").
2. Pull `main`, make a branch, edit, export the PDF, commit the `.pptx` and `.pdf` together, push, and open a pull request.
3. Nobody else touches the deck until that pull request is merged.

Reviewers look at the PDF in the pull request.

**Building with a script (optional).** The first version can be built with python-pptx (`uv add python-pptx` in `submission/`; the build scripts go in `slides/build/`), using the exact numbers in this guide. After that first build, **every change happens in place**: open the saved deck, change only the shapes that need it, and save. Never rebuild the whole deck from the script, because that overwrites everyone's hand edits. To redraw one slide, clear that slide's shapes (keeping its title placeholder) and draw it again. Back up the deck first, and compare its text and shape positions with the last exported PDF so hand edits are not lost: on an earlier deck, the author moved a step by hand, and a rebuild would have undone it.

**Technical details that cause silent errors:**

- PowerPoint's default template is 4:3. Set the slide size to 13.333 × 7.5 in and stretch the master's placeholders to match.
- Give each shape no theme style (no shadow, no theme outline) and text boxes no inner margins.
- Use the slide layout that has a real title placeholder for every content slide; use a blank layout only for the cover and statement slides.
- A grouped shape built by a script must have its extents recalculated after its last child is added. A group saved at size zero shows in LibreOffice but disappears from PowerPoint's PDF export.
- Set the file's author property to "Team Rocket", not a person's name.

**Exporting the PDF** (any member, on Windows or a Mac, once the fonts in section 3 are installed):

- Export from PowerPoint (File → Export, or Save As → PDF) to `slides/steam_discounts_presentation.pdf`.
- Confirm the PDF embeds only Georgia, Liberation Sans and (for equations) Cambria Math: `uv run --no-project --with pymupdf python -c "import pymupdf; d = pymupdf.open('slides/steam_discounts_presentation.pdf'); print(sorted({f[3] for p in d for f in p.get_fonts()}))"`. Names may carry a six-letter prefix such as `ABCDEF+`; that is normal.
- If the check lists Arial or any other substitute, export with LibreOffice instead: `soffice --headless --norestore --convert-to pdf --outdir slides slides/steam_discounts_presentation.pptx` (on Windows the program is `C:\Program Files\LibreOffice\program\soffice.exe`). LibreOffice uses installed fonts; if it still substitutes on a Mac, copy the font files into `~/Library/Application Support/LibreOffice/4/user/fonts/` and export again.
- PowerPoint is the real renderer: judge final spacing in PowerPoint and in the exported PDF.

---

## 13. Checks before a deck is shared

Run these as separate passes. Fixes break things, so after each round of fixes rerun the automated checks (pass 1) and look again at every slide you changed (pass 2). Run all six passes in full on the version that goes to the instructor. With the time we have, a slide that meets section 1 and the page frame and is within a few hundredths of an inch elsewhere is done; do not spend a round of checks on a measurement no reader would notice.

1. **Automated checks** on the exported PDF (a script can flag these; look at each flag before dismissing it):
   - any text within 20 pt of the left or right edge, or 8 pt of the bottom;
   - any text below 9.4 pt;
   - em dashes, banned words (section 5), and the words "McKinsey" or "mck";
   - any empty area at least 2.6 in wide and 0.95 in tall inside the body (x 0.5 to 12.83, y 1.62 to 6.78), counting empty navy as empty. This flag also fires on natural gaps, such as under the floating bars of a waterfall, so look before dismissing it.
2. **Design pass:** render every slide and look at each at full size. Check for:
   - overlaps, clipping, and wrapped numbers;
   - a single word alone on the last line of a paragraph or title;
   - anything past the margins, and large empty areas;
   - discs and numbers misaligned, and charts not reaching `BOT`;
   - more than one accent color, and any font other than Georgia and Liberation Sans (Cambria Math only in equations);
   - "nan", "None" or an empty cell where a number should be (a script once printed "nan" in a table);
   - a shadow on any line or shape (new connectors pick up the theme's shadow unless their style is removed);
   - a hyperlink split across two lines, or a full stop left alone after one.
3. **Story pass:** read only the titles, in order. They must tell the whole story and each must contain the slide's finding.
4. **Content pass:** trace every number on every slide to its results file (the speaker notes list them), check every claim against `submission/docs/DECISIONS.md`, and check every citation.
5. **Writing pass:** proofread every slide, notes and speaker notes included. Run the writing check on an exported text copy of the deck (`grep -nEi "—|delve|leverag|seamless|unlock|game.chang|cutting.edge|tapestry|holistic|synerg|empower|transformative|revolutioni|pivotal|crucial|mckinsey"`; also read every "robust" and "leverage" to confirm it is the technical sense), then reread after any hand edit.
6. **Privacy pass:** no student IDs, emails or personal details beyond the team's names on the cover; no raw IsThereAnyDeal data; IsThereAnyDeal credited wherever its prices appear; the file's author property is "Team Rocket".
