"""McKinsey-style plotting helpers (copied from the MGT 634 session 8 course folder, 2 Dec 2026).

Matched to a McKinsey Global Institute reference exhibit ("mckinsey chart.png"; McKinsey's material, not included in this repository). Colors, grays, tick lengths and
text sizes were measured from the reference image's pixels. The reference uses
McKinsey's proprietary fonts (McKinsey Sans and Bower). Substitutes:
Helvetica Neue (macOS) for all text, and Georgia Bold for the big headline
numbers. McKinsey's own PowerPoint exhibits set titles and callouts in Georgia
Bold (a McKinsey slide sample, not included in this repository). Scored by pixel
overlap with that slide's "~82%" and "54%", Georgia Bold reaches 0.83 and 0.50,
against 0.42 and 0.26 for Literata and at most 0.52 and 0.34 for the other
serifs tested. Georgia ships with macOS and Windows.
Where it is missing (Linux, HPC), Gelasio, an open-source font with Georgia's
letter widths, is used if installed, and the bundled Literata Callout otherwise.

The text font is picked from what the machine has. Helvetica Neue only exists on
macOS, so elsewhere (Linux servers, HPC clusters) the bundled Liberation Sans (same
letter widths as Helvetica and Arial) is used instead. Set the MCK_SANS environment
variable to force a family.

Usage:
    import matplotlib.pyplot as plt
    import mck_style as mck

    mck.apply()
    fig = plt.figure()
    ...
    mck.save(fig, "out.png")
"""

import os
import subprocess
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.patches import Rectangle
from PIL import Image
from matplotlib.ticker import AutoMinorLocator, MultipleLocator

STYLE_FILE = Path(__file__).with_name("mckinsey.mplstyle")
FONT_DIR = Path(__file__).with_name("fonts")

# Register the bundled fonts so matplotlib can find them by family name
for _font in sorted(FONT_DIR.glob("*.ttf")):
    font_manager.fontManager.addfont(str(_font))

# Data colors, in the order the reference stacks them (bottom to top)
CYAN = "#01A9F4"        # primary series / the hero (US)
NAVY = "#051D2C"        # near-black navy (China)
BLUE = "#2151FF"        # electric blue (Eurozone)
DEEP_BLUE = "#1537BA"   # deep blue (Other EU and UK)
TURQUOISE = "#1EE9DB"   # turquoise (Other high-income OECD)
GRAY = "#CCCCCC"        # "rest of world" / everything else, always last
PALETTE = [CYAN, NAVY, BLUE, DEEP_BLUE, TURQUOISE, GRAY]

# Neutrals
BLACK = "#000000"       # titles, legend text, category labels, values, annotations
TICK_TEXT = "#656565"   # axis tick labels and the baseline
GRID = "#9D9D9D"        # major gridlines (and y major ticks, so gridlines overhang)
TICK = "#A1A1A1"        # y minor ticks
XTICK_MAJOR = "#A7A7A7"
XTICK_MINOR = "#D9D9D9"
RULE = "#C8C8C8"        # row separators in bar tables
ANNOT = "#424242"       # thin annotation rules

def _pick_serif():
    """Headline-number serif: Georgia, then Gelasio (same widths), then the bundled Literata Callout."""
    forced = os.environ.get("MCK_SERIF")
    have = {f.name for f in font_manager.fontManager.ttflist}
    for family in ([forced] if forced else []) + ["Georgia", "Gelasio", "Literata Callout"]:
        if family in have:
            return family
    return "DejaVu Serif"


SERIF = _pick_serif()


def _pick_sans():
    """First installed family from the preference list (bundled fonts count as installed)."""
    forced = os.environ.get("MCK_SANS")
    have = {f.name for f in font_manager.fontManager.ttflist}
    for family in ([forced] if forced else []) + ["Helvetica Neue", "Liberation Sans", "Arial",
                                                  "Helvetica", "DejaVu Sans"]:
        if family in have:
            return family
    return "DejaVu Sans"


SANS = _pick_sans()

# Text sizes (pt) for a 7.28 x 5.75 in figure
SIZE_BODY = 8.0         # ticks, legend, bar labels, values
SIZE_TITLE = 9.5        # chart title
SIZE_UNIT = 9.5         # bold unit line under a headline number ("trillion")
SIZE_STAT = 8.5         # bold italic stat under the unit ("4.0×")
SIZE_NOTE = 8.8         # italic annotations ("4.2x increase", "GDP multiple")
SIZE_BIG = 16.8         # headline serif numbers (Georgia Bold); tall digits within 2% of the old Literata height

SAVE_DPI = 600          # PNG resolution; the PDF and SVG outputs are vector


def apply():
    """Activate the style for every plot that follows."""
    plt.style.use(STYLE_FILE)
    # Point every text setting at the family that exists on this machine
    plt.rcParams.update({
        "font.sans-serif": [SANS, "DejaVu Sans"],
        "mathtext.rm": SANS, "mathtext.it": SANS + ":italic", "mathtext.bf": SANS + ":bold",
        "mathtext.sf": SANS, "mathtext.cal": SANS,
        "font.serif": [SERIF, "DejaVu Serif"],
    })


def fmt(v):
    """Reference number format: 175 -> '175', 6.4 -> '6.4', 0.9 -> '0.9'."""
    return f"{v:.0f}" if abs(v) >= 10 else f"{v:.1f}"


def _esc(s):
    """Escape '$' so plain text is never parsed as mathtext."""
    return s.replace("$", r"\$")


def sup(s, marker, bold=False):
    """Append a footnote marker: sup("Eurozone", 2) -> 'Eurozone²' (mathtext)."""
    m = rf"\mathbf{{{marker}}}" if bold else str(marker)
    return _esc(s) + rf"$^{{{m}}}$"


def rich_text(fig, x, y, parts, size=SIZE_TITLE, color=BLACK):
    """Draw text runs side by side in figure coordinates (baseline at y).

    parts: list of (string, props) where props are Text kwargs (weight, style...).
    Strings may carry footnote markers made with sup(). Returns the x position
    just after the last run.
    """
    # Measure at the save resolution; glyph hinting makes widths DPI dependent
    screen_dpi = fig.dpi
    fig.set_dpi(SAVE_DPI)
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    inv = fig.transFigure.inverted()
    for s, props in parts:
        props = dict(props)
        fs = props.pop("size", size)
        t = fig.text(x, y, s, fontsize=fs, color=color, ha="left", va="baseline", **props)
        x = inv.transform((t.get_window_extent(renderer).x1, 0))[0]
    fig.set_dpi(screen_dpi)
    return x


def title(fig, bold, rest="", footnote=None, x=0.055, y=0.955):
    """Flush-left title: bold subject, footnote marker, regular units/qualifier.

    Example: title(fig, "Household net worth,", "$ trillion (nominal)", footnote=1)
    """
    lead = sup(bold, footnote, bold=True) if footnote is not None else _esc(bold)
    parts = [(lead, {"weight": "bold"})]
    if rest:
        parts.append((" " + _esc(rest), {}))
    return rich_text(fig, x, y, parts, size=SIZE_TITLE)


def legend_row(fig, labels, colors, x=0.055, y=0.905, footnotes=None, gap=0.0165):
    """One frameless row of square swatches and labels, in stack order."""
    fig.canvas.draw()
    fw, fh = fig.get_size_inches()
    sq_h = SIZE_BODY * 0.80 / 72 / fh
    sq_w = sq_h * fh / fw
    footnotes = footnotes or [None] * len(labels)
    for lab, col, fn in zip(labels, colors, footnotes):
        fig.add_artist(Rectangle((x, y - sq_h * 0.06), sq_w, sq_h, transform=fig.transFigure,
                                 facecolor=col, edgecolor="none"))
        x += sq_w + 0.0055
        text = sup(lab, fn) if fn is not None else _esc(lab)
        x = rich_text(fig, x, y, [(text, {})], size=SIZE_BODY) + gap
    return x


def style_value_axis(ax, major, minor_div=4, both_sides=True):
    """Gridlines at major steps with short gray minor ticks between them.

    Major ticks share the gridline color, so each gridline overhangs the plot
    edge slightly, as in the reference. Minor ticks sit on both sides.
    """
    ax.yaxis.set_major_locator(MultipleLocator(major))
    ax.yaxis.set_minor_locator(AutoMinorLocator(minor_div))
    ax.tick_params(axis="y", which="both", left=True, right=both_sides,
                   labelleft=True, labelright=False, width=0.5)
    ax.tick_params(axis="y", which="major", length=4.3, color=GRID)
    ax.tick_params(axis="y", which="minor", length=2.2, color=TICK)


def style_year_axis(ax, start, end, major=5, pad=(0.3, 0.3)):
    """Gray baseline, a short tick every year, a longer labeled tick every `major`."""
    ax.set_xlim(start - pad[0], end + pad[1])
    ax.xaxis.set_major_locator(MultipleLocator(major))
    ax.xaxis.set_minor_locator(MultipleLocator(1))
    ax.tick_params(axis="x", which="major", length=4.3, width=0.5, color=XTICK_MAJOR)
    ax.tick_params(axis="x", which="minor", length=2.2, width=0.5, color=XTICK_MINOR)
    ax.spines["bottom"].set_color(TICK_TEXT)
    ax.spines["bottom"].set_linewidth(0.6)


def stacked_area(ax, x, series, colors=None):
    """Stack series bottom to top with no seams between layers."""
    colors = colors or PALETTE[: len(series)]
    polys = ax.stackplot(x, *series, colors=colors, linewidth=0.3)
    for p, c in zip(polys, colors):
        p.set_edgecolor(c)
    return polys


def marker(ax, x, y, drop_line=True):
    """Black dot on the data with a dotted drop line to the baseline. The dot draws
    above callout backings (zorder 7), so a callout placed just above it never clips it."""
    ax.plot([x], [y], "o", color=BLACK, ms=3.0, zorder=9, clip_on=False)
    if drop_line:
        ax.plot([x, x], [ax.get_ylim()[0], y], color=BLACK, lw=0.8,
                ls=(0, (1.0, 1.2)), zorder=5, clip_on=False)


def callout(ax, xy, big, unit=None, sub=None):
    """Headline number block centered at xy (baseline of the big number, data
    coords): big bold serif figure, bold sans unit below, bold italic stat below
    that. Every line gets a white backing so gridlines break around the whole
    block, not only the number.
    """
    kw = dict(ha="center", va="baseline", textcoords="offset points", annotation_clip=False)
    # Baseline offsets (pt): the reference's "$130 / trillion / 4.0×" spacing (10.1, 21.6),
    # opened by 2.4 pt so the unit clears the descenders of Georgia's old-style 3, 4, 5, 7 and 9
    lines = [(big, 0.0, dict(fontfamily=SERIF, fontweight="bold", fontsize=SIZE_BIG), 1.5)]
    if unit:
        lines.append((unit, -12.5, dict(fontfamily=SANS, fontweight="bold", fontsize=SIZE_UNIT), 1.2))
    if sub:
        lines.append((sub, -24.0, dict(fontfamily=SANS, fontweight="bold", fontstyle="italic",
                                       fontsize=SIZE_STAT), 1.2))
    # White backings first (invisible text, zorder 7), then every line of text on top (zorder 8),
    # so gridlines break around the whole block and no backing clips a descender above it
    for txt, dy, props, pad in lines:
        ax.annotate(txt, xy, xytext=(0, dy), color="none", zorder=7,
                    bbox=dict(fc="white", ec="none", pad=pad), **props, **kw)
    for txt, dy, props, _ in lines:
        ax.annotate(txt, xy, xytext=(0, dy), color=BLACK, zorder=8, **props, **kw)


def note(ax, xy, text, ha="center", bold=False, **kw):
    """Italic annotation text in data coords (e.g. '4.2x\\nincrease')."""
    return ax.text(*xy, text, ha=ha, va="baseline", fontstyle="italic",
                   fontweight="bold" if bold else "normal", fontsize=SIZE_NOTE,
                   color=BLACK, clip_on=False, linespacing=1.25, **kw)


def rule(ax, start, end, color=BLACK, lw=0.6):
    """Thin straight line between two data points (annotation connector)."""
    ax.plot([start[0], end[0]], [start[1], end[1]], color=color, lw=lw, clip_on=False,
            solid_capstyle="butt", zorder=4)


def arrow(ax, start, end):
    """Thin black arrow with a small solid head."""
    ax.annotate("", xy=end, xytext=start, annotation_clip=False,
                arrowprops=dict(arrowstyle="-|>,head_length=0.55,head_width=0.2",
                                color=BLACK, lw=0.6, shrinkA=0, shrinkB=0))


def leader(ax, start, end, rad=14):
    """Thin curved elbow from a label (start) down to a point (end)."""
    ax.annotate("", xy=end, xytext=start, annotation_clip=False,
                arrowprops=dict(arrowstyle="-", color=BLACK, lw=0.6, shrinkA=0, shrinkB=0,
                                connectionstyle=f"angle,angleA=0,angleB=90,rad={rad}"))


def bar_table(ax, labels, values, colors, heading=None, sort=True, bar_start=0.37,
              inside_threshold=0.85):
    """Horizontal bars laid out like a table: label column on the left, bars,
    direct value labels, thin gray rules between rows, no axes or gridlines.
    Largest value on top by default. The top bar's value sits inside its end.
    """
    labels, values, colors = list(labels), np.asarray(values, float), list(colors)
    if sort:
        order = np.argsort(-values, kind="stable")
        labels, values = [labels[i] for i in order], values[order]
        colors = [colors[i] for i in order]
    n, vmax = len(values), values.max()
    ax.set_xlim(0, 1)
    ax.set_ylim(n - 0.5, -0.5)
    ax.axis("off")
    bar_w = 1 - bar_start
    for i, (lab, v, c) in enumerate(zip(labels, values, colors)):
        w = bar_w * v / vmax
        ax.barh(i, max(w, 0.004), left=bar_start, height=0.72, color=c, linewidth=0)
        ax.text(0.0, i, lab, ha="left", va="center", fontsize=SIZE_BODY, color=BLACK)
        inside = v / vmax >= inside_threshold
        ax.text(bar_start + w + (-0.008 if inside else 0.012), i, fmt(v),
                ha="right" if inside else "left", va="center", fontsize=SIZE_BODY, color=BLACK)
        if i < n - 1:
            ax.plot([0, 1], [i + 0.5, i + 0.5], color=RULE, lw=0.6, clip_on=False)
    if heading:
        ax.text(0.0, -0.86, heading, ha="left", va="baseline", fontsize=SIZE_BODY,
                fontweight="bold", color=BLACK)


def table(ax, columns, rows, col_right, bold_rows=(), label_x=0.0):
    """Text table in the exhibit style: bold header over a black rule, thin gray
    rules between rows, first column left-aligned, other columns right-aligned.

    columns: header strings. rows: lists of strings, one per column.
    col_right: right edge (0..1) of each column after the first.
    bold_rows: row indexes to set in bold (e.g. a totals or averages row).
    """
    n = len(rows)
    head_lines = max(c.count("\n") + 1 for c in columns)
    ax.set_xlim(0, 1)
    ax.set_ylim(n - 0.5, -0.9 - 0.7 * head_lines)
    ax.axis("off")
    kw = dict(va="center", fontsize=SIZE_BODY, color=BLACK)
    # Headers sit on the rule, bottom-aligned, so one- and two-line headers line up
    hk = dict(va="bottom", fontsize=SIZE_BODY, color=BLACK, fontweight="bold", linespacing=1.15)
    ax.text(label_x, -0.72, _esc(columns[0]), ha="left", **hk)
    for head, xr in zip(columns[1:], col_right):
        ax.text(xr, -0.72, _esc(head), ha="right", **hk)
    ax.plot([0, 1], [-0.5, -0.5], color=BLACK, lw=0.8, clip_on=False)
    for i, row in enumerate(rows):
        weight = "bold" if i in bold_rows else "normal"
        ax.text(label_x, i, _esc(row[0]), ha="left", fontweight=weight, **kw)
        for cell, xr in zip(row[1:], col_right):
            ax.text(xr, i, _esc(cell), ha="right", fontweight=weight, **kw)
        if i < n - 1:
            ax.plot([0, 1], [i + 0.5, i + 0.5], color=RULE, lw=0.6, clip_on=False)
    ax.plot([0, 1], [n - 0.5, n - 0.5], color=BLACK, lw=0.8, clip_on=False)


def save(fig, path, dpi=SAVE_DPI, formats=("pdf", "svg", "png")):
    """Save the chart so it stays sharp at any zoom.

    `path` sets the base name; its extension is ignored. Writes, by default:
      name.pdf  vector, fonts embedded (TrueType). The primary deliverable: text,
                lines and markers are redrawn at every zoom level, so they never blur.
      name.svg  vector, text converted to outlines, for web pages and Office apps
                (looks identical everywhere, even where the fonts are not installed).
      name.png  600 dpi raster, opaque RGB, dpi tag embedded; only for tools that
                cannot take vector files. Any raster blurs under deep zoom.
    Returns the written paths, PDF first. Open the PDF to view the chart.
    """
    base = Path(path).with_suffix("")
    kw = dict(facecolor="white", bbox_inches="tight", pad_inches=0.15)
    written = []
    for ext in formats:
        out = base.with_suffix("." + ext)
        if ext == "png":
            fig.savefig(out, dpi=dpi, **kw)
            with Image.open(out) as im:
                rgb = im.convert("RGB")
            rgb.save(out, dpi=(dpi, dpi), optimize=True)
        else:
            fig.savefig(out, **kw)
        written.append(out)
    _clear_quarantine(written)
    return written


def show(path):
    """Open the chart's vector PDF in the system viewer (Preview on macOS)."""
    pdf = Path(path).with_suffix(".pdf")
    _clear_quarantine([pdf])
    if sys.platform == "win32":
        os.startfile(str(pdf.resolve()))
    else:
        subprocess.run(["open" if sys.platform == "darwin" else "xdg-open", str(pdf.resolve())], check=False)


def _clear_quarantine(paths):
    """Drop macOS's quarantine flag, which stopped Preview opening files in this folder."""
    if sys.platform == "darwin":
        for p in paths:
            subprocess.run(["xattr", "-d", "com.apple.quarantine", str(p)], capture_output=True)
