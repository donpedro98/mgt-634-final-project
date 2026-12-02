"""Phase 7: build the final report PDF with reportlab (runbook section 8).

Every number in the text and tables is read from output/ (and DECISIONS.md for the appendix) at build time.
Figure 1 (the sale calendar) is drawn here from output/panels_v2; all other figures come from the phase outputs.
Never overwrites: writes report/final_report.pdf, or final_report_v2.pdf, _v3, ... if earlier versions exist.

Usage: uv run python -I 07_build_report.py
"""
import glob
import json
import os
import re

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, ListFlowable, ListItem, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

ROOT = os.path.dirname(os.path.abspath(__file__))
O = os.path.join(ROOT, "output")
P = os.path.join(O, "panels_v2")
FIGDIR = os.path.join(O, "report_figures")
OLIVE, RUST, GRAY, PALE = "#636e4f", "#993f2a", "#999999", "#fbebb7"


# ---------------------------------------------------------------- inputs
def J(*p):
    return json.load(open(os.path.join(O, *p)))


BR = J("panels_v2", "build_report.json")
BR1 = J("panels", "build_report.json")          # v1 build read the raw player files (v2 reused its cache)
ES = J("event_study", "summary.json")
HET = pd.read_csv(os.path.join(O, "event_study", "heterogeneity.csv"))
RT = pd.read_csv(os.path.join(O, "demand", "results_table.csv"))
CC = J("demand", "crosscheck.json")
DG = pd.read_csv(os.path.join(O, "demand", "diagnostics", "diagnostics.csv"))
RF = pd.read_csv(os.path.join(O, "demand", "diagnostics", "reduced_form.csv"))
HA = J("demand", "event_alpha", "headline.json")
OP = J("optimal_v2", "summary.json")
ON = pd.read_csv(os.path.join(O, "optimal_v2", "summary_by_nest.csv"))
PR = J("prediction", "summary.json") if os.path.exists(os.path.join(O, "prediction", "summary.json")) else None
WIN = pd.read_csv(os.path.join(P, "sale_windows.csv"))
SP = pd.read_parquet(os.path.join(P, "spells.parquet"))
GDD = pd.read_parquet(os.path.join(P, "game_day.parquet"), columns=["date"]).date
D0, D1 = GDD.min(), GDD.max()
SPAN_M = (D1 - D0).days / 30.44


def dstr(d):
    return d.strftime("%-d %B %Y")


# ---------------------------------------------------------------- formatting
def n(x):
    return "{:,}".format(int(round(x)))


def f(x, d=2):
    return ("{:,.%df}" % d).format(x).replace("-", "\u2212")


def pct(x, d=0, sign=True):
    return (("{:+,.%df}%%" if sign else "{:,.%df}%%") % d).format(x).replace("-", "\u2212")


def share(x, d=0):
    return pct(100 * x, d, sign=False)


def pval(p):
    return "< 0.001" if p < 0.001 else f(p, 3)


def pv(p):
    return "p < 0.001" if p < 0.001 else "p = " + f(p, 3)


# ---------------------------------------------------------------- fonts and styles
def register_fonts():
    reg = font_manager.findfont("DejaVu Sans")
    d = os.path.dirname(reg)
    for name, fn in [("DV", "DejaVuSans.ttf"), ("DV-B", "DejaVuSans-Bold.ttf"), ("DV-I", "DejaVuSans-Oblique.ttf"),
                     ("DV-BI", "DejaVuSans-BoldOblique.ttf"), ("DVM", "DejaVuSansMono.ttf")]:
        pdfmetrics.registerFont(TTFont(name, os.path.join(d, fn)))
    pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV-I", boldItalic="DV-BI")


register_fonts()
INK = colors.HexColor("#222222")
ST = {
    "title": ParagraphStyle("title", fontName="DV-B", fontSize=19, leading=23, textColor=colors.HexColor(OLIVE), spaceAfter=4),
    "sub": ParagraphStyle("sub", fontName="DV", fontSize=10, leading=13, textColor=colors.HexColor("#555555"), spaceAfter=14),
    "h1": ParagraphStyle("h1", fontName="DV-B", fontSize=13, leading=16, textColor=colors.HexColor(OLIVE), spaceBefore=12, spaceAfter=5),
    "h2": ParagraphStyle("h2", fontName="DV-B", fontSize=10.5, leading=13.5, textColor=INK, spaceBefore=8, spaceAfter=3),
    "body": ParagraphStyle("body", fontName="DV", fontSize=9.3, leading=13.2, textColor=INK, spaceAfter=6, alignment=TA_LEFT),
    "abs": ParagraphStyle("abs", fontName="DV", fontSize=9.3, leading=13.2, textColor=INK, leftIndent=14, rightIndent=14,
                          spaceAfter=8, backColor=colors.HexColor("#f6f6f2"), borderPadding=8),
    "cap": ParagraphStyle("cap", fontName="DV", fontSize=8.2, leading=11, textColor=colors.HexColor("#555555"), spaceAfter=10),
    "cell": ParagraphStyle("cell", fontName="DV", fontSize=7.8, leading=9.8, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName="DV-B", fontSize=7.8, leading=9.8, textColor=INK),
    "small": ParagraphStyle("small", fontName="DV", fontSize=7.8, leading=10.2, textColor=INK, spaceAfter=3),
    "smallh": ParagraphStyle("smallh", fontName="DV-B", fontSize=8.6, leading=11, textColor=INK, spaceBefore=6, spaceAfter=2),
}
W = letter[0] - 1.8 * inch


def para(t, s="body"):
    return Paragraph(t, ST[s])


def bullets(items, s="body"):
    lf = ListFlowable([ListItem(para(i, s), leftIndent=12, value="•") for i in items], bulletType="bullet", start="•",
                      leftIndent=12, bulletFontName="DV", bulletFontSize=8)
    lf._plain = [re.sub(r"<[^>]+>", "", i) for i in items]
    return lf


def table(rows, widths=None, header=True, s="cell"):
    data = [[c if not isinstance(c, str) else Paragraph(c, ST["cellb" if (header and i == 0) else s]) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#999999")),
          ("LINEBELOW", (0, -1), (-1, -1), 0.6, colors.HexColor("#999999")),
          ("TOPPADDING", (0, 0), (-1, -1), 2.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
          ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]
    for i in range(1, len(rows)):
        if i % 2 == 0:
            st.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f7f7f4")))
    t.setStyle(TableStyle(st))
    return t


FIGN = [0]


def figure(path, caption, width=W):
    from reportlab.lib.utils import ImageReader
    iw, ih = ImageReader(path).getSize()
    FIGN[0] += 1
    img = Image(path, width=width, height=width * ih / iw)
    return KeepTogether([img, Spacer(1, 4), para("<b>Figure %d.</b> %s" % (FIGN[0], caption), "cap")])


TABN = [0]


def tcap(text):
    TABN[0] += 1
    return para("<b>Table %d.</b> %s" % (TABN[0], text), "cap")


# ---------------------------------------------------------------- figure 1 (sale calendar)
def fig1():
    path = os.path.join(FIGDIR, "fig1_sale_calendar.png")
    if os.path.exists(path):
        return path
    os.makedirs(FIGDIR, exist_ok=True)
    gd = pd.read_parquet(os.path.join(P, "game_day.parquet"), columns=["date", "on_discount", "price_observed"])
    gd = gd[gd.price_observed]
    daily = gd.groupby("date").on_discount.mean()
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": "#cccccc", "axes.grid": True,
                         "grid.color": "#eeeeee", "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False,
                         "xtick.color": "#666666", "ytick.color": "#666666", "axes.labelcolor": "#666666"})
    fig, ax = plt.subplots(figsize=(7.0, 3.0))
    for w in WIN.itertuples():
        s, e = pd.Timestamp(w.start), pd.Timestamp(w.end)
        ax.axvspan(s, e + pd.Timedelta(days=1), color=PALE, lw=0, zorder=0)
        ax.annotate(w.name.replace(" 20", " '"), (s + (e - s) / 2, 100 * w.peak_share), xytext=(0, 4), textcoords="offset points",
                    ha="center", va="bottom", fontsize=7.5, color="#737373", style="italic")
    ax.plot(daily.index, 100 * daily.values, color=OLIVE, lw=1.4, zorder=3)
    ax.set_ylabel("Games on discount (%)")
    ax.set_ylim(0, 105)
    ax.margins(x=0.01)
    import matplotlib.dates as mdates
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


# ---------------------------------------------------------------- markdown appendix
def md_inline(t):
    t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\\*", "&#42;")
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`([^`]+)`", r'<font name="DVM" size="7">\1</font>', t)
    t = re.sub(r"(?<![\w*])\*([^*<>]+)\*(?![\w*])", r"<i>\1</i>", t)
    return t


def markdown_flow(path, skip_title=True):
    out, tbl = [], []

    def flush():
        if tbl:
            rows = [[md_inline(c.strip()) for c in r.strip().strip("|").split("|")] for r in tbl if not re.match(r"^\|[\s:|-]+\|$", r.strip())]
            k = max(len(r) for r in rows)
            rows = [r + [""] * (k - len(r)) for r in rows]
            out.append(table(rows, widths=[W / k] * k))
            out.append(Spacer(1, 4))
            tbl.clear()

    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if line.startswith("|"):
            tbl.append(line)
            continue
        flush()
        if not line.strip() or line.strip() == "---":
            continue
        if line.startswith("# "):
            if not skip_title:
                out.append(para(md_inline(line[2:]), "h2"))
        elif line.startswith("## "):
            out.append(para(md_inline(line[3:]), "smallh"))
        elif line.startswith("### "):
            out.append(para("<i>%s</i>" % md_inline(line[4:]), "smallh"))
        elif re.match(r"^\s*[-*] ", line):
            ind = len(line) - len(line.lstrip())
            out.append(Paragraph("• " + md_inline(line.strip()[2:]), ParagraphStyle("b", parent=ST["small"], leftIndent=8 + ind * 4, firstLineIndent=-7)))
        elif re.match(r"^\d+\. ", line.strip()):
            out.append(para(md_inline(line.strip()), "small"))
        else:
            out.append(para(md_inline(line), "small"))
    flush()
    return out


# ---------------------------------------------------------------- content
def build(path):
    es_p, es_u, es_c = ES["platform"], ES["publisher"], ES["platform_clean_treated"]
    head = OP["headline"]
    a_all = HA["robustness_all_months"]["alpha"]
    a_sf = HA["baseline_sale_free_months"]["alpha"]
    rngA, rngB = HA["range"]["A_logit_sale_calendar"], HA["range"]["B_logit_month_fe"]
    tier = ON[(ON.alpha_option == "headline") & (ON.dimension == "price_tier")].set_index("group")
    nestt = ON[(ON.alpha_option == "headline") & (ON.dimension == "nest_tag")].set_index("group")
    dep = lambda d, g: HET[(HET.design == d) & (HET.dimension == "depth_bin") & (HET.group == g)].iloc[0]
    sp_pg = float(SP.groupby("appid").size().median())
    n_games = BR["sample_games"]
    months = BR["settings"]["months"]
    n_months = len(pd.period_range(months[0], months[1], freq="M"))
    wins = len(WIN)
    rt = RT.set_index("spec")
    valid_specs = RT[RT.valid & (RT.estimator != "ols")]
    story = []

    # title + abstract
    story += [para("Do Steam Discounts Pay Off?", "title"),
              para("MGT 634 Final Project · [team names] · December 2026", "sub")]
    story.append(para(
        "<b>Abstract.</b> Publishers on Steam discount constantly and deeply, but does it pay? We assemble daily prices and player "
        "counts and monthly review counts for %s paid games from %s to %s. A stacked event study shows that daily "
        "players rise %s in the first week of a discount that starts in a platform-wide sale and %s when the publisher times the "
        "discount itself, with deeper discounts producing larger lifts. Standard instrumental-variable demand estimates fail basic "
        "validity checks, so we estimate the price coefficient from a monthly event study of publisher-timed discounts "
        "(α = %s per dollar) and use it in a logit demand model. At observed prices the median own-price elasticity is %s. "
        "The revenue-maximizing discount for the median game is %s against an actual depth of %s in sale months: cheap games "
        "over-discount and expensive games under-discount. In this static model the median game could raise revenue by %s, an "
        "upper bound because temporary discounts pull purchases forward."
        % (n(n_games), D0.strftime("%B %Y"), D1.strftime("%B %Y"), pct(es_p["week1"]["pct"]), pct(es_u["week1"]["pct"]), f(a_all["alpha"], 3), f(head["median_elasticity_actual"], 2),
           share(head["median_opt_discount_constrained"]), share(head["median_actual_depth_sale_months"]),
           pct(head["revenue_gain_pct_median_game"])), "abs"))

    # 2 question
    story += [para("1. Question and decision", "h1"), para(
        "A publisher on Steam chooses when to discount and how deeply. Valve sets a calendar of platform-wide sales; between them, "
        "publishers run their own discounts, subject to a cool-down between discounts. Discounts are everywhere: %s of all "
        "game-days are discounted, %s of %s games discount at least once in about %s months, and the median game runs %s discount "
        "spells at a median depth of %s. The decision at stake is whether these discounts raise revenue, and how deep a discount "
        "should be. Valve's revenue is a fixed share of publisher revenue, so the same question matters for how Valve designs its "
        "sale calendar and discount rules."
        % (share(BR["share_game_days_discounted_sample"], 1), n(BR["games_ever_discounted"]), n(n_games), n(SPAN_M),
           f(sp_pg, 0), share(float(SP.depth.median()) / 100)))]
    story.append(para(
        "The obvious regression of sales on price is misleading. Publishers time discounts to moments when demand is high (a "
        "sequel, an update, a holiday) or low (a game that has stopped selling), so price is correlated with unobserved demand. "
        "We use two sources of variation that are closer to experiments: discounts that start on the first day of a Valve-scheduled "
        "sale, and publisher-timed discounts compared with similar games on the same calendar days."))

    # 3 data
    story += [para("2. Data", "h1"), para(
        "<b>Sources.</b> (i) The Mendeley <i>Steam Games Dataset</i> (CC BY 4.0): daily list and final prices for %s paid games "
        "(%s days, %s to %s), concurrent player counts (5-minute readings for the top %s apps and hourly for the next %s), and "
        "genres, tags, publishers and release dates. (ii) Steam's review-histogram endpoint: monthly counts of positive and negative "
        "reviews since launch for every game. (iii) Steam's store API, used to fill gaps in the metadata. All Steam data were "
        "downloaded at about one request per second on 18 November 2026."
        % (n(BR["price_files"]), n(BR["price_days_total"]), dstr(D0), dstr(D1), n(BR1["PlayerCountHistoryPart1_files"]),
           n(BR1["PlayerCountHistoryPart2_files"]))),
        para(
        "<b>Quantity proxies.</b> Steam does not publish sales. We use two proxies: daily average concurrent players (a stock of "
        "active owners, available for all %s games with no missing days) and monthly new reviews (a flow closely tied to purchases; "
        "game fixed effects absorb each game's review-to-sale ratio). %s of game-months have zero reviews; the demand model drops them "
        "and checks a 0.5-review pseudo-count."
        % (n(BR["players_paid_games"]), share(BR["zero_review_share"], 1))),
        para(
        "<b>Sample.</b> Of the %s priced games, we drop %s: %s DLC packs, %s mod and %s game whose listed release date is on or after "
        "%s. The analysis panels have %s game-days, %s game-months (%s to %s, full months only) and %s discount spells."
        % (n(BR["price_files"]), n(len(BR["sample_dropped"])), n(sum(d["type"] == "dlc" for d in BR["sample_dropped"])),
           n(sum(d["type"] == "mod" for d in BR["sample_dropped"])),
           n(sum(d["type"] == "game" for d in BR["sample_dropped"])), dstr(pd.Timestamp(BR["settings"]["RELEASED_BEFORE"])),
           n(BR["game_day_rows"]), n(BR["game_month_rows"]), months[0], months[1], n(BR["spells"])))]

    # 4 descriptive
    story += [para("3. Descriptive facts", "h1"), para(
        "Figure 1 shows the share of games on discount each day. On the median day %s of games are discounted; during the %s "
        "platform-wide sale windows the share jumps above %s and peaks at %s. We define a sale window as "
        "a run of at least three days on which at least max(30%%, 2.5 × the median daily share) of games are discounted; this "
        "recovers exactly the six windows found in our pilot. %s of discount spells overlap a sale window; the rest are timed by the "
        "publisher."
        % (share(BR["median_daily_share_discounted"], 1), n(wins), share(BR["sale_threshold"]), share(WIN.peak_share.max()), share(BR["spells_overlapping_sale_share"]))),
        figure(fig1(), "Share of games on discount each day, April 2019 to August 2020. Shaded bands are the %d platform-wide sale "
               "windows identified from the data; labels give Valve's names. Read: during the Winter 2019 sale about %s of games were "
               "discounted on the same day." % (wins, share(WIN.set_index("name").loc["Winter 2019", "peak_share"])), width=W * 0.92)]

    # 5 event study
    story += [para("4. Event study: how players respond to a discount", "h1"), para(
        "<b>Design.</b> We stack one comparison per discount event. In the <i>platform</i> design there is one stack per sale "
        "window: treated games are discounted on the sale's first day; controls are games not discounted at any point from 14 days "
        "before to 21 days after. In the <i>publisher</i> design each clean publisher-timed discount (no discount in the previous "
        "14 days, no overlap with a platform sale) is its own stack, matched to the %s games with the closest pre-period player "
        "level that were not discounted over the same calendar days. The outcome is log(daily players + 1); the model has "
        "game×stack and calendar-day×stack fixed effects and one coefficient per event day, with day −1 as the reference; standard "
        "errors are clustered by game." % ES["settings"]["n_match"])]
    story.append(table([
        ["", "Platform sale", "Platform, treated clean before", "Publisher-timed"],
        ["First-week effect (days 0–6)", "%s (95%% CI %s to %s)" % (pct(es_p["week1"]["pct"], 1), pct(es_p["week1"]["ci_lo_pct"], 1), pct(es_p["week1"]["ci_hi_pct"], 1)),
         pct(es_c["week1"]["pct"], 1), "%s (%s to %s)" % (pct(es_u["week1"]["pct"], 1), pct(es_u["week1"]["ci_lo_pct"], 1), pct(es_u["week1"]["ci_hi_pct"], 1))],
        ["Days 15–21", pct(es_p["late_days_15_21"]["pct"], 1), pct(es_c["late_days_15_21"]["pct"], 1), pct(es_u["late_days_15_21"]["pct"], 1)],
        ["Pre-trend test, %d coefficients (F, p)" % es_p["pretrend"]["df1"], "%s, %s" % (f(es_p["pretrend"]["F"], 2), pv(es_p["pretrend"]["p"])),
         "%s, %s" % (f(es_c["pretrend"]["F"], 2), pv(es_c["pretrend"]["p"])), "%s, %s" % (f(es_u["pretrend"]["F"], 2), pv(es_u["pretrend"]["p"]))],
        ["Treated events / games", "%s / %s" % (n(es_p["n_treated_units"]), n(es_p["n_treated_games"])),
         "%s / %s" % (n(es_c["n_treated_units"]), n(es_c["n_treated_games"])), "%s / %s" % (n(es_u["n_treated_units"]), n(es_u["n_treated_games"]))],
    ], widths=[1.85 * inch, 1.75 * inch, 1.35 * inch, 1.75 * inch]))
    story.append(tcap("Event-study estimates. Effects are percentage differences in daily players relative to control games; source "
                      "<font name='DVM' size='7'>output/event_study/summary.json</font>."))
    cp = pd.read_csv(os.path.join(O, "event_study", "coefs_platform.csv")).set_index("k")
    cu = pd.read_csv(os.path.join(O, "event_study", "coefs_publisher.csv")).set_index("k")
    story += [figure(os.path.join(O, "event_study", "figures", "fig_event_study_paths.png"),
                     "Daily players of discounted games relative to control games, by days since the discount started, with 95%% "
                     "confidence bands. The shaded band is the first week. Read: four days into a platform sale, discounted games have "
                     "%s more players than comparable undiscounted games; for a publisher-timed discount the peak is %s on day %d."
                     % (pct(cp.loc[4, "beta_pct"]), pct(cu.beta_pct.max()), int(cu.beta_pct.idxmax())))]
    story.append(para(
        "Players rise sharply once a discount starts: by %s in the first week of a platform sale and by %s for a publisher-timed "
        "discount. The publisher-timed response is larger, plausibly because a publisher's own discount stands out while a platform "
        "sale discounts most games at once. Pre-period coefficients are small (a few percent) but jointly significant in every design; "
        "with thousands of events, differences of 2–3%% are detectable. Much of the platform pre-trend is a dip on the day before the "
        "sale, consistent with buyers waiting for it. The effects do not return to zero by day 21 (%s and %s on day 21): players are a "
        "stock of active owners, so new buyers keep playing after the discount ends. Compared with the pilot's raw before-after "
        "changes (+%s%% and +%s%%), the controlled estimates are smaller for platform sales, as expected once the site-wide surge in "
        "traffic during a sale is removed."
        % (pct(es_p["week1"]["pct"]), pct(es_u["week1"]["pct"]), pct(ES["decay_check"]["platform_day21_pct"]), pct(ES["decay_check"]["publisher_day21_pct"]),
           f(ES["pilot_comparison"]["pilot_platform_week1_pct"], 0), f(ES["pilot_comparison"]["pilot_publisher_week1_pct"], 0))))
    story += [figure(os.path.join(O, "event_study", "figures", "fig_event_study_depth.png"),
                     "First-week player effect by discount depth (95%% confidence intervals; n = discount events). Read: in "
                     "publisher-timed discounts, 75%%+ off raises first-week players by %s against %s for 1–24%% off."
                     % (pct(dep("publisher", "75%+").week1_pct), pct(dep("publisher", "1-24%").week1_pct)), width=W * 0.95)]
    hv = lambda d, dim, g: float(HET[(HET.design == d) & (HET.dimension == dim) & (HET.group == g)].week1_pct.iloc[0])
    story.append(para(
        "The response rises with depth in both designs (Figure 3). Figure 4 shows other subgroups. In platform sales the "
        "first-week effect falls with the game's pre-discount player level (%s for the lowest third, %s for the highest); in "
        "publisher-timed discounts it is largest for the middle third (%s). In both designs games one to three years old respond most "
        "(%s and %s, against %s and %s for games over three years old)."
        % (pct(hv("platform", "pre_level", "low")), pct(hv("platform", "pre_level", "high")), pct(hv("publisher", "pre_level", "middle")),
           pct(hv("platform", "age_bin", "1-3 years")), pct(hv("publisher", "age_bin", "1-3 years")),
           pct(hv("platform", "age_bin", ">3 years")), pct(hv("publisher", "age_bin", ">3 years")))))
    story.append(figure(os.path.join(O, "event_study", "figures", "fig_event_study_heterogeneity.png"),
                        "First-week player effect by subgroup in both designs (95%% intervals), including both genre-nest definitions. "
                        "Read: each dot is the effect for discounts in that subgroup; bars that do not overlap indicate clearly "
                        "different responses. Source: output/event_study/heterogeneity.csv.", width=W * 0.9))

    # 6 demand
    story += [para("5. Demand model", "h1"), para(
        "<b>Specification.</b> Following Berry (1994) and the Class 20 nested-logit specification, ln s<sub>jt</sub> − ln s<sub>0t</sub> "
        "= x<sub>jt</sub>β − αp<sub>jt</sub> + λ ln s<sub>j|g,t</sub> + μ<sub>j</sub> + ξ<sub>jt</sub>, where s<sub>jt</sub> is monthly "
        "reviews over Steam's monthly active users (%s million in 2019, %s million in 2020), p<sub>jt</sub> the average transaction "
        "price in the month, g a genre nest, and μ<sub>j</sub> a game fixed effect (all variables demeaned within game). x contains "
        "log age, the cumulative review score up to the previous month, a December indicator and the share of the month's days inside "
        "a platform sale. Price and the within-nest share are endogenous. Instruments: the sale share interacted with pre-determined "
        "characteristics (age at the start of the sample, the game's typical past discount depth, and an indicator for no earlier "
        "discount) and rival characteristics within nest and month (BLP-style counts, scores and ages). The cool-down rule was dropped "
        "as an instrument: the data show it bound for many publishers but not reliably."
        % (f(BR["settings"]["MAU"]["2019"] / 1e6, 0), f(BR["settings"]["MAU"]["2020"] / 1e6, 1)))]
    def rrow(s, lab):
        r = rt.loc[s]
        fs = "%s / %s" % (f(r.fs_price_avg_F, 0), f(r.fs_ln_sjg_F, 0)) if pd.notna(r.get("fs_ln_sjg_F", np.nan)) else (f(r.fs_price_avg_F, 0) if pd.notna(r.fs_price_avg_F) else "—")
        return [lab, "%s (%s)" % (f(r.alpha, 4), f(r.alpha_se, 4)), "%s (%s)" % (f(r["lambda"], 2), f(r.lambda_se, 2)) if r.nested else "—",
                fs, pval(r.hansen_J_p) if pd.notna(r.hansen_J_p) else "—", "yes" if r.valid else "no", n(r.n)]
    rows = [["Specification", "α (SE)", "λ (SE)", "First-stage F (p / ln s<sub>j|g</sub>)", "Hansen J p", "Valid", "N"],
            rrow("a_ols_logit", "(a) OLS logit")]
    for nd, lab in [("genre", "genre"), ("tag", "tag")]:
        rows += [rrow("b_2sls_logit_%s" % nd, "(b) 2SLS logit, %s" % lab), rrow("c_2sls_nl_%s" % nd, "(c) 2SLS nested, %s" % lab),
                 rrow("d_gmm_nl_%s" % nd, "(d) GMM nested, %s" % lab), rrow("e_2sls_nl_monthfe_%s" % nd, "(e) (c) + month FE, %s" % lab),
                 rrow("g_2sls_nl_precovid_%s" % nd, "(g) (c) to Feb 2020, %s" % lab), rrow("h_2sls_nl_pseudo_%s" % nd, "(h) (c) zeros = 0.5, %s" % lab)]
    story.append(table(rows, widths=[1.75 * inch, 0.95 * inch, 0.75 * inch, 1.2 * inch, 0.7 * inch, 0.5 * inch, 0.55 * inch]))
    story.append(tcap("Demand specifications (a)–(h) under both nest definitions (genre = first listed Steam genre; tag = top-voted "
                      "user tag). Spec (f), market size × 0.5 and × 2, is identical to (c) to the reported precision and is in the "
                      "appendix data. Valid = α &gt; 0 and 0 ≤ λ &lt; 1. Source: <font name='DVM' size='7'>output/demand/results_table.csv</font>."))
    d1 = DG[(DG.nest == "genre") & (~DG.month_fe) & (DG.instruments == "sale interactions (3)") & (DG.model == "logit")].iloc[0]
    d2 = DG[(DG.nest == "genre") & (DG.step == "drop sale_share control") & (DG.model == "logit")].iloc[0]
    rf_td = RF[(RF.nest == "genre") & (~RF.month_fe) & (RF.instrument == "z_sale_x_typdepth")].set_index("dependent")
    story.append(para(
        "<b>The instrumental-variable designs fail.</b> Only %d of the %d IV specifications satisfy α &gt; 0 and 0 ≤ λ &lt; 1, and in "
        "each of those α is small and statistically insignificant; every nested logit without month fixed effects has λ &lt; 0, and "
        "the over-identification test rejects everywhere. Changing one thing at a time shows why. With the sale-interaction "
        "instruments alone, α has the wrong sign (%s): games that usually discount deeply cut their price in sale months (reduced "
        "form %s, t = %s) yet gain <i>fewer</i> reviews than other games (%s, t = %s), consistent with saturation among frequent "
        "discounters, which violates the exclusion restriction. A large α (%s, first-stage F = %s) appears only when the sale "
        "calendar itself is used as the instrument, which compares sale months with other months and is exposed to holiday demand. "
        "The rival-characteristic instruments are weak within game."
        % (len(valid_specs), int((RT.estimator != "ols").sum()), f(d1.alpha, 3), f(rf_td.loc["price_avg", "coef"], 2), f(rf_td.loc["price_avg", "t"], 1),
           f(rf_td.loc["y", "coef"], 2), f(rf_td.loc["y", "t"], 1), f(d2.alpha, 3), n(d2.F_price))))
    story.append(para(
        "<b>Headline: price coefficient from publisher-timed discounts.</b> We therefore lead with the event study and estimate α "
        "quasi-experimentally. For each month, games that start a clean publisher-timed discount (no discount in the previous three "
        "months) are compared with games not discounted over the same five months, with game×stack and month×stack fixed effects; α "
        "is the review response divided by the price response (2SLS with the event-month and next-month indicators as instruments). "
        "We use a plain logit (λ = 0) because no nested logit was valid."))
    story.append(table([
        ["Source of α", "α (SE)", "Events / F", "Pre-trend p", "Median elasticity"],
        ["Event study, all months (headline)", "%s (%s)" % (f(a_all["alpha"], 3), f(a_all["se"], 3)), "%s / %s" % (n(a_all["n_treated"]), f(a_all["first_stage_F"], 0)),
         f(HA["robustness_all_months"]["pretrend_reviews"]["p"], 2), f(head["median_elasticity_actual"], 2)],
        ["Event study, sale-free months only", "%s (%s)" % (f(a_sf["alpha"], 3), f(a_sf["se"], 3)), "%s / %s" % (n(a_sf["n_treated"]), f(a_sf["first_stage_F"], 0)),
         f(HA["baseline_sale_free_months"]["pretrend_reviews"]["p"], 2), f(OP["D_salefree"]["median_elasticity_actual"], 2)],
        ["(A) Logit, sale calendar as instrument", "%s (%s)" % (f(rngA["alpha"], 3), f(rngA["se"], 3)), "— / %s" % n(rngA["first_stage_F"]), "—",
         f(OP["A_sale_calendar"]["median_elasticity_actual"], 2)],
        ["(B) Logit with month fixed effects", "%s (%s)" % (f(rngB["alpha"], 4), f(rngB["se"], 4)), "— / %s" % n(rngB["first_stage_F"]), "—",
         f(OP["B_month_fe"]["median_elasticity_actual"], 2)],
    ], widths=[2.35 * inch, 1.05 * inch, 1.0 * inch, 0.85 * inch, 1.2 * inch]))
    story.append(tcap("Price coefficient α (per US dollar) from the event study and the range from the IV logits. Sources: "
                      "<font name='DVM' size='7'>output/demand/event_alpha/headline.json</font>, "
                      "<font name='DVM' size='7'>output/optimal_v2/summary.json</font>."))
    story += [figure(os.path.join(O, "demand", "event_alpha", "figures", "fig_alpha_event_study.png"),
                     "Monthly event study of publisher-timed discounts (sale-free months, 95%% intervals). Read: in the month a discount "
                     "starts the average price falls and log reviews rise relative to control games, with no significant difference beforehand; α is "
                     "the ratio of the two jumps. The headline estimate pools all months (%s events) and gives α = %s."
                     % (n(a_all["n_treated"]), f(a_all["alpha"], 3)), width=W * 0.9)]
    story.append(para(
        "The headline α = %s implies that a $1 price cut raises monthly reviews by about %s. It lies between the descriptive "
        "within-game review response (%s) and the sale-calendar estimate (%s). The sale-free version, which we specified first, keeps "
        "only %s events and cannot be distinguished from zero; its point estimate (%s) is consistent with the headline. Cross-check: "
        "a full month at 50%% off the median list price of $%s implies a %s rise in reviews under the headline α, compared with %s in "
        "the raw within-game data."
        % (f(a_all["alpha"], 3), pct(100 * (np.exp(a_all["alpha"]) - 1), 0), f(np.log(1 + CC["review_response"]["implied_pct_50off_full_month"] / 100) / (0.5 * CC["median_list_price"]), 3),
           f(rngA["alpha"], 3), n(a_sf["n_treated"]), f(a_sf["alpha"], 3), f(CC["median_list_price"], 2),
           pct(100 * (np.exp(a_all["alpha"] * 0.5 * CC["median_list_price"]) - 1)), pct(CC["review_response"]["implied_pct_50off_full_month"]))))

    # 7 elasticities and optimal discount
    story += [para("6. Elasticities and the revenue-maximizing discount", "h1"), para(
        "Marginal cost is close to zero and Valve takes a fixed share, so the publisher maximizes revenue, p·s<sub>j</sub>(p)·M. "
        "We solve for the revenue-maximizing price p* for every game-month with the full logit share formula, holding other games' "
        "prices fixed. With one price coefficient and tiny market shares, p* ≈ 1/α = $%s for every game, so the optimal "
        "<i>discount</i>, 1 − p*/list price, rises with the list price. At observed prices the median own-price elasticity is %s and "
        "%s of game-months are on the elastic side (|e| &gt; 1)."
        % (f(head["one_over_alpha"], 2), f(head["median_elasticity_actual"], 2),
           share(float((pd.read_parquet(os.path.join(O, "optimal_v2", "optimal_by_game_month.parquet"), columns=["alpha_option", "elasticity_actual"])
                        .query("alpha_option == 'headline'").elasticity_actual < -1).mean()))))]
    tr = [["List price", "Games", "Median list", "Optimal discount", "Actual depth (sale months)", "Share over-discounting", "Median game's revenue gain"]]
    for g in ["<$10", "$10-20", "$20-30", "$30+"]:
        r = tier.loc[g]
        tr.append([g.replace("-", "–"), n(r.n_games), "$" + f(r.median_list_price, 2), share(r.median_opt_discount), share(r.median_actual_depth_sale_months),
                   share(r.share_over_discount), pct(r.median_game_gain_pct)])
    tr.append(["All games", n(OP["n_games"]), "$" + f(head["median_list_price"], 2), share(head["median_opt_discount_constrained"]),
               share(head["median_actual_depth_sale_months"]), share(head["share_games_over_discount"]), pct(head["revenue_gain_pct_median_game"])])
    story.append(table(tr, widths=[0.8 * inch, 0.55 * inch, 0.75 * inch, 0.95 * inch, 1.15 * inch, 1.05 * inch, 1.15 * inch]))
    story.append(tcap("Revenue-maximizing versus actual discounts by list-price tier, headline α. The optimal discount is capped at "
                      "zero (no list-price increases). Gains for the $20+ tiers rely on extrapolating the model to price cuts much "
                      "larger than those used to estimate α. Source: <font name='DVM' size='7'>output/optimal_v2/summary_by_nest.csv</font>."))
    story += [figure(os.path.join(O, "optimal_v2", "figures", "fig_optimal_vs_actual_discount.png"),
                     "Revenue-maximizing discount implied by the headline model (line) and the actual depth of each game's discounts in "
                     "sale months (dots; connected points are medians by price band). Read: below about $%s the model says not to "
                     "discount, yet these games discount by %s; above about $20 the model calls for deeper discounts than publishers use."
                     % (f(head["one_over_alpha"], 0), share(tier.loc["<$10", "median_actual_depth_sale_months"])), width=W * 0.9)]
    story.append(para(
        "Overall, %s of games discount more deeply than the model's optimum. The pattern is driven by price: %s of games listed "
        "under $10 over-discount (the model says their price is already below p*), against %s of games listed at $30 or more. "
        "For the median game, moving to the optimum would raise revenue by %s (%s with α one standard error lower, %s one higher). "
        "Across genres (user-tag nests) the median gain ranges from %s (%s) to %s (%s)."
        % (share(head["share_games_over_discount"]), share(tier.loc["<$10", "share_over_discount"]), share(tier.loc["$30+", "share_over_discount"]),
           pct(head["revenue_gain_pct_median_game"]), pct(OP["headline_minus_1se"]["revenue_gain_pct_median_game"]), pct(OP["headline_plus_1se"]["revenue_gain_pct_median_game"]),
           pct(nestt.median_game_gain_pct.min()), nestt.median_game_gain_pct.idxmin(), pct(nestt.median_game_gain_pct.max()), nestt.median_game_gain_pct.idxmax())))
    story.append(figure(os.path.join(O, "optimal_v2", "figures", "fig_revenue_gain_by_tier_and_nest.png"),
                        "Median game's revenue gain from moving to the revenue-maximizing price, by list-price tier (left) and user-tag "
                        "genre (right); headline α, static model. Read: the median Casual game would gain %s; the large gains for "
                        "$20+ games rest on extrapolation and are upper bounds." % pct(nestt.loc["Casual", "median_game_gain_pct"])))
    story.append(para(
        "<b>Guardrail.</b> This is a static model. α is identified from temporary discounts, which pull purchases forward and reach "
        "buyers who waited for a sale. A permanent price change would raise demand by less, so p* is biased down and the optimal "
        "discounts and revenue gains above are biased up: read them as upper bounds. Within a publisher's catalogue, cross-price "
        "elasticities in the logit are at most %s, so cannibalization does not change the optimum." % f(OP["multiproduct"]["max_cross_elasticity"], 3)))

    # 8 prediction
    if PR:
        m = PR["models"]
        story += [para("7. Predicting the lift", "h1"), para(
            "Can a publisher predict how much a discount will lift players? For %s clean discount events we compute the first-week "
            "lift relative to undiscounted games on the same days and predict it from depth, sale context, genre, age, review score, "
            "the 30 most common tags, list price and pre-period players. Training on events before Summer 2020 (%s) and testing on the "
            "Summer 2020 sale (%s), gradient boosting reaches an out-of-sample R² of %s (LASSO %s; depth alone %s). The most useful "
            "predictors are the pre-period player level (smaller games gain more), age, review score and depth. Most of the variation in "
            "lift is idiosyncratic: a publisher cannot count on a particular discount producing a large lift."
            % (n(PR["n_events"]), n(PR["n_train"]), n(PR["n_test"]), f(m["gradient_boosting"]["r2_oos"], 2), f(m["lasso"]["r2_oos"], 2),
               f(m["depth_only_ols"]["r2_oos"], 2))),
                  figure(os.path.join(O, "prediction", "figures", "fig_predicted_vs_actual.png"),
                         "Predicted versus actual first-week lift for discounts in the Summer 2020 sale (test set). The dashed line is "
                         "perfect prediction. Read: predictions are compressed toward the average and miss most of the large lifts.")]
    sec = 8 if PR else 7

    # 9 threats
    story += [para("%d. Threats to validity" % sec, "h1")]
    story.append(table([
        ["Threat", "What we did", "What remains"],
        ["Endogenous discount timing", "Event studies against same-day controls; platform-sale timing is set by Valve; pre-trend tests.",
         "Pre-trends are small but statistically non-zero; publisher-timed events may coincide with updates or marketing."],
        ["Price endogeneity in demand", "IV with sale-timing interactions and rival characteristics; diagnosed one change at a time; "
         "α taken from the event study.", "No IV design passed; the headline α rests on the event-study comparison."],
        ["Holiday and seasonal demand", "December dummy; month fixed effects in spec (e); sale share as a control.",
         "With month FE little price variation is left (α ≈ %s)." % f(rngB["alpha"], 3)],
        ["Quantity proxies", "Players (daily stock) and reviews (monthly flow); game FE absorb review-to-sale ratios.",
         "Review propensity may change during sales; players overstate persistence of purchases."],
        ["COVID-19", "Spec (g) ends in February 2020; month FE in the event studies.",
         "Events starting March–June 2020 are %s of the headline α sample." % share(sum(x["treated"] for x in HA["robustness_all_months"]["stacks"]
                                                                                    if "2020-03" <= x["event_month"] <= "2020-06") / a_all["n_treated"])],
        ["Sample", "%s paid games with complete prices and player data; DLC, mods and late releases dropped." % n(n_games),
         "The Mendeley sample favours popular games; %s games were later delisted." % n(BR["delisted_n"])],
        ["Dynamics", "Discussed; the static optimum is reported as an upper bound.", "Waiting and pull-forward are not modelled."],
    ], widths=[1.35 * inch, 2.65 * inch, 2.7 * inch]))
    story.append(tcap("Threats to validity."))

    # 10 recommendations
    story += [para("%d. Recommendations" % (sec + 1), "h1"), para("<b>For a publisher:</b>"), bullets([
        "Discounts reliably bring players back: expect a first-week lift of roughly %s for a publisher-timed discount and %s inside a "
        "platform sale. The measured lift per event is larger for discounts timed outside platform sales." % (pct(es_u["week1"]["pct"]), pct(es_p["week1"]["pct"])),
        "Match depth to price. For games listed under about $%s the model finds no revenue gain from discounting; for $20+ games "
        "deeper discounts than the usual %s pay off on our estimates (upper bounds)." % (f(head["one_over_alpha"], 0), share(head["median_actual_depth_sale_months"])),
        "Do not rely on predicting a discount's lift: observable characteristics explain little of it%s; test depths and learn from "
        "your own catalogue." % (" (out-of-sample R² %s)" % f(m["gradient_boosting"]["r2_oos"], 2) if PR else ""),
    ]), para("<b>For Valve:</b>"), bullets([
        "The %s-week cool-down visibly binds: many publishers restart a discount on the first day the rule allows, while %s of "
        "follow-up discounts start sooner through other promotions. Since publisher-timed discounts show the larger lift per event, "
        "a shorter cool-down is worth testing; Valve's own later move to 28 days is a natural experiment for this question."
        % (n(BR["settings"]["COOLDOWN_DAYS"] / 7), share(BR["cooldown_gap_evidence"]["next_custom"]["share_lt_42"])),
    ])]

    # appendix
    story += [PageBreak(), para("Appendix", "h1"), para("A. Decisions log", "h2"),
              para("Reproduced from <font name='DVM' size='7'>DECISIONS.md</font>: every judgment call, the alternatives and the reasons.", "small")]
    story += markdown_flow(os.path.join(ROOT, "DECISIONS.md"))
    story += [PageBreak(), para("B. Data dictionary", "h2")]
    story += markdown_flow(os.path.join(P, "data_dictionary.md"))

    def on_page(c, doc):
        c.saveState()
        c.setFont("DV", 7.5)
        c.setFillColor(colors.HexColor("#888888"))
        c.drawString(0.9 * inch, 0.55 * inch, "Do Steam Discounts Pay Off? · MGT 634")
        c.drawRightString(letter[0] - 0.9 * inch, 0.55 * inch, str(doc.page))
        c.restoreState()

    marks = {}

    class Doc(SimpleDocTemplate):
        def afterFlowable(self, fl):
            if isinstance(fl, Paragraph) and fl.getPlainText() == "Appendix" and "appendix" not in marks:
                marks["appendix"] = self.page

    doc = Doc(path, pagesize=letter, leftMargin=0.9 * inch, rightMargin=0.9 * inch, topMargin=0.85 * inch,
                            bottomMargin=0.85 * inch, title="Do Steam Discounts Pay Off?", author="MGT 634 team")
    # plain-text sidecar (collected before build, which consumes the story list) of every paragraph and table cell, for spot-checking numbers against output/
    txt = []

    def walk(fl):
        for o in fl:
            if isinstance(o, Paragraph):
                txt.append(o.getPlainText())
            elif isinstance(o, Table):
                for row in o._cellvalues:
                    txt.append(" | ".join(c.getPlainText() if isinstance(c, Paragraph) else str(c) for c in row))
            elif isinstance(o, ListFlowable):
                txt.extend("• " + t for t in getattr(o, "_plain", []))
            elif isinstance(o, KeepTogether):
                walk(getattr(o, "_content", []))
            elif isinstance(o, ListItem):
                walk(getattr(o, "_flowables", []))
    walk(story)
    side = os.path.splitext(path)[0] + "_text.txt"
    open(side, "w", encoding="utf-8").write("\n\n".join(txt))
    print("text:", side)
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print("pages:", doc.page, "| main body pages:", marks.get("appendix", doc.page + 1) - 1)


def next_path():
    os.makedirs(os.path.join(ROOT, "report"), exist_ok=True)
    p = os.path.join(ROOT, "report", "final_report.pdf")
    k = 2
    while os.path.exists(p):
        p = os.path.join(ROOT, "report", "final_report_v%d.pdf" % k)
        k += 1
    return p


if __name__ == "__main__":
    out = next_path()
    build(out)
    print("wrote", out)
