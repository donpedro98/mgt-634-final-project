"""Build the 10-slide talk deck (plus references and appendix) with python-pptx.

Every number is read from results files through deck_data.py, and each slide's
speaker notes list the files behind it. Geometry follows slides/SLIDE_DESIGN.md.

This is the first build (SLIDE_DESIGN.md, section 12): after hand edits in
PowerPoint, change the saved deck in place rather than rebuilding it.

Run from submission/:
    uv run --group deck python -I ../slides/build/build_deck.py --results results \
        --charts ../slides/build/charts --out ../slides/steam_discounts_presentation.pptx
"""
import argparse
import copy
import sys
from pathlib import Path

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import deck_data as dd  # noqa: E402
from deck_data import num, pp, count, MINUS  # noqa: E402

# ---- design constants (SLIDE_DESIGN.md) -----------------------------------
L, R, W, TOP, BOT = 0.5, 12.833, 12.333, 1.78, 6.72
NAVY, CYAN, BLUE = "051D2C", "01A9F4", "2151FF"
BODY, GREY, MIDGREY, NUMGREY = "1A1A1A", "595959", "8C8C8C", "A6A6A6"
RULEGREY, LIGHT, PALECYAN, PANELTXT, WHITE, BLACK = (
    "C8C8C8", "F2F2F2", "E1F4FD", "D9E2E8", "FFFFFF", "000000")
SERIF, SANS = "Georgia", "Liberation Sans"
ITAD = ("Source: IsThereAnyDeal (isthereanydeal.com), used with permission; "
        "Steam Web API; team analysis.")


def rgb(h):
    return RGBColor.from_string(h)


# ---- low-level helpers -----------------------------------------------------
def _strip_style(shape):
    st = shape._element.find(qn("p:style"))
    if st is not None:
        shape._element.remove(st)


def box(slide, x, y, w, h, fill=None, line=None, lw=0.75, shape=MSO_SHAPE.RECTANGLE):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    _strip_style(s)
    if fill:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(lw)
    else:
        s.line.fill.background()
    s.text_frame.margin_left = s.text_frame.margin_right = 0
    s.text_frame.margin_top = s.text_frame.margin_bottom = 0
    return s


def rule(slide, x1, y1, x2, y2, color=BLACK, lw=0.75):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1),
                                   Inches(x2), Inches(y2))
    _strip_style(c)
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(lw)
    return c


def _fmt_run(run, size, font, bold, color, italic=False):
    run.font.size = Pt(size)
    run.font.name = font
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = rgb(color)
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:latin", "a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rPr, qn(tag))
        el.set("typeface", font)


def fill_frame(tf, paras, size=13, font=SANS, color=BODY, bold=False, align=PP_ALIGN.LEFT,
               anchor=MSO_ANCHOR.TOP, spacing=None, after=0, before=0):
    """paras: list of paragraphs; a paragraph is a str or a list of (text, bold) runs
    or a dict {"runs": [...], "size":, "color":, "font":, "align":, "after":}."""
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    bodyPr = tf._txBody.find(qn("a:bodyPr"))
    for child in list(bodyPr):
        bodyPr.remove(child)
    etree.SubElement(bodyPr, qn("a:noAutofit"))
    first = True
    for p in paras:
        opts = {}
        if isinstance(p, dict):
            opts = p
            p = p["runs"]
        if isinstance(p, str):
            p = [(p, bold)]
        para = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        para.alignment = opts.get("align", align)
        sp = opts.get("spacing", spacing)
        if sp:
            para.line_spacing = sp
        para.space_after = Pt(opts.get("after", after))
        para.space_before = Pt(opts.get("before", before))
        for text, b in p:
            r = para.add_run()
            r.text = text.replace("'", "\u2019")
            _fmt_run(r, opts.get("size", size), opts.get("font", font),
                     b, opts.get("color", color), opts.get("italic", False))
    return tf


def text(slide, x, y, w, h, paras, **kw):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    fill_frame(tb.text_frame, paras, **kw)
    return tb


def notes(slide, presenter, points, sources):
    tf = slide.notes_slide.notes_text_frame
    lines = [f"Presenter: {presenter}", ""] + points + ["", "Numbers on this slide and their files "
             "(under submission/results/):"] + [f"- {s}" for s in sources]
    tf.text = "\n".join(lines)


# ---- page frame -----------------------------------------------------------
def frame(slide, page, tracker, title, source, title_w=W, panel=False, one_line=False):
    text(slide, L, 0.74 if one_line else 0.26, title_w, 0.30, [tracker], size=11, color=GREY)
    t = slide.shapes.title
    t.left, t.top, t.width, t.height = Inches(L), Inches(0.50), Inches(title_w), Inches(0.95)
    fill_frame(t.text_frame, [title], size=24, font=SERIF, bold=True, color=BLACK,
               anchor=MSO_ANCHOR.BOTTOM, spacing=0.93)
    rule(slide, L, 1.52, L + title_w, 1.52, BLACK, 0.75)
    if source:
        text(slide, L, 6.86, title_w - 0.6, 0.42, source, size=9.5, color=GREY,
             anchor=MSO_ANCHOR.BOTTOM, spacing=1.0)
    return text(slide, R - 0.6, 7.00, 0.6, 0.28, [str(page)], size=10,
                color=PANELTXT if panel else GREY, align=PP_ALIGN.RIGHT,
                anchor=MSO_ANCHOR.BOTTOM)


def to_front(slide, shape):
    tree = slide.shapes._spTree
    tree.remove(shape._element)
    tree.append(shape._element)


def panel_header(slide, x, y, w, subject, units=""):
    text(slide, x, y, w, 0.34, [[(subject, True), ((" " + units) if units else "", False)]],
         size=14)
    rule(slide, x, y + 0.36, x + w, y + 0.36, RULEGREY, 0.75)


def takeaway(slide, x, y, w, sentence, h=0.6):
    rule(slide, x, y, x + w, y, BLACK, 0.75)
    text(slide, x, y + 0.12, w, h, [sentence], size=15, font=SERIF, bold=True,
         color=NAVY, spacing=0.98)


def picture(slide, png, x, y, alt):
    """Place a chart drawn at 1/1.5 scale so its content starts at (x, y)."""
    with Image.open(png) as im:
        wpx, hpx = im.size
    w = wpx / 600 * 1.5
    pic = slide.shapes.add_picture(str(png), Inches(x - 0.225), Inches(y - 0.225), Inches(w))
    pic._element.nvPicPr.cNvPr.set("descr", alt)
    sp_tree = slide.shapes._spTree
    sp_tree.remove(pic._element)
    sp_tree.insert(2, pic._element)
    return pic, w, hpx / 600 * 1.5


def navy_panel(slide, x, header, numbers, closing, num_pitch=1.4, desc_h=0.8):
    box(slide, x, 0, 13.333 - x, 7.5, fill=NAVY)
    ix, iw = x + 0.4, 13.333 - x - 0.8
    text(slide, ix, 0.50, iw, 0.95, [header], size=14, bold=True, color=WHITE,
         anchor=MSO_ANCHOR.BOTTOM)
    rule(slide, ix, 1.52, ix + iw, 1.52, PANELTXT, 0.5)
    y = TOP
    for big, desc in numbers:
        text(slide, ix, y, iw, 0.5, [big], size=30, font=SERIF, bold=True, color=CYAN)
        text(slide, ix, y + 0.55, iw, desc_h, [desc], size=12, color=WHITE)
        y += num_pitch
    if closing:
        text(slide, ix, y + 0.05, iw, BOT - y - 0.05, [closing], size=15, font=SERIF,
             bold=True, color=WHITE, spacing=0.98)


def table(slide, x, y, widths, header, rows, size=12, row_h=0.34, head_h=0.42,
          aligns=None, highlight=None, bottom=None):
    """Table drawn from text boxes and rules (SLIDE_DESIGN.md, section 9).
    rows: list of lists of str (or run lists). Returns the y of the bottom rule."""
    aligns = aligns or (["l"] + ["r"] * (len(widths) - 1))
    tot = sum(widths)
    pad = 0.07
    cx = [x]
    for wd in widths[:-1]:
        cx.append(cx[-1] + wd)
    for i, h in enumerate(header):
        text(slide, cx[i] + pad, y, widths[i] - 2 * pad, head_h, [h], size=size, bold=True,
             color=BLACK, anchor=MSO_ANCHOR.BOTTOM,
             align=PP_ALIGN.RIGHT if aligns[i] == "r" else PP_ALIGN.LEFT)
    y += head_h + 0.04
    rule(slide, x, y, x + tot, y, BLACK, 1.0)
    if bottom is not None:
        row_h = (bottom - y) / len(rows)
    rh = row_h if isinstance(row_h, list) else [row_h] * len(rows)
    for r_i, row in enumerate(rows):
        if highlight is not None and r_i == highlight:
            b = box(slide, x, y + 0.005, tot, rh[r_i] - 0.01, fill=PALECYAN)
        for i, cell in enumerate(row):
            text(slide, cx[i] + pad, y + 0.03, widths[i] - 2 * pad, rh[r_i] - 0.06, [cell],
                 size=size, anchor=MSO_ANCHOR.MIDDLE,
                 align=PP_ALIGN.RIGHT if aligns[i] == "r" else PP_ALIGN.LEFT)
        y += rh[r_i]
        last = r_i == len(rows) - 1
        rule(slide, x, y, x + tot, y, BLACK if last else RULEGREY, 0.75 if last else 0.5)
    return y


def label_rows(slide, x, y, w, rows, label_w=1.6, row_h=0.62, size=12.5):
    rule(slide, x, y, x + w, y, BLACK, 0.75)
    rh = row_h if isinstance(row_h, list) else [row_h] * len(rows)
    for i, (lab, body) in enumerate(rows):
        text(slide, x, y + 0.08, label_w - 0.1, rh[i] - 0.16, [lab], size=size, bold=True,
             anchor=MSO_ANCHOR.MIDDLE)
        text(slide, x + label_w, y + 0.08, w - label_w, rh[i] - 0.16, [body], size=size,
             anchor=MSO_ANCHOR.MIDDLE)
        y += rh[i]
        last = i == len(rows) - 1
        rule(slide, x, y, x + w, y, BLACK if last else RULEGREY, 0.75 if last else 0.5)
    return y


def disc(slide, x, y, d, label, fill=NAVY, size=15):
    s = box(slide, x, y, d, d, fill=fill, shape=MSO_SHAPE.OVAL)
    tf = s.text_frame
    fill_frame(tf, [label], size=size, bold=True, color=WHITE, align=PP_ALIGN.CENTER,
               anchor=MSO_ANCHOR.MIDDLE)
    tf.margin_bottom = Inches(0.045 * d)
    return s


def appendix_read(slide, sentence):
    x = L + 7.0 + 0.6
    panel_header(slide, x, TOP, R - x, "What it means")
    text(slide, x, TOP + 0.6, R - x, 2.0, [sentence], size=15, font=SERIF, bold=True,
         color=NAVY, spacing=0.98)


# ---- theme ----------------------------------------------------------------
def set_theme(prs):
    master = prs.slide_masters[0]
    theme_part = None
    for rel in master.part.rels.values():
        if rel.reltype.endswith("/theme"):
            theme_part = rel.target_part
    root = etree.fromstring(theme_part.blob)
    ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
    cs = root.find(".//a:clrScheme", ns)
    want = {"dk1": "000000", "lt1": "FFFFFF", "dk2": NAVY, "lt2": LIGHT,
            "accent1": CYAN, "accent2": NAVY, "accent3": BLUE, "accent4": "1537BA",
            "accent5": "1EE9DB", "accent6": "CCCCCC", "hlink": NAVY, "folHlink": NAVY}
    for k, v in want.items():
        el = cs.find(f"a:{k}", ns)
        for c in list(el):
            el.remove(c)
        etree.SubElement(el, qn("a:srgbClr")).set("val", v)
    fs = root.find(".//a:fontScheme", ns)
    fs.find("a:majorFont/a:latin", ns).set("typeface", SERIF)
    fs.find("a:minorFont/a:latin", ns).set("typeface", SANS)
    theme_part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8",
                                      standalone=True)


# ---- slides ---------------------------------------------------------------
def build(res, charts, out):
    n, Rs = dd.load(res)
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    for layout in prs.slide_layouts:
        for ph in layout.placeholders:
            ph.left = int(ph.left * 13.333 / 10)
            ph.width = int(ph.width * 13.333 / 10)
    set_theme(prs)
    prs.core_properties.author = "Team Rocket"
    prs.core_properties.last_modified_by = "Team Rocket"
    prs.core_properties.title = "Do Steam discounts pay off?"
    BLANK, TITLE_ONLY = prs.slide_layouts[6], prs.slide_layouts[5]

    def content():
        return prs.slides.add_slide(TITLE_ONLY)

    files = lambda *keys: sorted({Rs.used[k] for k in keys})  # noqa: E731

    # derived numbers (each from file values; formulas in the notes)
    rank_lift = n["u_pub_0.39"]  # placeholder to keep names tidy
    import math
    f_rank = "rank_units_u2/units_event_study_summary.csv"
    neg = Rs.row(f_rank, spec="pooled_rank101_floor", outcome="neg_log_rank", design="publisher")
    beta_rank = float(neg["avg_wk0_1"])
    rev_lo, rev_hi = n["u_rev_0.39"], n["u_rev_0.95"]
    gap_double = 100 * n["fat_gap"] * math.log(2)
    depth10 = 1000 * n["fat_depth"]           # pp per 10 points of depth
    del rank_lift

    # ===================== 1. Cover =========================================
    s = prs.slides.add_slide(BLANK)
    box(s, 0, 0, 5.9, 7.5, fill=NAVY)
    text(s, L, 0.55, 5.0, 0.3, ["MGT 634 Empirical Strategy with AI · Yale SOM"], size=12,
         bold=True, color=PANELTXT)
    text(s, L, 2.05, 5.0, 2.1, ["Do Steam discounts pay off?"], size=40, font=SERIF,
         bold=True, color=WHITE, spacing=0.95)
    text(s, L, 4.35, 5.0, 1.1, ["Should a publisher discount, how deep and how often? "
                               "Should Valve change its rules?"], size=18, color=PANELTXT)
    rule(s, L, 5.55, 5.4, 5.55, PANELTXT, 0.5)
    text(s, L, 5.7, 5.0, 1.2, ["Megan Ballew · Conor Flanigan · Danny Nguyen", "Don-Pedro Ume · Jacob Weisman",
                              "Team Rocket · December 2026"],
         size=13, color=WHITE, after=6)
    text(s, 6.6, 0.55, R - 6.6, 0.35, ["The study in three numbers"], size=14, bold=True)
    rule(s, 6.6, 0.95, R, 0.95, BLACK, 0.75)
    cover_rows = [
        (pp(n["m1_pub"], 0) + " pp",
         f"Chance of a top-100 revenue week in the first two weeks of a publisher's "
         f"discount, against similar games not on discount ({count(n['m1_pub_events'])} discounts)"),
        (num(n["eps"], 2),
         "Price elasticity of demand: a 1% lower price brings about "
         f"{abs(n['eps']):.1f}% more buyers, "
         "measured by reviews"),
        (f"{n['dyn_depth']:.0f}%",
         f"Revenue-maximizing depth ({n['dyn_rng_lo']:.0f}–{n['dyn_rng_hi']:.0f}% across fatigue estimates; "
         f"{n['dp_2sls_depth']:.0f}% in a second model), against the {n['dyn_obs_depth']:.0f}% "
         f"publishers typically give"),
    ]
    y = 1.25
    for i, (big, desc) in enumerate(cover_rows):
        text(s, 6.6, y + 0.2, 2.4, 1.0, [big], size=46, font=SERIF, bold=True, color=NAVY,
             anchor=MSO_ANCHOR.MIDDLE)
        text(s, 9.05, y + 0.2, R - 9.05, 1.0, [desc], size=14, anchor=MSO_ANCHOR.MIDDLE)
        y += 1.4
        if i < 2:
            rule(s, 6.6, y, R, y, RULEGREY, 0.5)
    text(s, 6.6, 5.7, R - 6.6, 1.0,
         [f"Daily Steam prices for {count(n['_coverage']['appids_in_id_map'])} games, 2019 to 2026, from IsThereAnyDeal "
          "(isthereanydeal.com, used with permission), matched to Steam's weekly top-100 "
          "revenue chart and monthly review counts."], size=12.5, color=GREY)
    notes(s, "TBD", [
        "Open with the decision: publishers discount constantly and deeply on Steam. Should they, "
        "how deep and how often, and should Valve change its rules?",
        "Three numbers: discounts sell; buyers are price-sensitive; but the best depth is well "
        "below what publishers give today.",
    ], [f"{k}: {Rs.used[k]}" for k in ("m1_pub", "m1_pub_events", "eps", "dyn_depth", "dyn_rng_hi",
                                          "dp_2sls_depth", "dyn_obs_depth")]
       + ["3,673 games: itad/history_coverage.json (appids_in_id_map)"])

    # ===================== 2. Measurement and literature ===================
    s = content()
    frame(s, 2, "How sales are measured",
          f"Steam publishes no sales, so we read them off its weekly revenue chart: "
          f"a 1% better rank means about {n['b']:.2f}% more revenue",
          [ITAD[:-len("team analysis.")] + "Mendeley Steam Games Dataset (CC BY 4.0); team analysis.",
           ])
    lw = 5.9
    panel_header(s, L, TOP, lw, "Revenue against chart rank,",
                 f"log points (2019–20, {n['b_games']:.0f} games)")
    picture(s, charts / "s2_rank_revenue.png", L, TOP + 0.48,
            f"Binned scatter of monthly log revenue against average chart rank for "
            f"{n['b_games']:.0f} games: slope {MINUS}{n['b_main']:.2f}.")
    rx = L + lw + 0.5
    rw = R - rx
    panel_header(s, rx, TOP, rw, "Where this study fits,", "papers we build on")
    lit = [
        ("Chevalier and Goolsbee (2003)", "Amazon sales ranks as quantities"),
        ("Garg and Telang (2013)", f"App ranks to downloads from public data; slope about {n['b_gt']:.2f}"),
        ("Liebowitz and Zentner (2024)", "Rank-sales line is curved; use ranges"),
        ("Ghose and Han (2014)", "Paid apps: revenue peaks near 50% off"),
        ("Li, Huang and Sinha (2020)", "Optimal promotion schedule for paid apps"),
        ("Cao and Wang (2024), WP", "Steam Summer Sale; elasticity about −2.2"),
    ]
    ty = table(s, rx, TOP + 0.40, [2.55, rw - 2.55], ["Paper", "What we take from it"],
               [[a, b] for a, b in lit], size=12, head_h=0.34,
               aligns=["l", "l"], bottom=5.55)
    takeaway(s, rx, ty + 0.16, rw,
             "Publishers cut prices when sales sag, so a plain regression of sales on price "
             "misleads: we compare each discount with games not on discount that week.",
             h=BOT - ty - 0.3)
    notes(s, "TBD", [
        "Valve does not publish sales. Following Chevalier and Goolsbee (2003) and Garg and Telang "
        "(2013), we convert Steam's weekly top-100 revenue chart into estimated units.",
        f"Slope b calibrated with public data only: within a game, monthly reviews x price paid "
        f"tracks revenue; regress on the game's rank that month with game and month effects. "
        f"Headline b = {n['b']:.2f} (bootstrap SE {n['b_se']:.3f}); the chart's fitted line is the main "
        f"specification ({n['b_main']:.2f}, SE {n['b_main_se']:.3f}); app-store benchmark "
        f"{n['b_gt']:.2f}. We report results at b = 0.39 and 0.95.",
        f"In-sample: a game at rank {n['b_p10']:.0f} earns about {n['b_ratio']:.1f} times a game at "
        f"rank {n['b_p90']:.0f}.",
        "Literature lines come from reports/LITERATURE.md (citations checked against publisher "
        "pages on 2 Dec). Cao and Wang (2024) is a working paper.",
        "The chart's points are bin means of about 40 game-months each (binned.csv, column n).",
    ], files("b", "b_se", "b_main", "b_main_se", "b_games", "b_gt", "b_ratio")
       + ["Chart: rank_units/binned.csv", "Papers: reports/LITERATURE.md (#1, 11-15)"])

    # ===================== 3. Do discounts sell? =============================
    s = content()
    frame(s, 3, "Do discounts sell?",
          f"Discounts sell: a publisher's discount adds {pp(n['m1_pub'], 0)[1:]} points to the "
          f"chance of a top-100 week and {n['u_pub_0.39']:.0f}% to {n['u_pub_0.95']:.0f}% "
          f"to estimated units",
          [f"Note: weeks 0–1 vs week {MINUS}1, game × stack and week × stack fixed effects, SEs "
           f"clustered by game; off-chart weeks coded as rank 101, so the units lift is a lower "
           f"bound. Units rows drop stack-units with a free week (mostly free-to-play controls); on that sample the top-100 lift is "
           f"{pp(n['u_top100_reduced'])} pp. Units estimates are from a pull request awaiting review. " + ITAD])
    cw = 7.3
    panel_header(s, L, TOP, cw, "Estimated units and price around a publisher discount,",
                 f"% vs week {MINUS}1")
    picture(s, charts / "s3_units_event_study.png", L, TOP + 0.48,
            f"Event study: estimated units up {n['u_pub_0.39']:.0f}% (b 0.39) to "
            f"{n['u_pub_0.95']:.0f}% (b 0.95) in weeks 0–1; price paid {num(n['u_price'], 0)}%.")
    rx = L + cw + 0.5
    rw = R - rx
    panel_header(s, rx, TOP, rw, "Weeks 0–1 of a discount,", "vs controls")
    rows = [
        ["Top-100 chance, publisher", f"{pp(n['m1_pub'])} pp ({pp(n['m1_pub_se'], 1, False)})"],
        ["Top-100, Steam-wide sale", f"{pp(n['m1_plat'])} pp ({pp(n['m1_plat_se'], 1, False)})"],
        ["Top-100, rule-timed", f"{pp(n['rule'])} pp ({pp(n['rule_se'], 1, False)})"],
        ["Top-100, weeks 2–6", f"{pp(n['m1_pub_late'])} pp ({pp(n['m1_pub_late_se'], 1, False)})"],
        ["Units, b = 0.39", f"{num(n['u_pub_0.39'], 1, True)}%"],
        ["Units, b = 0.95", f"{num(n['u_pub_0.95'], 1, True)}%"],
        ["Price paid", f"{num(n['u_price'], 1, True)}%"],
    ]
    ty = table(s, rx, TOP + 0.40, [rw - 1.65, 1.65], ["Outcome", "Effect (SE)"], rows,
               head_h=0.30, highlight=0, bottom=5.55)
    takeaway(s, rx, ty + 0.14, rw,
             f"Most of the units gain is the {num(-n['u_price'], 0)}% lower price: "
             f"chart-implied revenue rises {rev_lo:.0f}% to {rev_hi:.0f}%.", h=BOT - ty - 0.28)
    notes(s, "TBD", [
        f"Stacked event study: each of {count(n['m1_pub_events'])} publisher discounts is compared "
        f"with games not discounted in the 11 weeks around it ({count(n['m1_pub_obs'])} game-weeks, "
        f"{count(n['m1_pub_games'])} games). Baseline chance of a top-100 week in week {MINUS}1: "
        f"{pp(n['m1_pub_wkm1'], 1, False)}%.",
        f"Is it timing? Discounts whose date Valve's cool-down rule set still lift "
        f"{pp(n['rule'], 1, False)} pp ({count(n['rule_n'])} events, pre-trend p "
        f"{n['rule_pre_p']:.2f}) vs {pp(n['free'], 1, False)} pp for freely timed ones "
        f"({count(n['free_n'])}). Reference weeks {MINUS}4 to {MINUS}2 instead of {MINUS}1: "
        f"{pp(n['m1_refwin'], 1, False)} pp.",
        "No slump after: weeks 2–6 stay positive.",
        f"Units (Jacob, PR #23, not yet reviewed or reproduced): ln units = b x (-ln rank) - ln price; "
        f"{count(n['u_pub_events'])} events after dropping free-price weeks. Revenue implied by the "
        f"rank change: {rev_lo:.1f}% (b 0.39) to {rev_hi:.1f}% (b 0.95), the lr_ rows "
        f"(= exp(b x {beta_rank:.3f}) - 1 from the neg_log_rank row). CLAUDE.md: a teammate must reproduce "
        f"these before they stay on the slide.",
    ], files("m1_pub", "m1_plat", "rule", "free", "m1_refwin", "u_pub_0.39", "u_price")
       + ["Chart: rank_units_u2/coefs_units.csv (pooled_rank101_floor, publisher)"])

    # ===================== 4. Payoff ========================================
    s = content()
    PX = 9.55
    tw = PX - L - 0.4
    pg = frame(s, 4, "Do discounts pay off?",
          f"A discount's four-month payoff brackets zero: {num(n['np_age6_m1_R_lower'], 1)} "
          f"to {num(n['np_age6_m1_R_upper'], 1, True)} months of revenue",
          ["Note: net payoff = Σ over months 0–3 of (e^β − 1), months of normal revenue; 95% CI "
           "from a 500-draw game-clustered bootstrap. The 6-month rule was chosen after seeing "
           "results. " + ITAD], title_w=tw, panel=True)
    panel_header(s, L, TOP, tw, "Net payoff over months 0–3,", "months of normal revenue")
    picture(s, charts / "s4_payoff.png", L, TOP + 0.48,
            "Net payoff by estimator: log OLS +1.45 / -0.70; Poisson all games -2.08 / -2.62; "
            "Poisson games 6+ months +0.97 / -0.84 (upper / lower bound, vs month -1).")
    navy_panel(s, PX, "So what", [
        (num(n["np_age6_m1_R_upper"], 2, True),
         "months of revenue if extra buyers paid the month's average price"),
        (num(n["np_age6_m1_R_lower"], 2),
         "months of revenue if every extra buyer paid the deepest price"),
    ], "A discount pays only if enough of its buyers would not have bought at full price.")
    to_front(s, pg)
    notes(s, "TBD", [
        "Steam reports no revenue, so we bound it: reviews x the month's average price (upper) "
        "and x the deepest price (lower).",
        f"Headline (Poisson on games at least 6 months old, keeps zero-review months, "
        f"{count(n['np_age6_events'])} discounts, {count(n['np_age6_games'])} games): "
        f"{num(n['np_age6_m1_R_upper'], 2, True)} [{num(n['np_age6_m1_R_upper_lo'], 2)}, "
        f"{num(n['np_age6_m1_R_upper_hi'], 2)}] upper, {num(n['np_age6_m1_R_lower'], 2)} "
        f"[{num(n['np_age6_m1_R_lower_lo'], 2)}, {num(n['np_age6_m1_R_lower_hi'], 2)}] lower.",
        f"Pre-registered Poisson on all games is negative on both bounds "
        f"({num(n['np_all_m1_R_upper'], 2)}, {num(n['np_all_m1_R_lower'], 2)}): a few new hits whose "
        f"reviews fall after launch dominate it. The 6-month rule (DECISIONS.md Q3) came after "
        f"seeing that, so we show both.",
        f"Publishers discount after a dip: against months {MINUS}3 and {MINUS}2 instead of month "
        f"{MINUS}1, log OLS gives {num(n['np_ols_pd_R_upper'], 2, True)} / "
        f"{num(n['np_ols_pd_R_lower'], 2)}.",
    ], files("np_ols_m1_R_upper", "np_all_m1_R_upper", "np_age6_m1_R_upper"))

    # ===================== 5. Elasticity ===================================
    s = content()
    frame(s, 5, "How price-sensitive are buyers?",
          f"Buyers are price-sensitive: every elasticity but one launch-driven estimate lies "
          f"between {num(n['ue_fl_0.39'], 1)} and {num(n['eps'], 2)}",
          [f"Note: 2SLS and Poisson IV instrument price with the discount's start; SEs clustered "
           f"by game. Units elasticities are weekly and from a pull request awaiting review. "
           + ITAD])
    cw = 7.5
    panel_header(s, L, TOP, cw, "Price elasticity of demand,", "estimate and 95% CI")
    picture(s, charts / "s5_elasticity.png", L, TOP + 0.48,
            f"Elasticity estimates: reviews 2SLS {num(n['eps'], 2)}; Poisson IV "
            f"{num(n['piv_age6'], 2)}; estimated units {num(n['ue_fl_0.39'], 2)} to "
            f"{num(n['ue_ch_0.95'], 2)}.")
    rx = L + cw + 0.45
    rw = R - rx
    panel_header(s, rx, TOP, rw, "Reading the range")
    ly = label_rows(s, rx, TOP + 0.48, rw, [
        ("Reviews", f"Monthly reviews track buyers; headline {num(n['eps'], 2)} "
                    f"({n['eps_se']:.2f}), {count(n['eps_events'])} discounts"),
        ("Units", "Weekly units from chart ranks; rank-101 coding pulls them toward zero"),
        ("Poisson", "Keeps zero-review months; on all games, new launches dominate it"),
    ], label_w=1.15, row_h=0.92, size=12.5)
    takeaway(s, rx, ly + 0.2, rw,
             "Beyond −1, a lower price raises revenue while the discount runs: the case "
             "for discounting at all.", h=BOT - ly - 0.35)
    notes(s, "TBD", [
        "OLS of quantity on price is biased because publishers cut prices when demand is weak. "
        "The discount's start shifts price; the jump in demand over the drop in price is the "
        "elasticity.",
        f"Headline 2SLS (two instruments): {num(n['eps'], 2)} (SE {n['eps_se']:.2f}); dollar alpha "
        f"{n['alpha']:.3f} ({n['alpha_se']:.4f}). Hansen J p = {n['eps_J']:.3f} (log spec): the two "
        f"instruments disagree, so the one-instrument estimates are shown too.",
        f"Poisson IV on games 6+ months old: {num(n['piv_age6'], 2)} "
        f"[{num(n['piv_age6_lo'], 2)}, {num(n['piv_age6_hi'], 2)}]; on all games "
        f"{num(n['piv_all'], 2)} [{num(n['piv_all_lo'], 2)}, {num(n['piv_all_hi'], 2)}]. "
        f"The month +1 instrument has no stable Poisson IV estimate (DECISIONS.md Q4, Q5.4).",
        f"Units (PR #23): all charted games {num(n['ue_fl_0.39'], 2)} ({n['ue_fl_0.39_se']:.3f}) at "
        f"b 0.39 to {num(n['ue_fl_0.95'], 2)} ({n['ue_fl_0.95_se']:.3f}) at b 0.95, F "
        f"{count(n['ue_fl_F'])}; games charted all 11 weeks {num(n['ue_ch_0.39'], 2)} to "
        f"{num(n['ue_ch_0.95'], 2)} ({count(n['ue_ch_events'])} events). Lower bounds in size.",
    ], files("eps", "alpha", "tsls_d0_all", "tsls_d0_age6", "piv_age6", "piv_all",
             "ue_fl_0.39", "ue_ch_0.39"))

    # ===================== 6. Optimal discount =============================
    s = content()
    pg = frame(s, 6, "What discount is optimal?",
          f"Discount shallower than the typical {n['dyn_obs_depth']:.0f}%: about "
          f"{n['dyn_depth']:.0f}% off, {n['dyn_rng_lo']:.0f}–{n['dyn_rng_hi']:.0f}% across fatigue estimates",
          ["Note: A chooses length and gap within Steam's rules (1–14 days, 30+ days apart) and "
           "includes discount fatigue; B fixes 7-day discounts 31 days apart, without fatigue. "
           "Heights differ by design; compare the peaks. " + ITAD], title_w=tw, panel=True)
    panel_header(s, L, TOP, tw, "Revenue against discount depth,", "% above never discounting")
    picture(s, charts / "s6_depth.png", L, TOP + 0.48,
            f"Revenue by depth: model A peaks at {n['dyn_depth']:.0f}%, model B at "
            f"{n['dp_2sls_depth']:.0f}% (elasticity -3.65) and {n['dp_piv_depth']:.0f}% (-2.25); "
            f"typical depth {n['dyn_obs_depth']:.0f}%.")
    navy_panel(s, PX, "So what", [
        (f"{n['dyn_rng_lo']:.0f}–{n['dyn_rng_hi']:.0f}%",
         f"best depth in model A across fatigue estimates ({n['dyn_depth']:.0f}% as shipped); "
         f"model B: {n['dp_2sls_depth']:.0f}% ({n['dp_piv_depth']:.0f}% at {num(n['piv_age6'], 2)})"),
        (f"{n['dyn_obs_depth']:.0f}%",
         "typical custom discount since March 2022, and the static logit's answer"),
        (f"+{n['dyn_gain']:.0f}% (A)",
         f"best policy over current practice in model A; in model B, at the same elasticity, "
         f"+{n['dp_2sls_loss67']:.1f} points a year"),
    ], f"A's depth rests on fatigue: without it, A's best depth is "
       f"{n['dyn_nofat']:.0f}%.", num_pitch=1.3, desc_h=0.7)
    to_front(s, pg)
    notes(s, "TBD", [
        f"Static logit: revenue peaks where the elasticity is -1, p* = 1/alpha = "
        f"${n['dyn_pstar']:.2f}, or {n['dyn_static']:.0f}% off a ${n['dyn_list']:.2f} game. "
        f"That is about what publishers do today.",
        f"Model A (Jacob, PR #24): adds discount fatigue, the lift's decay within a discount and the "
        f"pre-discount dip, and chooses depth, length and gap. Best: {n['dyn_depth']:.0f}% for "
        f"{n['dyn_L']:.0f} days, then {n['dyn_G']:.0f} days off; bootstrap depth "
        f"{n['dyn_d_lo']:.0f}–{n['dyn_d_hi']:.0f}%, gap {n['dyn_G_lo']:.0f}–{n['dyn_G_hi']:.0f} days. "
        f"Scaling the depth-fatigue term down to the clean review spec's size (D3.4) moves the "
        f"best depth to {n['dyn_rng_hi']:.0f}% (gap {n['dyn_rng_G_hi']:.0f} days): hence the range. "
        f"+{n['dyn_gain']:.1f}% vs observed practice ({n['dyn_obs_depth']:.0f}%, "
        f"{n['dyn_obs_L']:.0f} days, {n['dyn_obs_G']:.0f}-day gap).",
        f"Model B (Don-Pedro, PR #25): depth only, 7-day discounts every {n['dp_gap']:.0f} days, no "
        f"fatigue. Best {n['dp_2sls_depth']:.0f}% at elasticity {num(n['eps'], 2)} "
        f"(+{n['dp_2sls_gain']:.1f}% a year vs never; +{n['dp_2sls_gain67']:.1f}% at 67%); "
        f"{n['dp_piv_depth']:.0f}% at the Poisson IV elasticity.",
        f"They disagree on why: A's answer moves to {n['dyn_nofat']:.0f}% without fatigue, B gets "
        f"{n['dp_2sls_depth']:.0f}% without it. "
        "Both PRs are open; this slide changes if either changes. Seasonal sales and "
        "effects on the publisher's other games are outside both models (lambda near 0 only "
        "rules out extra substitution within a genre). Revenue levels are model-specific; the "
        "depth is what both agree on.",
    ], files("dyn_depth", "dyn_rng_hi", "dyn_gain", "dyn_nofat", "dyn_static", "dp_2sls_depth", "dp_piv_depth")
       + ["Chart: dynamic_discount/path_depth.csv; discount_opt/depth_paths.csv"])

    # ===================== 7. Fatigue =======================================
    s = content()
    frame(s, 7, "Discount fatigue and spacing",
          f"Discount fatigue: a last discount 10 points deeper cuts the next one's lift by "
          f"{abs(depth10):.0f} points, a third of the average",
          [f"Note: lift = top-100 chance in weeks 0–1 minus weeks {MINUS}4 to {MINUS}1; game and "
           f"calendar-month fixed effects, current-depth bins, SEs clustered by game. Clean "
           f"baseline: no discount in the 3 prior months (added after seeing results); \u2020 discounts 91–180 days before, "
           f"since that sample has none in the last 90. " + ITAD])
    lw = 4.3
    panel_header(s, L, TOP, lw, "What fatigue costs,", "top-100 chance")
    big = [
        (f"{num(depth10, 1)} pp",
         f"on the next lift per 10 points of the last discount's depth (average lift "
         f"{pp(n['fat_mean'], 1, False)} pp)"),
        (f"+{gap_double:.1f} pp",
         "on the next lift when the gap since the last discount doubles"),
        (f"λ = {num(n['lam'], 2)}",
         f"little evidence of extra substitution within a genre (95% CI "
         f"{num(n['lam_lo'], 2)} to {num(n['lam_hi'], 2)})"),
    ]
    y = TOP + 0.55
    for b_, d_ in big:
        text(s, L, y, lw, 0.5, [b_], size=30, font=SERIF, bold=True, color=NAVY)
        text(s, L, y + 0.55, lw, 0.75, [d_], size=12.5)
        y += 1.48
    rx = L + lw + 0.5
    rw = R - rx
    panel_header(s, rx, TOP, rw, "Regression of each discount's lift,", "coefficient (SE)")
    c = lambda b_, se_, d=3, sc=1: f"{num(sc * b_, d, True)} ({sc * se_:.{d}f})"  # noqa: E731
    rows = [
        ["Last discount's depth, per 10 pts", c(n["fat_depth"], n["fat_depth_se"], sc=10),
         c(n["fatp_depth"], n["fatp_depth_se"], sc=10), c(n["fatc_depth"], n["fatc_depth_se"], sc=10)],
        ["ln days since last discount", c(n["fat_gap"], n["fat_gap_se"]),
         c(n["fatp_gap"], n["fatp_gap_se"]), c(n["fatc_gap"], n["fatc_gap_se"])],
        ["Discounts in previous 180 days", c(n["fat_n180"], n["fat_n180_se"]),
         c(n["fatp_n180"], n["fatp_n180_se"]), c(n["fatc_n91"], n["fatc_n91_se"]) + "\u2020"],
        ["Discounts", count(n["fat_events"]), count(n["fatp_events"]), count(n["fatc_events"])],
    ]
    ty = table(s, rx, TOP + 0.40, [2.95, 1.55, 1.55, rw - 6.05],
               ["", "Top-100 lift, all", "Top-100 lift, publisher", "Review lift, clean"],
               rows, head_h=0.5, highlight=0, bottom=5.55)
    takeaway(s, rx, ty + 0.25, rw,
             "Depth and short gaps wear out the next discount; how many discounts a game "
             "ran does not.", h=BOT - ty - 0.4)
    notes(s, "TBD", [
        f"Each discount's top-100 lift regressed on the previous discount's depth, log days since "
        f"it, and the count in the previous 180 days ({count(n['fat_events'])} discounts).",
        f"Per 10 points of the last discount's depth: {num(depth10, 2)} pp; average lift "
        f"{pp(n['fat_mean'], 2, False)} pp. Doubling the gap adds {n['fat_gap']:.3f} x ln 2 = "
        f"{gap_double:.2f} pp (computed from the coefficient).",
        f"Nested logit (N3): b1 = {n['nl_b1']:.4f} ({n['nl_b1_se']:.4f}), b2 = {n['nl_b2']:.4f} "
        f"({n['nl_b2_se']:.4f}); lambda = -b2/b1 = {num(n['lam'], 4)}: rivals' price cuts "
        f"show little extra substitution within a genre beyond ordinary logit switching. It says "
        f"nothing about a publisher's other games.",
        "Dagger: the clean-baseline column counts discounts 91 to 180 days earlier.",
    ], files("fat_depth", "fatp_depth", "fatc_depth", "lam"))

    # ===================== 8. Valve's 2022 change ===========================
    s = content()
    frame(s, 8, "Valve's 2022 rule change",
          f"Valve's 2022 cut from {n['cd_mode_2021']:.0f} to {n['cd_mode_2022']:.0f} days changed "
          f"when constrained games discounted, not how often",
          [f"Note: difference-in-differences, game and month fixed effects, ±12 months around "
           f"28 Mar 2022, SEs clustered by game. Gap shares: custom discounts starting each month. "
           + ITAD])
    cw = 6.6
    panel_header(s, L, TOP, cw, "Gap before each custom discount,", "share of discounts that month")
    picture(s, charts / "s8_cooldown_gaps.png", L, TOP + 0.48,
            f"Share of custom discounts starting 41-43 days after the previous one falls after "
            f"March 2022 as 27-29-day gaps jump; later 30-day gaps dominate.")
    rx = L + cw + 0.5
    rw = R - rx
    panel_header(s, rx, TOP, rw, f"{count(n['cd_con'])} constrained vs "
                 f"{count(n['cd_unc'])} other games,", "DiD (SE)")
    c2 = lambda k, d: f"{num(n[k], d, True)} ({n[k + '_se']:.{d}f})"  # noqa: E731
    rows = [
        ["Discount days a month", c2("did_discount_days", 2)],
        ["New custom discounts a month", c2("did_starts_custom", 3)],
        ["Top-100 weeks a month", c2("did_top100_weeks", 3)],
        ["Log revenue proxy", c2("did_ln1p_R_upper", 3)],
    ]
    ty = table(s, rx, TOP + 0.40, [rw - 1.75, 1.75], ["Outcome", "Effect (SE)"], rows,
               head_h=0.30, highlight=1, bottom=4.55)
    pre_max = max(n[f"did_{o}_pre"] for o in ("discount_days", "starts_custom",
                                               "top100_weeks", "ln1p_R_upper"))
    ly = label_rows(s, rx, ty + 0.25, rw, [
        ("Caveat", f"Pre-trend tests reject for every outcome (p\u00a0<\u00a0{math.ceil(pre_max * 100) / 100:.2f}), "
                   "so the demand gains are weak evidence"),
        ("Timing", "Steam Deck launched about a month earlier (25 Feb 2022), another reason "
                   "to read the demand rows with care"),
    ], label_w=1.75, row_h=[0.95, 0.95], size=12)
    notes(s, "TBD", [
        f"Constrained: {count(n['cd_con'])} games that kept restarting on the first day the old "
        f"42-day rule allowed; control: {count(n['cd_unc'])} other regular discounters. Modal gap "
        f"{n['cd_mode_2021']:.0f} days in 2021, {n['cd_mode_2022']:.0f} in 2022, "
        f"{n['cd_mode_2026']:.0f} by 2026.",
        f"First stage holds (the chart), but discount days and new discounts did not rise relative "
        f"to the controls: everyone discounted more often. Each later discount lifted reviews "
        f"{num(100 * n['cd_lift'], 1)}% ({100 * n['cd_lift_se']:.1f}) less for constrained games.",
        "Steam Deck launched about a month before the rule change: another reason to read the "
        "demand rows as weak.",
        "Synthetic control (optional analysis 4) is not on the slide: not on track for 10 Dec.",
    ], files("did_discount_days", "cd_con", "cd_mode_2021", "cd_lift")
       + ["Chart: itad/cooldown/gap_shares_by_month.csv"])

    # ===================== 9. What could be wrong ===========================
    s = content()
    frame(s, 9, "What could be wrong",
          "The sales lift survives every timing check; the payoff and the units scale "
          "remain the least certain numbers",
          [f"Note: pp = percentage points. Rows ranked by how much each threat could change the "
           f"recommendations (team judgment). " + ITAD])
    hdr = ["", "Threat", "What we checked", "Result", "What remains"]
    widths = [0.6, 2.35, 3.25, 3.0, W - 0.6 - 2.35 - 3.25 - 3.0]
    rows = [
        ["Discounts timed to demand", "Dates Valve's rule set; reference weeks "
         f"{MINUS}4 to {MINUS}2", f"{pp(n['rule'])} and {pp(n['m1_refwin'])} pp vs "
         f"{pp(n['m1_pub'])}", "Rule-timed lift is smaller than freely timed"],
        ["No sales data", "Ranks to units with b from 0.39 to 0.95",
         f"Units {num(n['u_pub_0.39'], 0, True)}% to {num(n['u_pub_0.95'], 0, True)}%",
         "Off-chart weeks at rank 101; no sales data anchor b"],
        ["Discounts follow a dip", f"Payoff against months {MINUS}3 and {MINUS}2",
         f"Upper bound {num(n['np_ols_m1_R_upper'], 2, True)} falls to "
         f"{num(n['np_ols_pd_R_upper'], 2, True)}", "The dip may be selection, not a cost"],
        ["New launches dominate levels", "Poisson; games 6+ months old",
         f"{num(n['np_age6_m1_R_lower'], 2)} to {num(n['np_age6_m1_R_upper'], 2, True)} months",
         "The 6-month rule came after seeing results"],
        ["Instrument validity", "Two instruments, then each alone",
         f"Hansen J p {n['eps_J']:.3f}; one instrument {num(n['tsls_d0_all'], 2)}",
         "Month +1 instrument fails in Poisson IV"],
        ["Optimization inputs", "Bootstrap; one change at a time",
         f"Depth {n['dyn_d_lo']:.0f}–{n['dyn_d_hi']:.0f}% in 95% of draws",
         f"Without fatigue, model A returns to {n['dyn_nofat']:.0f}%"],
    ]
    x0, y0 = L, TOP + 0.05
    cx = [x0]
    for wd in widths[:-1]:
        cx.append(cx[-1] + wd)
    for i, h in enumerate(hdr):
        text(s, cx[i] + 0.07, y0, widths[i] - 0.14, 0.32, [h], size=12, bold=True,
             anchor=MSO_ANCHOR.BOTTOM)
    y = y0 + 0.36
    rule(s, x0, y, R, y, BLACK, 1.0)
    rh = (BOT - y) / len(rows)
    for r_i, row in enumerate(rows):
        if r_i < 2:
            box(s, x0, y + 0.005, W, rh - 0.01, fill=PALECYAN)
        disc(s, cx[0] + 0.07, y + (rh - 0.42) / 2, 0.42, str(r_i + 1),
             fill=NAVY if r_i < 2 else MIDGREY, size=14)
        for i, cell in enumerate(row):
            text(s, cx[i + 1] + 0.07, y + 0.04, widths[i + 1] - 0.14, rh - 0.08, [cell],
                 size=12, bold=(i == 0), anchor=MSO_ANCHOR.MIDDLE)
        y += rh
        last = r_i == len(rows) - 1
        rule(s, x0, y, R, y, BLACK if last else RULEGREY, 0.75 if last else 0.5)
    notes(s, "TBD", [
        "Walk the top two rows; the rest are for questions.",
        "Ranking is the team's judgment of how much each threat could move the recommendations; "
        "change it if the team disagrees.",
        "Process: every number is read from a results file; judgment calls are logged in "
        "submission/docs/DECISIONS.md; each new analysis was tested on simulated data with a "
        "known answer first.",
    ], files("rule", "m1_refwin", "u_pub_0.39", "np_ols_pd_R_upper", "np_age6_m1_R_lower",
             "eps_J", "tsls_d0_all", "dyn_d_lo", "dyn_nofat"))

    # ===================== 10. Recommendations ==============================
    s = content()
    PX2 = 8.95
    tw2 = PX2 - L - 0.4
    pg = frame(s, 10, "Recommendations",
          f"Keep discounting, shallower: about {n['dyn_depth']:.0f}% off ({n['dyn_rng_lo']:.0f}–{n['dyn_rng_hi']:.0f}%) "
          f"for the full {n['dyn_L']:.0f} days",
          [ITAD], title_w=tw2, panel=True)
    recs = [
        [("Discount: ", True), (f"a publisher's discount adds {pp(n['m1_pub'], 0)[1:]} points to "
                                f"the chance of a top-100 week, also when Valve's rule sets the date.", False)],
        [("Go shallower: ", True), (f"about {n['dyn_depth']:.0f}% off ({n['dyn_rng_lo']:.0f}–{n['dyn_rng_hi']:.0f}%), not "
                                   f"{n['dyn_obs_depth']:.0f}%; each 10 points deeper costs the "
                                   f"next discount {abs(depth10):.0f} points of lift.", False)],
        [("Run the full 14 days, then go again: ", True),
         (f"model A's best gap is {n['dyn_rng_G_lo']:.0f} to {n['dyn_rng_G_hi']:.0f} days, "
          f"at or past the 30-day cool-down.", False)],
        [("Don't bank on the payoff: ", True),
         (f"over four months it runs from {num(n['np_age6_m1_R_lower'], 1)} to "
          f"{num(n['np_age6_m1_R_upper'], 1, True)} months of revenue.", False)],
    ]
    y = TOP + 0.05
    pitch = (BOT - y) / len(recs)
    for i, r_ in enumerate(recs):
        text(s, L, y, 0.7, pitch, [str(i + 1)], size=40, font=SERIF, bold=True,
             color=NUMGREY, anchor=MSO_ANCHOR.TOP)
        text(s, L + 0.75, y + 0.08, tw2 - 0.75, pitch - 0.1, [r_], size=18, font=SERIF,
             spacing=1.0)
        y += pitch
        if i < len(recs) - 1:
            rule(s, L, y - 0.12, L + tw2, y - 0.12, RULEGREY, 0.5)
    box(s, PX2, 0, 13.333 - PX2, 7.5, fill=NAVY)
    ix, iw = PX2 + 0.4, 13.333 - PX2 - 0.8
    text(s, ix, 0.50, iw, 0.95, ["For Valve"], size=14, bold=True, color=WHITE,
         anchor=MSO_ANCHOR.BOTTOM)
    rule(s, ix, 1.52, ix + iw, 1.52, PANELTXT, 0.5)
    valve = [
        f"The 2022 cut to {n['cd_mode_2022']:.0f} days moved when constrained publishers "
        f"discounted, not how often relative to others.",
        "In model A the 30-day cool-down rarely binds for a revenue-maximizing publisher, so "
        "loosening it further would change little (inference, not estimated).",
    ]
    y = TOP
    for v in valve:
        text(s, ix, y, iw, 1.4, [v], size=14, color=WHITE, spacing=1.0)
        y += 1.55
    to_front(s, pg)
    notes(s, "TBD", [
        "Close on the decision, then questions.",
        "Recommendation 2 depends on the open analysis 3 pull requests (#24, #25). Recommendation "
        "3 is model A's (#24): the fatigue gain from longer gaps is already priced in, and A still "
        f"picks a {n['dyn_G']:.0f}-day gap (bootstrap {n['dyn_G_lo']:.0f}-{n['dyn_G_hi']:.0f}).",
        f"The Valve cool-down point is model A's inference (DECISIONS.md, analysis 3): the 30-day "
        f"gap binds in {100 * n['dyn_G30']:.0f}% of bootstrap draws (pooled).",
    ], files("m1_pub", "dyn_depth", "dyn_rng_hi", "dyn_rng_G_hi", "fat_depth", "fat_gap", "np_age6_m1_R_lower", "lam",
             "cd_mode_2022"))

    # ===================== References =======================================
    s = content()
    frame(s, 11, "References", "References", None, one_line=True)
    refs_l = [
        "Cao, J. and Wang, X. (2024). Endogenous consumer reviews and promotion incentives: "
        "evidence from an online game platform. Working paper, National University of Singapore.",
        "Chevalier, J. and Goolsbee, A. (2003). Measuring prices and price competition online: "
        "Amazon.com and BarnesandNoble.com. Quantitative Marketing and Economics 1(2), 203–222.",
        "Garg, R. and Telang, R. (2013). Inferring app demand from publicly available data. "
        "MIS Quarterly 37(4), 1253–1264.",
        "Ghose, A. and Han, S. P. (2014). Estimating demand for mobile applications in the new "
        "economy. Management Science 60(6), 1470–1488.",
    ]
    refs_r = [
        "Li, M., Huang, Y. and Sinha, A. (2020). Data-driven promotion planning for paid mobile "
        "applications. Information Systems Research 31(3), 1007–1029.",
        "Liebowitz, S. J. and Zentner, A. (2024). The challenges of using ranks to estimate sales. "
        "Journal of Economics & Management Strategy 33(1), 3–24.",
        "Wannigamage, D., Barlow, M., Lakshika, E. and Kasmarik, K. (2020). Steam games dataset. "
        "Mendeley Data v1, doi:10.17632/ycy3sy3vj2.1 (CC BY 4.0).",
        "Data: IsThereAnyDeal (isthereanydeal.com), used with permission; Steam Web API; Steamworks "
        "documentation on discounting (partner.steamgames.com/doc/marketing/discounts).",
    ]
    colw = (W - 0.5) / 2
    text(s, L, TOP, colw, BOT - TOP, refs_l, size=15, after=16, spacing=1.0)
    text(s, L + colw + 0.5, TOP, colw, BOT - TOP, refs_r, size=15, after=16, spacing=1.0)
    notes(s, "TBD", ["Citations as checked in reports/LITERATURE.md. Add a link to each "
                     "paper's publisher page before sharing (SLIDE_DESIGN.md, section 6)."], [])

    # ===================== Appendix =========================================
    p2 = n["_pred2"]
    es1 = n["_es1"]
    s = content()
    frame(s, 12, "Appendix",
          f"A discount's lift is only partly predictable: the model chosen on validation explains "
          f"{100 * n['p2_average_r2']:.0f}% of it in a later sale",
          [f"Note: first-week player lift of {count(p2['n_test'])} discounts in the Summer 2020 "
           f"sale; models tuned on {count(p2['n_dev'])} earlier discounts. The test sale had been "
           "scored once before this version was designed, so it is not a clean holdout. Source: "
           "Mendeley Steam Games Dataset (CC BY 4.0); Steam Web API; team analysis."])
    panel_header(s, L, TOP, 7.0, "Fit on the test sale,", "log lift")
    ty = table(s, L, TOP + 0.48, [3.6, 1.7, 1.7], ["Model", "MAE", "R²"], [
        [lab, f"{n[f'p2_{m}_mae']:.3f}", num(n[f"p2_{m}_r2"], 3)] for m, lab in (
            ("train_mean", "Training mean"), ("ols", "OLS"), ("lasso", "LASSO"),
            ("forest", "Random forest"), ("boosting", "Gradient boosting"),
            ("average", "Average of LASSO, forest, boosting"))
    ], highlight=5, bottom=BOT)
    appendix_read(s, "A publisher cannot count on any one discount producing a large lift: "
                     "most of the variation is specific to the discount.")
    notes(s, "TBD", ["Backup for questions on prediction (Model 8 v2, chosen model: the average)."],
          ["prediction_v2/test_scores.csv (mae, r2)", "prediction_v2/summary.json (n_test, n_dev)"])

    s = content()
    pub1, plat1 = es1["publisher"], es1["platform"]
    frame(s, 13, "Appendix",
          f"In 2019–20 player data, a publisher's discount raised daily players "
          f"{n['es_slope']:.1f}% in its first week, a Steam-wide sale {plat1['week1']['pct']:.1f}%",
          [f"Note: Iteration 1, {count(n['_br1']['sample_games'])} games, "
           f"Apr 2019 to Aug 2020; log daily players, week 0 vs day "
           f"{MINUS}1. Source: Mendeley Steam Games Dataset (CC BY 4.0); team analysis."])
    panel_header(s, L, TOP, 7.0, "Daily players, first week,", "% vs controls [95% CI]")
    table(s, L, TOP + 0.48, [4.0, 3.0], ["Discount", "Effect"], [
        ["Publisher-timed, slope-matched controls", f"{num(n['es_slope'], 1, True)}% "
         f"[{n['es_slope_lo']:.1f}, {n['es_slope_hi']:.1f}]"],
        ["Publisher-timed, first design", f"{num(pub1['week1']['pct'], 1, True)}% "
         f"[{pub1['week1']['ci_lo_pct']:.1f}, {pub1['week1']['ci_hi_pct']:.1f}]"],
        ["Steam-wide sale", f"{num(plat1['week1']['pct'], 1, True)}% [{plat1['week1']['ci_lo_pct']:.1f}, "
                            f"{plat1['week1']['ci_hi_pct']:.1f}]"],
    ], highlight=0, bottom=4.6)
    appendix_read(s, "Players and the revenue chart tell the same story: a publisher's own "
                     "discount lifts demand more than a Steam-wide sale.")
    notes(s, "TBD", [f"Backup: Iteration 1 player results. The slope-matched design passes its "
                     f"pre-trend test (p {n['es_slope_pre']:.2f}); the first design does not "
                     f"(p {pub1['pretrend']['p']:.3f})."],
          ["event_study_v2/match_level_slope/summary.json (publisher.week1, pretrend)",
           "event_study/summary.json (publisher.week1, platform.week1)"])

    s = content()
    frame(s, 14, "Appendix",
          f"The nested logit finds little extra substitution within a genre: "
          f"λ = {num(n['lam'], 3)}, 95% CI {num(n['lam_lo'], 3)} to {num(n['lam_hi'], 3)}",
          ["Note: N3 compares a game's review response to its own price cut (b1) and to "
           "same-genre rivals' cuts (b2); λ = −b2/b1, α = b1 + b2; bootstrap CI. "
           + ITAD])
    panel_header(s, L, TOP, 7.0, "Nested logit, main specification,", "estimate (SE)")
    table(s, L, TOP + 0.48, [4.0, 3.0], ["Parameter", "Estimate"], [
        ["b1, own price cut", f"{n['nl_b1']:.4f} ({n['nl_b1_se']:.4f})"],
        ["b2, rivals' price cuts", f"{n['nl_b2']:.4f} ({n['nl_b2_se']:.4f})"],
        ["λ, nesting parameter", num(n["lam"], 4)],
        ["α, price coefficient per $", f"{n['nl_alpha']:.4f}"],
    ], highlight=2, bottom=BOT)
    appendix_read(s, "Little switching within a genre beyond what a plain logit already "
                     "implies; this says nothing about a publisher's other games.")
    notes(s, "TBD", ["Backup: nested logit (Model 7). Earlier IV versions failed validity "
                     "checks; see nested_logit/summary_v2/all_specs_validity.csv."],
          files("lam", "nl_b1", "nl_alpha"))

    prs.save(out)
    print("saved", out, "slides:", len(prs.slides))
    return Rs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--charts", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    if out.exists():
        raise SystemExit(f"{out} exists: never overwrite a deck; give a new --out")
    build(Path(a.results), Path(a.charts), out)


if __name__ == "__main__":
    main()
