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


def notes(slide, page, points, sources):
    # Proposed rotation only. Keep the five-minute discussion open to everyone.
    speakers = ("Don-Pedro Ume", "Megan Ballew", "Conor Flanigan",
                "Jacob Weisman", "Danny Nguyen")
    if page <= 10:
        lead = f"Proposed presenter (please confirm): {speakers[(page - 1) // 2]}"
    else:
        lead = "For questions only. Any team member can use this slide."
    tf = slide.notes_slide.notes_text_frame
    lines = [lead, ""] + points
    if sources:
        lines += ["", "Sources (result paths start in submission/results/)"] + [f"- {s}" for s in sources]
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
    import math
    f_rank = "rank_units_u2/units_event_study_summary.csv"
    neg = Rs.row(f_rank, spec="pooled_rank101_floor", outcome="neg_log_rank", design="publisher")
    beta_rank = float(neg["avg_wk0_1"])
    rev_lo, rev_hi = n["u_rev_0.39"], n["u_rev_0.95"]
    depth10 = 1000 * n["fat_depth"]           # pp per 10 points of depth

    # ===================== 1. Cover =========================================
    s = prs.slides.add_slide(BLANK)
    box(s, 0, 0, 5.9, 7.5, fill=NAVY)
    text(s, L, 0.55, 5.0, 0.3, ["MGT 634 Empirical Strategy with AI · Yale SOM"], size=12,
         bold=True, color=PANELTXT)
    text(s, L, 2.30, 5.0, 1.65, ["Do Steam discounts", "pay off?"], size=35, font=SERIF,
         bold=True, color=WHITE, spacing=0.95)
    text(s, L, 4.15, 5.0, 1.1, ["How much should publishers cut prices, and how often? "
                               "Should Valve change the waiting period between sales?"], size=18, color=PANELTXT)
    rule(s, L, 5.55, 5.4, 5.55, PANELTXT, 0.5)
    text(s, L, 5.7, 5.0, 1.2, ["Megan Ballew · Conor Flanigan · Danny Nguyen", "Don-Pedro Ume · Jacob Weisman",
                              "Team Rocket · December 10, 2026"],
         size=13, color=WHITE, after=6)
    text(s, 6.6, 0.55, R - 6.6, 0.35, ["The study in three numbers"], size=14, bold=True)
    rule(s, 6.6, 0.95, R, 0.95, BLACK, 0.75)
    cover_rows = [
        (pp(n["m1_pub"], 0) + " pp",
         f"Increase in the chance of a top-100 week, in percentage points, relative to comparison "
         f"games. We tracked {count(n['m1_pub_events'])} publisher discounts."),
        (num(n["eps"], 2),
         f"Estimated price elasticity. A 1% lower price corresponds to about "
         f"{abs(n['eps']):.1f}% more monthly reviews, our proxy for sales."),
        (f"{n['dyn_depth']:.0f}%",
         f"The main model favors a {n['dyn_depth']:.0f}% discount. A weaker effect on the next sale "
         f"raises that figure to {n['dyn_rng_hi']:.0f}%. The typical discount is {n['dyn_obs_depth']:.0f}%."),
    ]
    y = 1.25
    for i, (big, desc) in enumerate(cover_rows):
        text(s, 6.6, y + 0.2, 2.4, 1.0, [big], size=46, font=SERIF, bold=True, color=NAVY,
             anchor=MSO_ANCHOR.MIDDLE)
        text(s, 9.05, y + 0.2, R - 9.05, 1.0, [desc], size=14, anchor=MSO_ANCHOR.MIDDLE)
        y += 1.4
        if i < 2:
            rule(s, 6.6, y, R, y, RULEGREY, 0.5)
    mapped = n["_coverage"]["appids_in_id_map"]
    priced = mapped - n["_coverage"]["empty_histories"]
    text(s, 6.6, 5.7, R - 6.6, 1.0,
         [f"We mapped {count(mapped)} Steam games. IsThereAnyDeal (isthereanydeal.com, used with "
          f"permission) supplied price histories for {count(priced)}. We matched prices to weekly "
          "chart ranks and monthly reviews over 2019–2026."], size=12.5, color=GREY)
    notes(s, 1, [
        "A sale can move a game up the chart while reducing its revenue over the next four months. "
        "What discount would a publisher want to test, and what can Valve learn from its rule change?",
        "The chart measures relative performance. Reviews proxy for sales. The proposed depth comes "
        "from a model whose answer changes with assumptions about repeat sales. Samples vary by model.",
    ], [f"{k}: {Rs.used[k]}" for k in ("m1_pub", "m1_pub_events", "eps", "dyn_depth", "dyn_rng_lo",
                                          "dyn_rng_hi", "dyn_obs_depth")]
       + ["Coverage: itad/history_coverage.json, appids_in_id_map minus empty_histories"])

    # ===================== 2. Measurement and literature ===================
    s = content()
    frame(s, 2, "How sales are measured",
          f"A 1% improvement in Steam chart rank corresponds to about {n['b']:.2f}% "
          "more revenue in our proxy measure",
          [ITAD[:-len("team analysis.")] + "Mendeley Steam Games Dataset (CC BY 4.0); team analysis.",
           ])
    lw = 5.9
    panel_header(s, L, TOP, lw, "Revenue proxy by rank,", f"log points ({n['b_games']:.0f} games, 2019–20)")
    picture(s, charts / "s2_rank_revenue.png", L, TOP + 0.48,
            f"Average adjusted log revenue proxy by chart rank for {n['b_games']:.0f} games. "
            f"The fitted line has slope {MINUS}{n['b_main']:.2f}.")
    rx = L + lw + 0.5
    rw = R - rx
    panel_header(s, rx, TOP, rw, "How prior studies guide our estimates")
    lit = [
        ("Chevalier and Goolsbee (2003)", "Infer book sales from Amazon ranks"),
        ("Garg and Telang (2013)", f"Test a steeper slope from apps (b ≈ {n['b_gt']:.2f})"),
        ("Liebowitz and Zentner (2024)", "Curvature motivates testing several slopes"),
        ("Ghose and Han (2014)", "Paid app revenue peaks near 50% off"),
        ("Li, Huang and Sinha (2020)", "Model when to promote paid apps"),
        ("Cao and Wang (2024), WP", "Steam Summer Sale elasticity near −2.2"),
    ]
    ty = table(s, rx, TOP + 0.40, [2.55, rw - 2.55], ["Paper", "What we take from it"],
               [[a, b] for a, b in lit], size=12, head_h=0.34,
               aligns=["l", "l"], bottom=5.55)
    takeaway(s, rx, ty + 0.16, rw,
             "We approximate revenue with monthly reviews times average posted price, "
             "then use chart ranks to estimate how sales change.",
             h=BOT - ty - 0.3)
    notes(s, 2, [
        "We lack transaction data. Following the rank literature, we use Steam's weekly revenue "
        "chart to infer sales. Revenue can include add-ons, and purchases may cluster on cheaper days.",
        f"We fit game and month effects across {count(n['b_gm'])} fully charted game-months. "
        f"The calibration gives exponent b = {n['b']:.2f} (game bootstrap SE {n['b_se']:.3f}). "
        f"The line through the adjusted bins shows the separate linear slope {MINUS}{n['b_main']:.2f} "
        f"(SE {n['b_main_se']:.3f}). The bins average about 40 game-months each.",
        f"Within this sample, the fitted revenue proxy at rank {n['b_p10']:.0f} is about "
        f"{n['b_ratio']:.1f} times its value at rank {n['b_p90']:.0f}. We also test the steeper "
        f"app-store benchmark b = {n['b_gt']:.2f}. A better rank means a smaller rank number.",
        "Cao and Wang is a working paper. See the references for the outside studies.",
    ], files("b", "b_se", "b_main", "b_main_se", "b_games", "b_gt", "b_ratio")
       + ["Chart: rank_units/binned.csv", "Papers: reports/LITERATURE.md (#1, 11-15)"])

    # ===================== 3. Do discounts sell? =============================
    s = content()
    frame(s, 3, "Do discounts sell?",
          f"During publisher sales, the chance of a top-100 week rises by "
          f"{100 * n['m1_pub']:.0f} percentage points and estimated unit sales rise by "
          f"{n['u_pub_0.39']:.0f}% to {n['u_pub_0.95']:.0f}%",
          [f"We compare weeks 0–1 with week {MINUS}1 unless indicated. We cluster standard errors by game. "
           f"Unit estimates assign rank 101 off chart and exclude windows with a zero weekly price. "
           f"That sample gives a top-100 change of {pp(n['u_top100_reduced'])} pp. " + ITAD])
    cw = 7.3
    panel_header(s, L, TOP, cw, "Estimated units and price around a publisher discount,",
                 f"% vs week {MINUS}1")
    picture(s, charts / "s3_units_event_study.png", L, TOP + 0.48,
            f"Estimated units rise {n['u_pub_0.39']:.0f}% (b 0.39) to "
            f"{n['u_pub_0.95']:.0f}% (b 0.95) in weeks 0–1. Posted prices change by {num(n['u_price'], 0)}%.")
    rx = L + cw + 0.5
    rw = R - rx
    panel_header(s, rx, TOP, rw, "Changes relative to comparison games")
    rows = [
        ["Top-100 chance, publisher", f"{pp(n['m1_pub'])} pp ({pp(n['m1_pub_se'], 1, False)})"],
        ["Top-100, Steam-wide sale", f"{pp(n['m1_plat'])} pp ({pp(n['m1_plat_se'], 1, False)})"],
        ["Top-100, rule-timed", f"{pp(n['rule'])} pp ({pp(n['rule_se'], 1, False)})"],
        ["Top-100, weeks 2–6", f"{pp(n['m1_pub_late'])} pp ({pp(n['m1_pub_late_se'], 1, False)})"],
        ["Units, b = 0.39", f"{num(n['u_pub_0.39'], 1, True)}%"],
        ["Units, b = 0.95", f"{num(n['u_pub_0.95'], 1, True)}%"],
        ["Average posted price", f"{num(n['u_price'], 1, True)}%"],
    ]
    ty = table(s, rx, TOP + 0.40, [rw - 1.65, 1.65], ["Outcome", "Change (SE)"], rows,
               head_h=0.30, highlight=0, bottom=5.55)
    takeaway(s, rx, ty + 0.14, rw,
             f"Prices fall {num(-n['u_price'], 0)}%, so the chart implies a smaller revenue gain "
             f"of {rev_lo:.0f}% to {rev_hi:.0f}%.", h=BOT - ty - 0.28)
    notes(s, 3, [
        f"Stacked event study: each of {count(n['m1_pub_events'])} publisher discounts is compared "
        f"with games not discounted in the 11 weeks around it ({count(n['m1_pub_obs'])} game-weeks, "
        f"{count(n['m1_pub_games'])} games). Baseline chance of a top-100 week in week {MINUS}1: "
        f"{pp(n['m1_pub_wkm1'], 1, False)}%.",
        f"Even when Valve's rule constrains timing, the estimated change is "
        f"{pp(n['rule'], 1, False)} pp ({count(n['rule_n'])} events, pre-trend p "
        f"{n['rule_pre_p']:.2f}) vs {pp(n['free'], 1, False)} pp for freely timed sales "
        f"({count(n['free_n'])}). Using weeks {MINUS}4 to {MINUS}2 as the baseline gives "
        f"{pp(n['m1_refwin'], 1, False)} pp. Publishers choose whether to discount, and pre-sale trends "
        "differ in the pooled sample. The chart measures relative position.",
        "The regression includes game and calendar-week effects within each event stack. "
        "The publisher estimate stays positive in weeks 2–6.",
        f"We divide inferred revenue by the week's average posted price. The units sample retains "
        f"{count(n['u_pub_events'])} publisher events. The assumed rank slope b implies a revenue rise "
        f"of {rev_lo:.1f}% (b 0.39) to {rev_hi:.1f}% (b 0.95). Compute 100 × (exp(b × {beta_rank:.3f}) − 1) "
        "using the unrounded neg_log_rank coefficient. The chart bars show 95% intervals within each scenario.",
        f"We assign rank 101 to {100 * Rs.json('rank_units_u2/summary.json')['samples']['publisher']['share_rows_at_rank101_floor']:.1f}% "
        "of retained publisher rows. Actual off-chart ranks are unknown for both groups, "
        "so the direction of any bias depends on how those ranks move.",
    ], files("m1_pub", "m1_plat", "rule", "free", "m1_refwin", "u_pub_0.39", "u_price")
       + ["Chart: rank_units_u2/coefs_units.csv (pooled_rank101_floor, publisher)",
          "Off-chart share: rank_units_u2/summary.json, samples.publisher"])

    # ===================== 4. Payoff ========================================
    s = content()
    PX = 9.55
    tw = PX - L - 0.4
    pg = frame(s, 4, "Do discounts pay off?",
          "The full Poisson sample shows losses. With an age cutoff, the payoff depends on price",
          ["We excluded known launches under six months old after seeing the results. Unknown dates stay in. Bars show 95% intervals "
           "for each price scenario. " + ITAD], title_w=tw, panel=True)
    panel_header(s, L, TOP, tw, "Net payoff over months 0–3,", "months of normal revenue")
    picture(s, charts / "s4_payoff.png", L, TOP + 0.48,
            f"Relative to month −1, both full-sample Poisson estimates are negative. "
            f"With the six-month cutoff, the two price scenarios give "
            f"{num(n['np_age6_m1_R_lower'], 2)} and {num(n['np_age6_m1_R_upper'], 2, True)} months of revenue.")
    navy_panel(s, PX, "Poisson, six-month cutoff,\nrelative to month −1", [
        (num(n["np_age6_m1_R_upper"], 2, True),
         "months of revenue using the monthly average posted price"),
        (num(n["np_age6_m1_R_lower"], 2),
         "months of revenue using the month's largest discount"),
    ], "We observe posted prices. We lack the transaction prices and costs needed to assess profit.")
    to_front(s, pg)
    notes(s, 4, [
        "For each month we multiply review counts by either the average daily posted price or the "
        "list price adjusted for the month's largest discount. We sum proportional revenue changes "
        "over months 0–3. Each scenario has its own confidence interval. Games with unknown release "
        "dates stay in the restricted sample.",
        f"Headline (Poisson with the six-month cutoff, keeps zero-review months, "
        f"{count(n['np_age6_events'])} discounts, {count(n['np_age6_games'])} games): "
        f"{num(n['np_age6_m1_R_upper'], 2, True)} [{num(n['np_age6_m1_R_upper_lo'], 2)}, "
        f"{num(n['np_age6_m1_R_upper_hi'], 2)}] upper, {num(n['np_age6_m1_R_lower'], 2)} "
        f"[{num(n['np_age6_m1_R_lower_lo'], 2)}, {num(n['np_age6_m1_R_lower_hi'], 2)}] lower.",
        f"The pre-registered all-games Poisson fit gives losses under both assumptions "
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
          f"Monthly reviews suggest a price elasticity of {num(n['eps'], 2)}. "
          f"Weekly unit estimates range from {num(n['ue_ch_0.95'], 2)} to {num(n['ue_fl_0.39'], 2)}",
          ["The review models use discount timing as an instrument for price. "
           "We cluster standard errors by game. The six-month cutoff retains unknown release dates. " + ITAD])
    cw = 7.5
    panel_header(s, L, TOP, cw, "Price elasticity estimates by measure and sample")
    picture(s, charts / "s5_elasticity.png", L, TOP + 0.48,
            f"Elasticity estimates: reviews 2SLS {num(n['eps'], 2)}; Poisson IV "
            f"{num(n['piv_age6'], 2)}; estimated units {num(n['ue_fl_0.39'], 2)} to "
            f"{num(n['ue_ch_0.95'], 2)}.")
    rx = L + cw + 0.45
    rw = R - rx
    panel_header(s, rx, TOP, rw, "Why the estimates differ")
    ly = label_rows(s, rx, TOP + 0.48, rw, [
        ("Reviews", f"The two-instrument estimate is {num(n['eps'], 2)} "
                    f"(SE {n['eps_se']:.2f}) across {count(n['eps_events'])} discounts."),
        ("Units", "Dividing estimated revenue by price builds a −1 term into the elasticity."),
        ("Poisson", "This model keeps months with zero reviews. Recent launches strongly affect the estimate."),
    ], label_w=1.15, row_h=0.96, size=12.5)
    takeaway(s, rx, ly + 0.2, rw,
             "Below −1, a small price cut raises revenue during the sale if the estimate "
             "captures the response to price alone.", h=BOT - ly - 0.35)
    notes(s, 5, [
        "An elasticity measures the percentage change in demand for a 1% price increase. "
        "Publishers may cut prices as demand weakens. We use discount timing to isolate price variation, "
        "but visibility or promotion could also affect reviews.",
        f"Headline 2SLS (two instruments): {num(n['eps'], 2)} (SE {n['eps_se']:.2f}); dollar alpha "
        f"{n['alpha']:.3f} ({n['alpha_se']:.4f}). Hansen J p = {n['eps_J']:.3f} (log spec): the two "
        f"instruments disagree, so the one-instrument estimates are shown too.",
        f"Poisson IV with the six-month cutoff: {num(n['piv_age6'], 2)} "
        f"[{num(n['piv_age6_lo'], 2)}, {num(n['piv_age6_hi'], 2)}]; on all games "
        f"{num(n['piv_all'], 2)} [{num(n['piv_all_lo'], 2)}, {num(n['piv_all_hi'], 2)}]. "
        f"The month +1 instrument has no stable Poisson IV estimate (DECISIONS.md Q4, Q5.4).",
        f"In the pooled weekly sample, the unit estimate runs from {num(n['ue_fl_0.39'], 2)} "
        f"at b = 0.39 to {num(n['ue_fl_0.95'], 2)} at b = 0.95. For games on the chart all 11 weeks, "
        f"it runs from {num(n['ue_ch_0.39'], 2)} to {num(n['ue_ch_0.95'], 2)} "
        f"({count(n['ue_ch_events'])} events). Diamonds show these two calibration choices.",
        "Holding rank fixed leaves inferred revenue unchanged, so the implied unit elasticity is "
        "already −1. Coding off-chart ranks as 101 masks rank changes in either direction.",
    ], files("eps", "alpha", "tsls_d0_all", "tsls_d0_age6", "piv_age6", "piv_all",
             "ue_fl_0.39", "ue_ch_0.39"))

    # ===================== 6. Optimal discount =============================
    s = content()
    zero_depth = Rs.row("dynamic_discount/fatigue_depth_scale.csv", tier="pooled", label="zero")
    pg = frame(s, 6, "Choosing a discount",
          f"Model A favors {n['dyn_rng_lo']:.0f}–{n['dyn_rng_hi']:.0f}% off across fatigue "
          f"estimates, below the typical {n['dyn_obs_depth']:.0f}% discount",
          ["Model A chooses depth, duration and spacing. Its curve holds timing at the optimum. "
           "Model B varies only depth and omits fatigue. " + ITAD], title_w=tw, panel=True)
    panel_header(s, L, TOP, tw, "Annual revenue by discount depth,", "% above never discounting")
    picture(s, charts / "s6_depth.png", L, TOP + 0.48,
            f"Model A peaks at {n['dyn_depth']:.0f}% off with elasticity {num(n['dyn_list_eps'], 2)} at list. "
            f"Model B peaks at {n['dp_2sls_depth']:.0f}% with elasticity {num(n['eps'], 2)} "
            f"and {n['dp_piv_depth']:.0f}% with elasticity {num(n['piv_age6'], 2)}.")
    navy_panel(s, PX, "What changes the answer?", [
        (f"{n['dyn_rng_lo']:.0f}–{n['dyn_rng_hi']:.0f}%",
         "off in model A as we weaken the estimated penalty from the previous sale’s depth"),
        (f"{n['dp_2sls_depth']:.0f}% or {n['dp_piv_depth']:.0f}%",
         "off in model B, depending on how strongly buyers respond to price"),
        (f"+{n['dyn_gain']:.0f}%",
         "annual revenue in model A versus typical practice when publishers change depth, duration and spacing"),
    ], f"Without any fatigue, model A favors {n['dyn_nofat']:.0f}% off. "
       "Test how the next sale performs.", num_pitch=1.3, desc_h=0.72)
    to_front(s, pg)
    notes(s, 6, [
        f"Model A uses a dollar price coefficient. At the ${n['dyn_list']:.2f} list price, "
        f"the implied elasticity is {num(n['dyn_list_eps'], 2)} and it changes with price. "
        f"The static model favors {n['dyn_static']:.0f}% off. Model A also accounts for the "
        "pre-sale dip, the way lift fades during a sale and the effect of past sales.",
        f"A chooses {n['dyn_depth']:.0f}% off for {n['dyn_L']:.0f} days with {n['dyn_G']:.0f} days off. "
        f"Its projected gain of {n['dyn_gain']:.1f}% compares that entire policy with the median "
        f"schedule since March 2022 ({n['dyn_obs_depth']:.0f}% off, {n['dyn_obs_L']:.0f} days on, "
        f"{n['dyn_obs_G']:.0f} off). These are revenue projections. Costs and profit margins are unknown.",
        f"The selected cases scale the prior-depth penalty from the baseline to the smaller estimate "
        f"from reviews. They give {n['dyn_rng_lo']:.0f}–{n['dyn_rng_hi']:.0f}% off and "
        f"{n['dyn_rng_G_lo']:.0f}–{n['dyn_rng_G_hi']:.0f} days off. Using all events to estimate fatigue "
        f"gives {n['dyn_alt_depth']:.0f}% off and {n['dyn_alt_gap']:.0f} days off. "
        f"Removing just the prior-depth penalty gives {float(zero_depth['depth']):.0f}% off. "
        f"Removing all fatigue gives {n['dyn_nofat']:.0f}% off.",
        f"B fixes seven sale days followed by {n['dp_gap']:.0f} days off. At elasticity "
        f"{num(n['eps'], 2)}, moving from {n['dyn_obs_depth']:.0f}% to {n['dp_2sls_depth']:.0f}% off "
        f"raises its annual gain over never discounting from {n['dp_2sls_gain67']:.1f}% to "
        f"{n['dp_2sls_gain']:.1f}%, a difference of {n['dp_2sls_loss67']:.1f} percentage points. "
        f"With the exploratory Poisson estimate of {num(n['piv_age6'], 2)}, B favors "
        f"{n['dp_piv_depth']:.0f}% off. Compare peak locations carefully because the models "
        "use different price responses, schedules and assumptions about fatigue.",
    ], files("dyn_list_eps", "dyn_rng_hi", "dyn_alt_depth", "dyn_gain", "dyn_nofat",
             "dp_2sls_depth", "dp_piv_depth", "eps", "piv_age6")
       + ["dynamic_discount/moments.json", "dynamic_discount/path_depth.csv", "discount_opt/depth_paths.csv"])

    # ===================== 7. Fatigue =======================================
    s = content()
    gap_30_60 = 100 * n["fat_gap"] * math.log(61 / 31)
    frame(s, 7, "Discount fatigue and spacing",
          f"A 10-point deeper discount predicts a {abs(depth10):.0f}-point smaller gain "
          "in the chance of reaching the top 100 next time",
          [f"Chart lift compares weeks 0–1 with weeks {MINUS}4 to {MINUS}1. Review lift compares log reviews in the sale month with the prior three months. "
           "Errors cluster by game. The clean sample excludes sales "
           "in the prior three months. † Counts sales 91–180 days earlier. " + ITAD])
    lw = 4.3
    panel_header(s, L, TOP, lw, "What predicts the next sale’s lift?")
    big = [
        (f"{num(depth10, 1)} pp",
         f"in top-100 lift per 10 points of prior depth, about a third of the "
         f"{pp(n['fat_mean'], 1, False)}-point average lift"),
        (f"+{gap_30_60:.1f} pp",
         "in predicted top-100 lift when the gap between sales rises from 30 to 60 days"),
        (f"{count(n['fat_events'])} sales",
         "in the full chart sample. Publishers may choose shorter gaps when demand is already weak."),
    ]
    y = TOP + 0.55
    for b_, d_ in big:
        text(s, L, y, lw, 0.5, [b_], size=30, font=SERIF, bold=True, color=NAVY)
        text(s, L, y + 0.55, lw, 0.75, [d_], size=12.5)
        y += 1.48
    rx = L + lw + 0.5
    rw = R - rx
    panel_header(s, rx, TOP, rw, "Estimated change in lift,", "coefficient (SE)")
    c = lambda b_, se_, d=3, sc=1: f"{num(sc * b_, d, True)} ({sc * se_:.{d}f})"  # noqa: E731
    rows = [
        ["Prior depth, per 10 points", c(n["fat_depth"], n["fat_depth_se"], sc=10),
         c(n["fatp_depth"], n["fatp_depth_se"], sc=10), c(n["fatc_depth"], n["fatc_depth_se"], sc=10)],
        ["ln(1 + days since last sale)", c(n["fat_gap"], n["fat_gap_se"]),
         c(n["fatp_gap"], n["fatp_gap_se"]), c(n["fatc_gap"], n["fatc_gap_se"])],
        ["Sales in the previous 180 days", c(n["fat_n180"], n["fat_n180_se"]),
         c(n["fatp_n180"], n["fatp_n180_se"]), c(n["fatc_n91"], n["fatc_n91_se"]) + "†"],
        ["Number of sales", count(n["fat_events"]), count(n["fatp_events"]), count(n["fatc_events"])],
    ]
    ty = table(s, rx, TOP + 0.40, [2.95, 1.55, 1.55, rw - 6.05],
               ["", "Top-100 lift, all", "Top-100 lift, publisher", "Review lift, clean"],
               rows, head_h=0.5, highlight=0, bottom=5.55)
    takeaway(s, rx, ty + 0.25, rw,
             "Deeper prior sales and shorter gaps predict smaller lifts. The number of recent sales "
             "shows no consistent penalty.", h=BOT - ty - 0.4)
    notes(s, 7, [
        "Top-100 lift is the change in the chance of a chart week. The table reports probability "
        "units for the first two columns. The third subtracts mean log reviews in the prior three months from log reviews in the sale month. Models control for game, month and current depth. Multiply probabilities "
        "by 100 for percentage points.",
        f"The full sample gives {num(depth10, 2)} points per 10 points of prior depth. "
        f"Moving from 30 to 60 days changes predicted lift by 100 × {n['fat_gap']:.6f} × ln(61/31) "
        f"or {gap_30_60:.2f} points. The regressor adds one day before taking logs.",
        "The count coefficient is small and positive across all sales and near zero for publisher sales. "
        "The clean review sample was added after seeing results. Its count covers days 91 through 180.",
        "Demand may influence both timing and the next lift. Model A treats these associations as "
        "policy inputs, which is why the alternative fatigue cases matter.",
    ], files("fat_depth", "fatp_depth", "fatc_depth") + ["Gap transformation in submission/src/15_saturation.py"])

    # ===================== 8. Valve's 2022 change ===========================
    s = content()
    frame(s, 8, "Valve’s 2022 rule change",
          "After Valve cut the wait from 42 to 28 days, sales came closer together "
          "with no clear change in relative frequency",
          ["The table compares changes for constrained and other games over the 12 months on each side "
           "of 28 March 2022. Estimates include game and month effects. Standard errors cluster by game. "
           + ITAD])
    cw = 6.6
    panel_header(s, L, TOP, cw, "Gap before each custom discount,", "share of discounts that month")
    picture(s, charts / "s8_cooldown_gaps.png", L, TOP + 0.48,
            "After March 2022, fewer sales followed 41–43 days off. Gaps of 27–29 days became "
            "more common, followed by a shift toward 30 days.")
    rx = L + cw + 0.5
    rw = R - rx
    panel_header(s, rx, TOP, rw, "Changes relative to other games")
    c2 = lambda k, d: f"{num(n[k], d, True)} ({n[k + '_se']:.{d}f})"  # noqa: E731
    full = f"{count(n['cd_con'])} / {count(n['cd_unc'])}"
    chart = f"{count(n['cd_top_con'])} / {count(n['cd_top_unc'])}"
    rows = [
        ["Days on sale", full, c2("did_discount_days", 2)],
        ["New custom sales", full, c2("did_starts_custom", 3)],
        ["Weeks in top 100", chart, c2("did_top100_weeks", 3)],
        ["Log revenue proxy", full, c2("did_ln1p_R_upper", 3)],
    ]
    ty = table(s, rx, TOP + 0.40, [rw - 3.25, 1.65, 1.60],
               ["Monthly outcome", "Constrained / other games", "Change (SE)"], rows,
               head_h=0.5, highlight=1, bottom=4.55)
    pre_max = max(n[f"did_{o}_pre"] for o in ("discount_days", "starts_custom",
                                               "top100_weeks", "ln1p_R_upper"))
    label_rows(s, rx, ty + 0.25, rw, [
        ("Who faced the limit?", "Constrained games often went back on sale as soon as the old rule allowed."),
        ("Why be cautious?", f"The groups already had different trends for every outcome "
                             f"(p < {math.ceil(pre_max * 100) / 100:.2f}). We cannot isolate the rule’s effect."),
    ], label_w=1.32, row_h=[0.90, 1.03], size=12)
    notes(s, 8, [
        f"Among custom sales, the most common gap fell from {n['cd_mode_2021']:.0f} days in 2021 "
        f"to {n['cd_mode_2022']:.0f} in 2022 and reached {n['cd_mode_2026']:.0f} by 2026. "
        "The chart shows shares of sales starting each month. It describes timing across games.",
        f"The table asks a different question. Did constrained games change more than other regular "
        f"discounters? The chart-week estimate uses {count(n['cd_top_con'])} and {count(n['cd_top_unc'])} "
        f"games respectively. The other rows use {count(n['cd_con'])} and {count(n['cd_unc'])}. "
        "The revenue measure is the log of one plus the proxy.",
        "New custom sales show little relative change. That finding allows both groups to increase "
        "frequency. All four pre-trend tests reject parallel trends, including the frequency tests. "
        "The Steam Deck launch around the same time also complicates the demand comparison.",
    ], files("did_discount_days", "cd_con", "cd_top_con", "cd_mode_2021")
       + ["Chart in itad/cooldown/gap_shares_by_month.csv"])

    # ===================== 9. What could be wrong ===========================
    s = content()
    frame(s, 9, "How much confidence should we place in the estimates?",
          "Chart lift stays positive across timing checks. The size of the sales gain "
          "and the four-month payoff remain uncertain",
          [f"Reviews rose in {count(n['sales_primary'])} usable primary cases across {count(n['sales_games'])} "
           f"games and {count(n['sales_secondary'])} secondary cases. These selected reports cannot establish "
           "how many units each review represents. " + ITAD])
    hdr = ["", "Source of uncertainty", "What we checked", "Result", "What remains uncertain"]
    widths = [0.6, 2.35, 3.25, 3.0, W - 0.6 - 2.35 - 3.25 - 3.0]
    rows = [
        ["Publishers pick dates", f"Rule-timed sales and a baseline of weeks {MINUS}4 to {MINUS}2",
         f"{pp(n['rule'])} and {pp(n['m1_refwin'])} pp, versus {pp(n['m1_pub'])} pp overall",
         "Publishers still choose whether to run a sale"],
        ["Missing unit sales", "Rank slopes from 0.39 to 0.95",
         f"Estimated units rise {num(n['u_pub_0.39'], 0)}% to {num(n['u_pub_0.95'], 0)}%",
         "We assign rank 101 to every off-chart week"],
        ["Pre-sale dip", f"Log model with months {MINUS}3 and {MINUS}2 as the baseline",
         f"High-price payoff falls from {num(n['np_ols_m1_R_upper'], 2, True)} to "
         f"{num(n['np_ols_pd_R_upper'], 2, True)} months", "Buyers may wait for a sale, or demand may already be weak"],
        ["Recent launches", "Poisson after excluding known launches under six months old",
         f"{num(n['np_age6_m1_R_lower'], 2)} to {num(n['np_age6_m1_R_upper'], 2, True)} months of revenue",
         "We chose the age cutoff after seeing the results"],
        ["Price instruments", "Both instruments together and the current month alone",
         f"Hansen J p = {n['eps_J']:.3f}. Current month alone gives {num(n['tsls_d0_all'], 2)}",
         "With the age cutoff, next-month Poisson IV has multiple solutions"],
        ["Discount policy", "Model A under sampling variation and different fatigue assumptions",
         f"Central 95% bootstrap interval of {n['dyn_d_lo']:.0f}–{n['dyn_d_hi']:.0f}% off",
         f"Removing all fatigue shifts the optimum to {n['dyn_nofat']:.0f}% off"],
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
    notes(s, 9, [
        "Start with the first two rows. The top-100 result stays positive under both timing checks. "
        "The estimated unit gain depends on the rank conversion, and dividing revenue by price "
        "mechanically raises implied units when price falls.",
        f"All {count(n['sales_primary'])} usable primary cases span only {count(n['sales_games'])} games. "
        f"The {count(n['sales_secondary'])} secondary cases also show rising reviews. Developers select "
        "what to disclose, and sales and review windows differ. See the comparison tables for individual cases.",
        "The high-price scenario uses the month’s mean posted price. The four-month payoff changes "
        "with both the comparison period and the sample.",
        f"In the six-month sample, the next-month log-price Poisson IV fit converges with multiple "
        f"solutions when zero-review months are included. {count(n['piv_lag_failed'])} of "
        f"{count(n['piv_lag_draws'])} bootstrap draws fail. Restricting to positive months yields "
        "a fit that does not converge. We leave that instrument out of policy calculations.",
        "The depth interval uses the 2.5th and 97.5th percentiles. Integer discounts can tie at the "
        "endpoints. Changing the fatigue model introduces a separate source of uncertainty.",
    ], files("rule", "m1_pub", "m1_refwin", "u_pub_0.39", "np_ols_pd_R_upper", "np_age6_m1_R_lower",
             "eps_J", "tsls_d0_all", "piv_lag_failed", "dyn_d_lo", "dyn_nofat", "sales_primary", "sales_secondary")
       + ["dynamic_discount/bootstrap_draws.csv"])

    # ===================== 10. Recommendations ==============================
    s = content()
    PX2 = 8.95
    tw2 = PX2 - L - 0.4
    pg = frame(s, 10, "Recommendations",
          f"Test {n['dyn_depth']:.0f}% off for {n['dyn_L']:.0f} days and track "
          "revenue through the next sale",
          [ITAD], title_w=tw2, panel=True)
    recs = [
        [("Track chart lift. ", True),
         (f"The chance of a top-100 week rose {pp(n['m1_pub'], 1, False)} points for publisher sales "
          f"overall and {pp(n['rule'], 1, False)} points for rule-timed sales.", False)],
        [("Test a smaller cut. ", True),
         (f"Compare the typical {n['dyn_obs_depth']:.0f}% discount with model A’s "
          f"{n['dyn_depth']:.0f}%. A deeper sale predicts a smaller lift next time.", False)],
        [("Vary the gap. ", True),
         (f"Model A favors {n['dyn_G']:.0f} days off. With a weaker penalty for past depth, "
          f"it favors up to {n['dyn_rng_G_hi']:.0f} days off and {n['dyn_rng_hi']:.0f}% discounts.", False)],
        [("Measure four-month revenue. ", True),
         ("Both price scenarios imply losses in the original Poisson sample. Excluding known recent launches "
          "makes the sign depend on price.", False)],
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
        "When Valve shortened the waiting period in 2022, sale timing shifted. We find no clear "
        "relative increase in frequency among games that faced the old limit.",
        f"The 30-day minimum binds in {count(n['dyn_min_hits'])} of {count(n['dyn_draws'])} "
        "model A draws. The model gives little reason to expect a broad gain from another cut.",
        "Test any rule change against total store revenue. A game can gain chart position at another game’s expense.",
    ]
    y = TOP
    for v in valve:
        text(s, ix, y, iw, 1.4, [v], size=14, color=WHITE, spacing=1.0)
        y += 1.55
    to_front(s, pg)
    notes(s, 10, [
        f"Treat {n['dyn_depth']:.0f}% as a starting point for a publisher test. Track actual transaction "
        "prices, units and revenue over the sale and subsequent weeks. Check whether later demand weakens.",
        f"Under selected assumptions about the effect of prior depth, the pooled optimum ranges from "
        f"{n['dyn_rng_lo']:.0f}% to {n['dyn_rng_hi']:.0f}% off with {n['dyn_rng_G_lo']:.0f} to "
        f"{n['dyn_rng_G_hi']:.0f} days between sales. Using all events to estimate fatigue gives "
        f"{n['dyn_alt_depth']:.0f}% and {n['dyn_alt_gap']:.0f} days. Timing recommendations come from model A.",
        f"Against month −1, the exploratory six-month sample spans {num(n['np_age6_m1_R_lower'], 2)} "
        f"to {num(n['np_age6_m1_R_upper'], 2, True)} months of normal revenue. Games with missing release "
        "dates remain in that sample. We lack margins and cannot estimate profit.",
        "The share of draws at the minimum describes one model of publisher revenue. It cannot identify "
        "the platform-wide effect of another rule change. We welcome questions on the assumptions.",
    ], files("m1_pub", "rule", "dyn_depth", "dyn_rng_hi", "dyn_alt_depth", "dyn_min_hits", "fat_depth",
             "np_age6_m1_R_lower", "np_all_m1_R_lower", "did_starts_custom"))

    # ===================== References =======================================
    s = content()
    frame(s, 11, "References", "Research, data and Steam’s discount rules",
          ["Select an underlined source to open it. IsThereAnyDeal (isthereanydeal.com) "
           "provided price histories with permission."], one_line=True)

    def source_link(x, y, w, label, url):
        shape = text(s, x, y, w, 0.30, [label], size=14, bold=True, color=NAVY)
        run = shape.text_frame.paragraphs[0].runs[0]
        # Link the full label box so PowerPoint can preserve the target in PDF exports.
        shape.click_action.hyperlink.address = url
        # Also link the text itself: PowerPoint follows a shape's click action only in Slide Show,
        # while a text link also opens from the editing view (Cmd- or Ctrl-click).
        run.hyperlink.address = url
        run.font.underline = True

    # Link the short citation so the clickable text stays on one line.
    papers = [
        ("Chevalier, J. and Goolsbee, A. (2003)",
         "https://doi.org/10.1023/A:1024634613982",
         "Measuring prices and price competition online: Amazon.com and BarnesandNoble.com. "
         "Quantitative Marketing and Economics 1(2), pp. 203–222."),
        ("Garg, R. and Telang, R. (2013)",
         "https://aisel.aisnet.org/misq/vol37/iss4/14/",
         "Inferring app demand from publicly available data. MIS Quarterly 37(4), 1253–1264."),
        ("Liebowitz, S. J. and Zentner, A. (2024)",
         "https://doi.org/10.1111/jems.12552",
         "The challenges of using ranks to estimate sales. Journal of Economics & Management "
         "Strategy 33(1), 3–24."),
        ("Ghose, A. and Han, S. P. (2014)",
         "https://doi.org/10.1287/mnsc.2014.1945",
         "Estimating demand for mobile applications in the new economy. Management Science "
         "60(6), 1470–1488."),
        ("Li, M., Huang, Y. and Sinha, A. (2020)",
         "https://doi.org/10.1287/isre.2020.0928",
         "Data-driven promotion planning for paid mobile applications. Information Systems "
         "Research 31(3), 1007–1029."),
        ("Cao, J. and Wang, X. (2024)",
         "https://sites.google.com/view/xinbo-wang-econ/research-and-projects",
         "Endogenous consumer reviews and promotion incentives: Evidence from an online "
         "game platform. Working paper. The link opens the authors’ abstract."),
    ]
    colw = (W - 0.5) / 2
    for col, subject in enumerate(("Estimating sales from ranks", "Pricing and promotions")):
        x = L + col * (colw + 0.5)
        panel_header(s, x, TOP, colw, subject)
        for i, (label, url, citation) in enumerate(papers[col * 3:col * 3 + 3]):
            y = TOP + 0.48 + i * 1.03
            source_link(x, y, colw, label, url)
            text(s, x, y + 0.30, colw, 0.67, [citation], size=13, spacing=1.0)
    panel_header(s, L, 5.40, W, "Data and platform documentation")
    source_link(L, 5.89, colw, "Steam Games Dataset",
                "https://data.mendeley.com/datasets/ycy3sy3vj2/1")
    text(s, L, 6.19, colw, 0.52,
         ["Wannigamage, D., Barlow, M., Lakshika, E. and Kasmarik, K. (2020). "
          "Mendeley Data, version 1 (CC BY 4.0)."], size=13)
    for i, (label, url) in enumerate([
            ("IsThereAnyDeal API", "https://docs.isthereanydeal.com/"),
            ("Steam Web API", "https://partner.steamgames.com/doc/webapi_overview"),
            ("Steam Top Sellers", "https://partner.steamgames.com/doc/store/top_sellers"),
            ("Steam discount rules", "https://partner.steamgames.com/doc/marketing/discounts")]):
        source_link(L + colw + 0.5 + (i % 2) * 3.0, 5.89 + (i // 2) * 0.42,
                    colw - 3.0, label, url)
    notes(s, 11, [
        "Use the rank papers to explain the conversion on slide 2. Each market needs its own "
        "calibration. The studies on the right give context for pricing and promotion decisions.",
        "The paper links open journal records, except for Cao and Wang’s working paper. "
        "The team’s literature review in reports/LITERATURE.md gives the comparison details.",
        "For the developer disclosures behind the sales check, use the source_url and flags "
        "columns of the primary and secondary case tables. Selection and different reporting "
        "windows limit what these cases tell us about the size of a sales response.",
    ], ["sales_validation/comparison.csv", "sales_validation/secondary/comparison.csv"])

    # ===================== Appendix =========================================
    p2 = n["_pred2"]
    es1 = n["_es1"]
    s = content()
    frame(s, 12, "Appendix · Forecasting player activity",
          "The forecast ranks discounts well but understates large gains "
          "in the Summer 2020 sale",
          [f"Note: We tuned models on {count(p2['n_dev'])} earlier discounts and scored "
           f"{count(p2['n_test'])} summer discounts. An earlier study version already used "
           "this test sale. MAE is mean absolute error in first-week log lift. "
           "Source: Mendeley Steam Games Dataset (CC BY 4.0), Steam Web API and team analysis."])
    panel_header(s, L, TOP, 7.0, "Forecast accuracy in the Summer 2020 sale")
    table(s, L, TOP + 0.48, [3.6, 1.7, 1.7], ["Model", "MAE", "R²"], [
        [lab, f"{n[f'p2_{m}_mae']:.3f}", num(n[f"p2_{m}_r2"], 3)] for m, lab in (
            ("train_mean", "Training mean"), ("ols", "Ordinary least squares"), ("lasso", "LASSO"),
            ("forest", "Random forest"), ("boosting", "Gradient boosting"),
            ("average", "Average of LASSO, forest and boosting"))
    ], highlight=5, bottom=BOT)
    appendix_read(s, f"The combined forecast explains {100 * n['p2_average_r2']:.0f}% of "
                     f"variation in log lift. Mean log lift converts to a {n['p2_low_actual']:.0f}% gain "
                     f"in the bottom fifth of forecasts and a {n['p2_high_actual']:.0f}% gain in the top fifth.")
    x = L + 7.6
    panel_header(s, x, 4.25, R - x, "Where the forecast misses")
    text(s, x, 4.85, R - x, 1.70, [
        f"On the same scale, the forecast for the top fifth was only {n['p2_high_pred']:.0f}%. "
        f"Across all discounts, actual lift exceeded the forecast by {n['p2_bias']:.3f} log points on average.",
        "Publishers can use the ranking to prioritize tests. The size of the gain remains uncertain.",
    ], size=14, after=10)
    notes(s, 12, [
        "Model 8 predicts first-week player activity. Validation on earlier time periods selected "
        "the average of LASSO, random forest and boosting. Boosting alone scored slightly better "
        "in the summer sale. Switching after seeing those scores would bias the comparison.",
        "This is a retrospective exercise. The team had seen the test period in earlier work, "
        "and some inputs were imperfectly known when a sale began. A forecast cannot establish "
        "how changing the discount would affect demand.",
        "Group events by predicted lift. The bottom and top fifths use the average model’s "
        "first and last quintiles. Average log lift within each group, then convert the mean "
        "to a percentage with 100 times (exp(mean) minus 1). Apply the same calculation to "
        "the forecasts. Bias is actual minus predicted log lift.",
    ], ["prediction_v2/test_scores.csv (mae, r2, bias)",
        "prediction_v2/quintiles.csv (average, mean_actual_pct and mean_pred_pct)",
        "prediction_v2/summary.json (n_test, n_dev and prior use of the test period)",
        "prediction_v2/feature_availability.csv"])

    s = content()
    pub1, plat1 = es1["publisher"], es1["platform"]
    frame(s, 13, "Appendix · Daily player activity",
          f"First-week player activity rose {n['es_slope']:.1f}% around publisher discounts "
          f"and {plat1['week1']['pct']:.1f}% around Steam-wide sales",
          [f"Note: {count(n['_br1']['sample_games'])} games, April 2019 to August 2020. "
           "We model log(1 + mean daily players), compare days 0–6 with the day before "
           "the discount and cluster errors by game. "
           "Source: Mendeley Steam Games Dataset (CC BY 4.0) and team analysis."])
    panel_header(s, L, TOP, 7.0, "First-week change relative to controls,", "% [95% interval]")
    table(s, L, TOP + 0.48, [4.0, 3.0], ["Discount and comparison group", "Change"], [
        ["Publisher, matched on level and trend", f"{num(n['es_slope'], 1, True)}% "
         f"[{n['es_slope_lo']:.1f}, {n['es_slope_hi']:.1f}]"],
        ["Publisher, original comparison group", f"{num(pub1['week1']['pct'], 1, True)}% "
         f"[{pub1['week1']['ci_lo_pct']:.1f}, {pub1['week1']['ci_hi_pct']:.1f}]"],
        ["Steam-wide sale", f"{num(plat1['week1']['pct'], 1, True)}% [{plat1['week1']['ci_lo_pct']:.1f}, "
                            f"{plat1['week1']['ci_hi_pct']:.1f}]"],
    ], highlight=0, bottom=4.82)
    takeaway(s, L, 5.20, 7.0, "Matching games on both their earlier player counts and "
             "their trends barely changes the publisher estimate.", h=1.30)
    appendix_read(s, "Both player activity and chart placement rose more around publisher "
                     "discounts than around Steam-wide sales.")
    x = L + 7.6
    panel_header(s, x, 4.25, R - x, "What player counts miss")
    text(s, x, 4.85, R - x, 1.70,
         ["Existing owners can return during a sale. More active players need not mean as many "
          "new buyers, and the two types of sale may attract different games."], size=14)
    notes(s, 13, [
        f"The test for different trends before the sale gives p = {n['es_slope_pre']:.2f} "
        f"with trend matching and p = {pub1['pretrend']['p']:.3f} in the original design. "
        "The first result leaves room for selection even though the test does not reject.",
        "The table converts the log estimates to percentage changes in one plus the daily "
        "mean player count. The two sale designs use their own control groups.",
    ], ["panels_v2/build_report.json (sample_games)",
        "event_study_v2/match_level_slope/summary.json (settings, publisher.week1 and pretrend)",
        "event_study/summary.json (publisher.week1, platform.week1 and pretrend)"])

    s = content()
    frame(s, 14, "Appendix · Competition within a genre",
          "The data leave open how much a discount shifts demand away from games in the same genre",
          ["Note: The model compares a game’s review response to its own price cut (b1) "
           "and to same-genre rivals’ cuts (b2). We calculate λ = −b2/b1 and α = b1 + b2. "
           + ITAD])
    panel_header(s, L, TOP, 7.0, "Nested logit estimates,", "standard errors in parentheses")
    table(s, L, TOP + 0.48, [4.0, 3.0], ["Parameter", "Estimate"], [
        ["b1, own price cut", f"{n['nl_b1']:.4f} ({n['nl_b1_se']:.4f})"],
        ["b2, rivals’ price cuts", f"{n['nl_b2']:.4f} ({n['nl_b2_se']:.4f})"],
        ["λ, nesting parameter", num(n["lam"], 4)],
        ["α, price coefficient per dollar", f"{n['nl_alpha']:.4f}"],
    ], highlight=2, bottom=BOT)
    appendix_read(s, f"The estimate of extra switching within a genre is close to zero. "
                     f"The 95% bootstrap interval for λ runs from {num(n['lam_lo'], 3)} "
                     f"to {num(n['lam_hi'], 3)}.")
    x = L + 7.6
    panel_header(s, x, 4.25, R - x, "Why the estimate is inconclusive")
    text(s, x, 4.85, R - x, 1.70, [
        "The model requires a nonnegative nesting parameter. The estimate falls below zero, "
        "so the fitted model fails that check.",
        "We cannot rule out switching or infer how much a publisher loses on its other games.",
    ], size=14, after=10)
    notes(s, 14, [
        "Model 7 asks whether a price cut draws more demand from same-genre rivals than a "
        "plain logit would predict. A zero nesting parameter still allows substitution.",
        "The main genre fit fails the nesting restriction. Use it as a diagnostic only. "
        "Do not use it to value losses on rival games or to justify a platform-wide change.",
    ], files("lam", "nl_b1", "nl_alpha"))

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
