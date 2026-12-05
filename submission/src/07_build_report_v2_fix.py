"""Report v7 (Iteration 2 draft; NEXT_STEPS_RUNBOOK.md S5): a copy of 07_build_report.py (Iteration 1, v6) extended with
the Iteration 2 headline sections (weekly rank, payoff bounds, price response, cool-down change and fatigue, nested logit,
how the answer changed), following CHECKPOINTS G, H and I. Iteration 1's analyses are kept and labelled as such.
IsThereAnyDeal (isthereanydeal.com) is credited wherever its prices are used.

Original docstring of 07_build_report.py:
Phase 7: build the final report PDF with reportlab (runbook section 8).

Every number in the text and tables is read from output/ (and DECISIONS.md for the appendix) at build time.
Figure 1 (the sale calendar) is drawn here from output/panels_v2; all other figures come from the phase outputs.
Never overwrites: writes report/final_report.pdf, or final_report_v2.pdf, _v3, ... if earlier versions exist.

Usage: uv run python -I 07_build_report_v2.py   (writes the next free report/final_report_vN.pdf, i.e. v7)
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
    return f"{d.day} {d:%B %Y}"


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




# ---------------------------------------------------------------- Iteration 2 inputs (every number read from output/)
IT = os.path.join(O, "itad")
RR = pd.read_csv(os.path.join(IT, "event_studies", "revenue_rank_summary.csv"))
RRW = pd.read_csv(os.path.join(IT, "event_studies_refwindow", "rank_refwindow_summary.csv"))
PSUM = pd.read_csv(os.path.join(IT, "event_studies", "payoff_summary.csv"))
PCOEF = pd.read_csv(os.path.join(IT, "event_studies", "coefs_payoff.csv"))
PPT = pd.read_csv(os.path.join(IT, "event_studies", "payoff_pretrend_adjusted.csv"))
AT = pd.read_csv(os.path.join(IT, "event_studies", "alpha_by_tier.csv"))
X6S = J("itad", "event_studies", "summary.json")
VAL = J("itad", "validation", "validation.json")
IDC = J("itad", "id_map_coverage.json")
WIN_IT = pd.read_csv(os.path.join(IT, "panels", "sale_windows_itad.csv"))
CD = J("itad", "cooldown", "summary.json")
CDD = pd.read_csv(os.path.join(IT, "cooldown", "did_summary.csv"))
CF = pd.read_csv(os.path.join(O, "nested_logit", "summary_v2", "counterfactuals.csv"))
NLI = pd.read_csv(os.path.join(O, "nested_logit", "summary_v2", "implications.csv"))
N1T = pd.read_csv(os.path.join(O, "nested_logit", "n1", "results_table.csv"))
N2T = pd.read_csv(os.path.join(O, "nested_logit", "n2", "results.csv"))
N3T = pd.read_csv(os.path.join(O, "nested_logit", "n3", "results.csv"))
NLV = J("nested_logit", "summary_v2", "summary.json")
NLP = J("nested_logit", "panel_checks.json")
ESV = {r: J("event_study_v2", r, "summary.json") for r in ("ref_m7_m2", "match_level_slope", "ref_and_match")}
SAT = pd.read_csv(os.path.join(O, "saturation_v2", "saturation_results.csv"))
RT6 = pd.read_csv(os.path.join(O, "rule_timed", "rule_timed_summary.csv"))
ITAD = "IsThereAnyDeal (isthereanydeal.com)"


def pp(x, d=1, sign=True):
    """share points as percentage points"""
    return (("%+.*f pp" if sign else "%.*f pp") % (d, 100 * x)).replace("-", "\u2212")


def rr(design, spec="pooled", y="top100"):
    return RR[(RR.design == design) & (RR.spec == spec) & (RR.outcome == y)].iloc[0]


def np_row(spec, y, base):
    return PPT[(PPT.spec == spec) & (PPT.outcome == y) & (PPT.baseline == base)].iloc[0]


def at(subset, spec, variant="all_event_months"):
    return AT[(AT.variant == variant) & (AT.subset == subset) & (AT.spec == spec)].iloc[0]


def cf(spec_prefix, move):
    return CF[(CF.step == "plain logit") & CF.spec.str.startswith(spec_prefix) & (CF.move == move)].iloc[0]


def ci(lo, hi, d=2):
    return "[%s, %s]" % (f(lo, d), f(hi, d))


def iter2_sections(sec0):
    """Sections 4-9 of v7: the Iteration 2 headline structure (NEXT_STEPS_RUNBOOK.md S5; CHECKPOINTS G, H, I)."""
    st, s = [], sec0
    pu, pl = rr("publisher"), rr("platform")
    # ---------------- 4 weekly rank
    st += [para("%d. Do discounts sell? Weekly top-seller rank, 2019–2026" % s, "h1"), para(
        "Iteration 1 had no sales measure: players are a stock of active owners and reviews a proxy. Steam's weekly Top Sellers "
        "chart ranks games by revenue. For the %s games that reach the top 100 at least four times between 2019 and 2026 we stack one "
        "comparison per event week (weeks −4 to +6), with controls from the same universe that are not discounted in any of the 11 "
        "weeks, game×stack and week×stack fixed effects, and standard errors clustered by game. Prices are daily Steam prices from %s."
        % (n(X6S["A_universe_games"]), ITAD))]
    rows = [["Chance of a top-100 week", "Weeks 0–1", "Weeks 2–6", "Baseline (week −1)", "Events", "Pre-trend p"]]
    for lab, r in (("Publisher-timed discount", pu), ("Platform sale (discounted vs not)", pl)):
        rows.append([lab, "%s (SE %s)" % (pp(r.avg_wk0_1), f(100 * r.se_wk0_1, 1)), pp(r.avg_wk2_6), share(r.treated_mean_wk_minus1, 1),
                     n(r.n_treated), pv(r.pretrend_p)])
    for spec, lab in (("period_2019-20", "  2019–20"), ("period_2021-Mar2022", "  2021 – Mar 2022"), ("period_Apr2022+", "  Apr 2022 onward"),
                      ("mendeley_only", "  Mendeley games only")):
        r = rr("publisher", spec)
        rows.append(["Publisher-timed," + lab, pp(r.avg_wk0_1), pp(r.avg_wk2_6), share(r.treated_mean_wk_minus1, 1), n(r.n_treated), pv(r.pretrend_p)])
    st.append(table(rows, widths=[2.05 * inch, 1.1 * inch, 0.8 * inch, 1.0 * inch, 0.65 * inch, 0.9 * inch]))
    st.append(tcap("Weekly revenue-rank event study, effects in percentage points of the chance of being in the top 100. Sources: "
                   "<font name='DVM' size='7'>output/itad/event_studies/revenue_rank_summary.csv</font>; prices: %s." % ITAD))
    st.append(figure(os.path.join(IT, "event_studies", "figures", "fig_revenue_rank.png"),
                     "Chance of a top-100 week for discounted games relative to controls, by weeks since the discount started (95%% "
                     "intervals). Read: a publisher-timed discount raises the chance of a top-100 week by about %s in its first two "
                     "weeks, and the effect stays positive afterwards: no slump below the controls." % pp(pu.avg_wk0_1, 0, False), width=W * 0.9))
    w = RRW[(RRW.design == "publisher") & (RRW.spec == "pooled") & (RRW.outcome == "top100")].iloc[0]
    r6 = RT6[(RT6.spec == "pooled") & (RT6.outcome == "top100")].iloc[0]
    st.append(para(
        "Discounts sell: a publisher-timed discount raises the chance of a top-100 week by %s from a baseline of %s, and a platform "
        "sale by %s. There is <b>no pull-forward in rank terms</b>: in weeks 2–6 the effect is still %s, not negative. The lift has "
        "shrunk over time (%s in 2019–20, %s since April 2022), but so has the baseline. Two checks address timing. Measured against "
        "weeks −4 to −2 instead of week −1, the effect is %s (week −1 dips by only %s). Discounts that restart exactly when Valve's "
        "cool-down allows, so that the rule rather than a demand shock sets their timing, still raise the chance by %s (%s events, "
        "pre-trend %s), against %s for freely timed discounts (gap ≥ 60 days): the publisher-timed effect is not an artefact of "
        "publishers timing discounts to demand."
        % (pp(pu.avg_wk0_1), share(pu.treated_mean_wk_minus1, 1), pp(pl.avg_wk0_1), pp(pu.avg_wk2_6), pp(rr("publisher", "period_2019-20").avg_wk0_1),
           pp(rr("publisher", "period_Apr2022+").avg_wk0_1), pp(w.refwin_avg_wk0_1), pp(abs(w.week_minus1_vs_ref), 1, False), pp(r6.rule_wk0_1),
           n(r6.n_events_rule), pv(r6.rule_pretrend_p), pp(r6.free_wk0_1))))
    s += 1
    # ---------------- 5 payoff
    up, lo_ = PSUM[(PSUM.spec == "pooled") & (PSUM.outcome == "R_upper")].iloc[0], PSUM[(PSUM.spec == "pooled") & (PSUM.outcome == "R_lower")].iloc[0]
    qc = PCOEF[(PCOEF.spec == "pooled") & (PCOEF.outcome == "q_reviews")].set_index("k").beta
    pc = PCOEF[(PCOEF.spec == "pooled") & (PCOEF.outcome == "price_avg")].set_index("k").beta
    st += [para("%d. Do discounts pay off? Net payoff to month +3" % s, "h1"), para(
        "A lift is not a payoff if buyers simply move their purchase into the sale or the price stays low afterwards. For %s "
        "publisher-timed discounts (no discount in the three months before), we compare the game's monthly revenue with controls not "
        "discounted over the same seven months and sum the effect over the discount month and the three months after, in months of "
        "baseline revenue: NP = Σ<sub>k=0..3</sub>(e<super>β<sub>k</sub></super> − 1). Steam does not report revenue, so we bound it: "
        "reviews × the average price paid in the month (upper) and reviews × the deepest discount price (lower). Reviews rise %s in the "
        "discount month and are still %s three months later; the average price is still $%s below controls at month +3."
        % (n(up.n_treated), pct(100 * (np.exp(qc.loc[0]) - 1)), pct(100 * (np.exp(qc.loc[3]) - 1)), f(-pc.loc[3], 2)))]
    rows = [["Net payoff, months of baseline revenue [95% CI]", "vs month −1", "vs months −3, −2 (pre-dip)", "vs months −3 to −1"]]
    for y, lab in (("R_upper", "Upper (price paid)"), ("R_lower", "Lower (deepest price)")):
        cells = [lab]
        for b in ("ref_m1", "pre_dip_m3_m2", "all_pre_m3_m1"):
            r = np_row("pooled", y, b)
            cells.append("%s %s" % (f(r.net_payoff, 2), ci(r.np_ci_lo, r.np_ci_hi)))
        rows.append(cells)
    for spec, lab in (("mendeley_only", "Mendeley games"), ("period_Apr2022+", "Apr 2022 onward")):
        rows.append(["%s, upper / lower" % lab] + ["%s / %s" % (f(np_row(spec, "R_upper", b).net_payoff, 2), f(np_row(spec, "R_lower", b).net_payoff, 2))
                                                    for b in ("ref_m1", "pre_dip_m3_m2", "all_pre_m3_m1")])
    st.append(table(rows, widths=[2.2 * inch, 1.45 * inch, 1.6 * inch, 1.45 * inch]))
    st.append(tcap("Net payoff of publisher-timed discounts under three baselines; 500-draw game-clustered bootstrap. Log-OLS on games "
                   "with reviews in all seven months (PPML was not available). Sources: "
                   "<font name='DVM' size='7'>output/itad/event_studies/payoff_pretrend_adjusted.csv</font>, "
                   "<font name='DVM' size='7'>payoff_summary.csv</font>; prices: %s." % ITAD))
    st.append(figure(os.path.join(IT, "event_studies", "figures", "fig_payoff.png"),
                     "Monthly reviews, the upper revenue proxy and the average price of discounted games relative to controls (95%% "
                     "intervals; month −1 = 0). Read: reviews were already falling before the discount (%s at month −3 relative to "
                     "month −1), so measuring against month −1 overstates the payoff." % pct(100 * (np.exp(qc.loc[-3]) - 1)), width=W))
    pd_up, pd_lo = np_row("pooled", "R_upper", "pre_dip_m3_m2"), np_row("pooled", "R_lower", "pre_dip_m3_m2")
    st.append(para(
        "<b>The answer depends on what buyers actually paid.</b> Valued at the average price paid, a discount returns %s months of "
        "baseline revenue; valued at the deepest price, it loses %s. Publishers discount after a dip in reviews, so month −1 is a low "
        "baseline; against the pre-dip level the bounds are %s and %s. The upper bound stays positive and the lower bound negative in "
        "every period and for the Mendeley games alone. Which bound is closer depends on how many buyers pay the discount price, which "
        "our data cannot see."
        % (f(up.net_payoff_baseline_months, 2), f(-lo_.net_payoff_baseline_months, 2), f(pd_up.net_payoff, 2), f(pd_lo.net_payoff, 2))))
    s += 1
    # ---------------- 6 price response
    ad, al_ = at("pooled", "dollar"), at("pooled", "log")
    i1w = at("mendeley_iter1_window_2019-08_2020-06", "dollar")
    tiers = [("tier_lt10", "Under $10"), ("tier_10to20", "$10–20"), ("tier_ge20", "$20 and over")]
    c10d, c10l, cm10d = cf("X6 alpha (dollar)", 10), cf("X6 elasticity", 10), cf("X6 alpha (dollar)", -10)
    st += [para("%d. How strongly do buyers respond to price?" % s, "h1"), para(
        "We re-estimate Iteration 1's price coefficient with the same design (a monthly event study of publisher-timed discounts; α "
        "is the review response divided by the price response) on 2019–2026. On Iteration 1's own games and months the ITAD prices "
        "give α = %s per dollar against Iteration 1's %s, so the result replicates. On all %s events, α = %s (SE %s, first-stage F = %s). "
        "The same design with log price gives an elasticity of %s (SE %s)."
        % (f(i1w.alpha, 3), f(HA["robustness_all_months"]["alpha"]["alpha"], 3), n(ad.n_events), f(ad.alpha, 3), f(ad.se, 3),
           n(ad.first_stage_F), f(al_.elasticity, 2), f(al_.se, 2)))]
    rows = [["", "α per dollar (SE)", "Elasticity, log price (SE)", "Events"]]
    rows.append(["All games", "%s (%s)" % (f(ad.alpha, 3), f(ad.se, 3)), "%s (%s)" % (f(al_.elasticity, 2), f(al_.se, 2)), n(ad.n_events)])
    for sub, lab in tiers:
        a, l = at(sub, "dollar"), at(sub, "log")
        rows.append([lab, "%s (%s)" % (f(a.alpha, 3), f(a.se, 3)), "%s (%s)" % (f(l.elasticity, 2), f(l.se, 2)), n(a.n_events)])
    rows.append(["Iteration 1 (2019–20, Mendeley games)", "%s (%s)" % (f(HA["robustness_all_months"]["alpha"]["alpha"], 3), f(HA["robustness_all_months"]["alpha"]["se"], 3)),
                 "—", n(HA["robustness_all_months"]["alpha"]["n_treated"])])
    st.append(table(rows, widths=[2.4 * inch, 1.45 * inch, 1.7 * inch, 0.8 * inch]))
    st.append(tcap("Price response from the monthly event study, all event months. Sources: "
                   "<font name='DVM' size='7'>output/itad/event_studies/alpha_by_tier.csv</font>, "
                   "<font name='DVM' size='7'>output/demand/event_alpha/headline.json</font>; prices: %s." % ITAD))
    st.append(para(
        "<b>Lead with the elasticity.</b> The dollar α falls fourfold from cheap to expensive games (%s to %s), but the elasticity is "
        "about −3 to −4 in every tier. A single dollar α, as in Iteration 1, forces the same optimal price (1/α ≈ $%s) on every game and "
        "made cheap games look over-discounted; with a constant elasticity that finding disappears. <b>Within the observed range</b>, "
        "deepening a discount by 10 points raises the discount month's revenue by %s (constant elasticity) or %s (dollar logit), and "
        "cutting it by 10 points lowers it by %s (dollar logit); %s of events stay inside the observed range of price changes for these moves. "
        "These are month-of-discount effects that include buyers shifting purchases into the sale; Section %d is the net check."
        % (f(at("tier_lt10", "dollar").alpha, 2), f(at("tier_ge20", "dollar").alpha, 2), f(1 / ad.alpha, 2), pct(100 * c10l.rev_alone_median, 1),
           pct(100 * c10d.rev_alone_median, 1), pct(-100 * cm10d.rev_alone_median, 1, sign=False), share(c10d.share_inside_support), s - 1)))
    s += 1
    # ---------------- 7 cool-down
    fsm = CD["first_stage"]["gap_mode_20_50_by_halfyear"]
    g = CD["groups"]
    dd = CDD[CDD["sample"] == "all"].set_index("outcome")
    pdl = CD["per_discount_lift_reviews"]["did"]["tp"]
    sat = SAT.set_index(["outcome", "spec"])
    t_all = sat.loc[("top100_lift_wk0_1", "all_events")]
    clean = sat.loc[("review_lift_month0", "pre3_clean (added after results)")]
    st += [para("%d. Valve's cool-down change and discount fatigue" % s, "h1"), para(
        "On 28 March 2022 Valve shortened the minimum gap between a publisher's discounts from six weeks to 28 days. The rule binds: "
        "the most common gap between publisher discounts is %d days in every half-year from 2019 to 2021 and %d days in 2022, and gaps "
        "under 27 days disappear. From about %s the most common short gap becomes 30 days (35 days on Steam's weekly grid). We "
        "compare %s games that repeatedly restarted on the first day the old rule allowed (constrained) with %s other regular "
        "discounters, a year before and after the change."
        % (fsm["2019H1"], fsm["2022H1"], CD["first_stage"]["first_month_30_beats_28_for_3_months"], n(g["constrained"]), n(g["unconstrained"]))),
        figure(os.path.join(IT, "cooldown", "figures", "fig_cooldown_gaps.png"),
               "Days between a game's publisher-timed discounts, by period. Read: the spike moves from 42 days to 28 days in April 2022 "
               "and later to 30 days; prices: %s." % ITAD, width=W * 0.95)]
    st.append(para(
        "The constrained games moved to the new limit, but <b>discount frequency rose as much for all games</b>: the "
        "difference-in-differences in discount days per month is %s (SE %s) and in new publisher discounts %s (SE %s). Their reviews "
        "and revenue proxy rose modestly (%s and %s log points, p = %s and %s), drifting up through the year rather than jumping at "
        "the change, so other causes cannot be ruled out. Each of their discounts lifted reviews about %s less than before, relative "
        "to other games (SE %s): a sign of <b>discount fatigue</b>."
        % (f(dd.loc["discount_days", "did"], 2), f(dd.loc["discount_days", "se"], 2), f(dd.loc["starts_custom", "did"], 3),
           f(dd.loc["starts_custom", "se"], 3), f(dd.loc["ln1p_q", "did"], 3), f(dd.loc["ln1p_R_upper", "did"], 3),
           f(dd.loc["ln1p_q", "p"], 3), f(dd.loc["ln1p_R_upper", "p"], 3), share(-pdl["coef"]), share(pdl["se"], 1))))
    st.append(para(
        "We test fatigue directly on %s discount events (game and calendar-month fixed effects). <b>Depth and recency matter, frequency "
        "does not.</b> Each 10 points of depth in the previous discount lowers the next discount's top-100 lift by %s (mean lift %s), "
        "and a longer gap since the previous discount raises it (%s per log-day, about %s from a 30- to a 60-day gap). The number of "
        "discounts in the previous 180 days looks harmful in the monthly review data, but that comes from earlier discounts inflating "
        "the baseline: for events with no discount in the three months before, it has no effect (%s, SE %s) while previous depth "
        "still lowers the lift (%s per 10 points). This check was added after seeing the results."
        % (n(json.load(open(os.path.join(O, "saturation_v2", "events_summary.json")))["clean_events_with_history"]),
           pp(-10 * t_all.b_prev_depth, 1, False), pp(t_all.mean_outcome, 1, False), pp(t_all.b_log_days_since_prev),
           pp(t_all.b_log_days_since_prev * np.log(61 / 31), 0), f(clean.b_n_prev91_180, 3), f(clean.se_n_prev91_180, 3),
           pct(100 * 10 * clean.b_prev_depth, 0))))
    s += 1
    # ---------------- 8 nested logit
    n1e = N1T[N1T.spec.str.startswith("e_2sls")].set_index(["run", "spec"])
    n3m = N3T.set_index("variant")
    m = n3m.loc["1_main"]
    st += [para("%d. The nested logit: what we learned" % s, "h1"), para(
        "Iteration 1's nested logit failed every validity check. We tried again with %s paid games over 2019–2026, pre-registering the "
        "specifications and validity rules (α &gt; 0 with a confidence interval excluding zero, 0 ≤ λ &lt; 1, first-stage F ≥ 10). "
        "λ measures how much buyers substitute within a genre: λ near 1 means a discount mostly takes buyers from same-genre rivals."
        % n(NLP["games_wide"]))]
    rows = [["Approach", "Result", "Valid / run"]]
    e_l = N1T[N1T.spec.str.startswith("e_2sls") & N1T.run.isin(["N1.1", "N1.2"])]       # month-FE nested logits, 2019-2026
    rows.append(["N1. Iteration 1's specification, more data",
                 "Without month fixed effects λ &lt; 0 or α &lt; 0, as before. With them: α = %s–%s per $, λ = %s–%s; demand would be "
                 "inelastic, far from the event-study response, and the over-identification test rejects."
                 % (f(e_l.alpha.min(), 3), f(e_l.alpha.max(), 3), f(e_l["lambda"].min(), 2), f(e_l["lambda"].max(), 2)),
                 "%d / %d" % (int(NLV["valid_by_step"]["N1"]), int((N1T.estimator != "ols").sum()))])
    rows.append(["N2. New instruments: the cool-down change, genre entry",
                 "Some runs give an α of the event-study size (%s–%s) but imprecisely; λ is not pinned down."
                 % (f(N2T[(N2T.run == "nest_x_year_fe") & (N2T.price == "dollar")].alpha.min(), 2), f(N2T[(N2T.run == "main") & (N2T.price == "dollar")].alpha.max(), 2)),
                 "0 / %d" % len(N2T)])
    rows.append(["N3. Own vs genre rivals' price cuts around %s discount events" % n(m.n_treated),
                 "Rivals' cuts do not move a game's reviews: λ = %s %s; α = %s %s per $." % (f(m["lambda"], 2), ci(m.lambda_lo, m.lambda_hi), f(m.alpha, 3), ci(m.alpha_lo, m.alpha_hi, 3)),
                 "%d / %d" % (int(NLV["valid_by_step"]["N3"]), len(N3T))])
    st.append(table(rows, widths=[2.2 * inch, 3.75 * inch, 0.75 * inch]))
    st.append(tcap("Nested-logit specifications 2019–2026. Sources: <font name='DVM' size='7'>output/nested_logit/</font> "
                   "(n1/results_table.csv, n2/results.csv, n3/results.csv, summary_v2/); prices: %s." % ITAD))
    st.append(para(
        "The cleanest design, N3, compares a game's response to its own price cuts with its response to price cuts by its genre "
        "rivals. It finds λ close to zero with a tight interval, in every variant (no genre fests, nest × year effects, before and "
        "after the cool-down change, Mendeley games, user-tag nests). A simulation confirms the design recovers λ = 0 exactly. "
        "<b>Discounts do not measurably take buyers from same-genre rivals</b>: the buyers come from outside the genre or from not "
        "buying at all, and Iteration 1's plain logit (λ = 0) is not contradicted. N3's α (%s–%s per $) is below the event-study α "
        "because it measures the discount month against the three-month average before; it serves as a robustness check, not the "
        "headline." % (f(N3T[N3T.price == "dollar"].alpha.min(), 3), f(N3T[N3T.price == "dollar"].alpha.max(), 3))))
    s += 1
    # ---------------- 9 how the answer changed
    esm = ESV["match_level_slope"]["publisher"]
    st += [para("%d. Iteration 1 → Iteration 2: how the answer changed" % s, "h1")]
    rows = [["Question", "Iteration 1 (18 Nov; 2019–20, players and reviews)", "Iteration 2 (2019–2026, sales rank, ITAD prices)"]]
    rows += [
        ["Do discounts raise demand?", "Players +%s in week 1 (publisher-timed), +%s (platform); pre-trends rejected."
         % (f(ES["publisher"]["week1"]["pct"], 1) + "%", f(ES["platform"]["week1"]["pct"], 1) + "%"),
         "Top-100 chance %s (publisher), %s (platform). Players %s with controls matched on the pre-trend slope; the pre-trend no "
         "longer rejects (p = %s)." % (pp(pu.avg_wk0_1), pp(pl.avg_wk0_1), pct(esm["week1"]["pct"], 1), f(esm["pretrend"]["p"], 2))],
        ["Is it pull-forward?", "Not tested.", "No slump in rank afterwards (weeks 2–6 %s)." % pp(pu.avg_wk2_6)],
        ["Do discounts pay off?", "Not measured; a static model said the median game gains %s (upper bound)." % pct(head_gain()),
         "Bounds %s to %s months of revenue against the pre-dip level: depends on what buyers paid." % (f(pd_up.net_payoff, 2), f(pd_lo.net_payoff, 2))],
        ["Price response", "α = %s per $ from 151 events, mostly Nov 2019 and May 2020." % f(HA["robustness_all_months"]["alpha"]["alpha"], 3),
         "α = %s on %s events (%s on Iteration 1's games and months); elasticity %s, stable across price tiers." % (f(ad.alpha, 3), n(ad.n_events), f(i1w.alpha, 3), f(al_.elasticity, 2))],
        ["Cheap games over-discount?", "Yes: optimum ≈ $%s for every game." % f(OP["headline"]["one_over_alpha"], 2),
         "A by-product of the single dollar α; with a constant elasticity it disappears."],
        ["Nested logit", "No valid specification.", "λ ≈ 0: no within-genre business stealing; plain logit stands."],
        ["Cool-down rule", "The 42-day rule binds for many publishers.", "The 2022 change moved them to 28 days but did not raise their frequency relative to others; per-discount lift fell (fatigue)."],
        ["Confounds", "Updates coincide with 6% of discounts; dropping them leaves the lift unchanged (I3).", "Rule-timed discounts still lift sales (%s)." % pp(r6.rule_wk0_1)],
    ]
    st.append(table(rows, widths=[1.35 * inch, 2.45 * inch, 2.9 * inch]))
    st.append(tcap("How the answer changed between iterations. Sources: <font name='DVM' size='7'>ITERATIONS.md</font> and the "
                   "output files cited in Sections 4–8."))
    return st, s + 1


def head_gain():
    return OP["headline"]["revenue_gain_pct_median_game"]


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
              para("MGT 634 Final Project · [team names] · December 2026 · Draft v7 (Iteration 2)", "sub")]
    pu_, pl_ = rr("publisher"), rr("platform")
    pdu, pdl_ = np_row("pooled", "R_upper", "pre_dip_m3_m2"), np_row("pooled", "R_lower", "pre_dip_m3_m2")
    n3_ = N3T.set_index("variant").loc["1_main"]
    story.append(para(
        "<b>Abstract.</b> Publishers on Steam discount constantly and deeply, but does it pay? We combine daily Steam prices for "
        "%s games from 2019 to 2026, from %s, with Steam's weekly top-seller chart and monthly review counts. A publisher-timed "
        "discount raises a game's chance of a top-100 revenue week by %s (from %s), a platform sale by %s, with no slump "
        "afterwards. Whether discounts pay off depends on what buyers actually pay: over the discount month and the next three, the "
        "net payoff is between %s and %s months of normal revenue, measured against the level before the dip in demand that tends to "
        "precede a discount. Buyers respond with an elasticity of %s overall and between −3 and −4 in every price tier, so the Iteration 1 finding that "
        "cheap games over-discount was a by-product of a single dollar price coefficient. A nested logit finds no measurable "
        "business stealing within genres (λ ≈ 0; estimate %s). Valve's 2022 cut of the discount cool-down changed when constrained games "
        "discounted, not how often; their later discounts lifted demand less, and discount fatigue comes from depth and recency, "
        "not frequency."
        % (n(IDC["n_appids"]), ITAD, pp(pu_.avg_wk0_1), share(pu_.treated_mean_wk_minus1, 1), pp(pl_.avg_wk0_1), f(pdl_.net_payoff, 2),
           f(pdu.net_payoff, 2), f(at("pooled", "log").elasticity, 2), f(n3_["lambda"], 2)), "abs"))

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

    vpe = [v for v in VAL["by_convention"] if v["convention"] == VAL["convention_used"]][0]
    story.append(para(
        "<b>Iteration 2 data (2019–2026).</b> (iv) Daily Steam prices from %s for %s games, January 2019 to November 2026: the %s "
        "Mendeley games plus %s games that reach Steam's weekly top 100 (with permission from ITAD; raw data are not redistributed). "
        "On the %s overlapping game-days the ITAD prices agree with the Mendeley prices on %s of days and recover %s of the Mendeley "
        "discount spells; the sale-window rule applied to ITAD prices reproduces the six 2019–20 windows exactly and finds %s windows "
        "over 2019–2026. (v) Steam's weekly Top Sellers chart (top 100 by revenue, US), January 2019 to November 2026. (vi) Review "
        "histograms for the added games, and Steam store details (genres, release dates) for them."
        % (ITAD, n(IDC["n_appids"]), n(IDC["mendeley"]["n"]), n(IDC["topsellers_only"]["n"]), n(vpe["game_days_compared"]),
           share(vpe["price_agree_share"], 1), share(vpe["mendeley_spells_matched_share"], 1), n(len(WIN_IT)))))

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

    it2, sec = iter2_sections(4)
    story += it2
    story.append(para("The next four sections keep Iteration 1's analyses (2019–20, Mendeley prices), which Sections 4–9 extend.", "body"))

    # 5 event study
    story += [para("%d. Iteration 1: how players respond to a discount" % sec, "h1"), para(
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
    esm = ESV["match_level_slope"]["publisher"]
    story.append(para(
        "<b>Iteration 2 robustness.</b> Matching each publisher-timed event's controls on the slope of players over the 14 days "
        "before, as well as the level, gives %s (95%% CI %s to %s) and the pre-trend test no longer rejects (F = %s, p = %s). "
        "Measuring effects against days −7 to −2 instead of day −1 leaves the publisher effect at %s and the platform effect at %s "
        "(pre-trend p = %s)."
        % (pct(esm["week1"]["pct"], 1), pct(esm["week1"]["ci_lo_pct"], 1), pct(esm["week1"]["ci_hi_pct"], 1), f(esm["pretrend"]["F"], 2),
           f(esm["pretrend"]["p"], 2), pct(ESV["ref_m7_m2"]["publisher"]["week1"]["pct"], 1), pct(ESV["ref_m7_m2"]["platform"]["week1"]["pct"], 1),
           f(ESV["ref_m7_m2"]["platform"]["pretrend"]["p"], 3))))
    story.append(tcap("Event-study estimates. Effects are percentage differences in daily players relative to control games; source "
                      "<font name='DVM' size='7'>output/event_study/summary.json</font>; robustness: "
                      "<font name='DVM' size='7'>output/event_study_v2/</font>."))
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
        "The response rises with depth in both designs (Figure %d). Figure %d shows other subgroups. In platform sales the "
        "first-week effect falls with the game's pre-discount player level (%s for the lowest third, %s for the highest); in "
        "publisher-timed discounts it is largest for the middle third (%s). In both designs games one to three years old respond most "
        "(%s and %s, against %s and %s for games over three years old)."
        % (FIGN[0], FIGN[0] + 1, pct(hv("platform", "pre_level", "low")), pct(hv("platform", "pre_level", "high")), pct(hv("publisher", "pre_level", "middle")),
           pct(hv("platform", "age_bin", "1-3 years")), pct(hv("publisher", "age_bin", "1-3 years")),
           pct(hv("platform", "age_bin", ">3 years")), pct(hv("publisher", "age_bin", ">3 years")))))
    story.append(figure(os.path.join(O, "event_study", "figures", "fig_event_study_heterogeneity.png"),
                        "First-week player effect by subgroup in both designs (95% intervals), including both genre-nest definitions. "
                        "Read: each dot is the effect for discounts in that subgroup; bars that do not overlap indicate clearly "
                        "different responses. Source: output/event_study/heterogeneity.csv.", width=W * 0.9))

    # 6 demand
    sec += 1
    story += [para("%d. Iteration 1: demand model" % sec, "h1"), para(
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
    sec += 1
    story += [para("%d. Iteration 1 model: elasticities and the revenue-maximizing discount" % sec, "h1"), para(
        "<i>This section is Iteration 1's model, kept for comparison. Section 6 replaces its single dollar α by an elasticity that is "
        "stable across price tiers, which removes the 'cheap games over-discount' result below.</i>"), para(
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
        sec += 1
        story += [para("%d. Iteration 1: predicting the lift" % sec, "h1"), para(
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
    sec += 1

    # threats (updated for Iteration 2)
    story += [para("%d. Threats to validity" % sec, "h1")]
    story.append(table([
        ["Threat", "What we did", "What remains"],
        ["Endogenous discount timing", "Same-week controls; platform sales timed by Valve; rule-timed discounts (timing set by the "
         "cool-down) still lift the top-100 chance by %s; slope-matched controls remove the publisher pre-trend." % pp(RT6[(RT6.spec == "pooled") & (RT6.outcome == "top100")].rule_wk0_1.iloc[0]),
         "Reviews dip before discounts (publishers react to falling demand); the payoff is shown against the pre-dip level."],
        ["No sales data", "Weekly top-100 revenue rank; revenue bounded by reviews × price paid and × deepest price.",
         "The payoff bounds straddle zero; which is closer depends on the share of buyers paying the sale price."],
        ["Zero-review months", "Log-OLS on games with reviews in every month.", "PPML (keeps zeros) not run: the package was not available."],
        ["Price endogeneity in demand", "α from the event study; nested logit tried with new instruments and from rival price cuts.",
         "No IV nested logit is credible; the N3 design gives λ ≈ 0 and a lower α than the event study."],
        ["Data source change", "ITAD prices validated against Mendeley (%s of game-days agree); Iteration 1 numbers replicated." % share(vpe["price_agree_share"], 1),
         "Top-seller games are larger than the Mendeley sample; results are shown for Mendeley games separately."],
        ["Other 2022 changes", "Cool-down analysis compares constrained and other games with month fixed effects.",
         "The Steam Deck launch and new reference-price rules coincide with the cool-down change; outcomes drift rather than jump."],
        ["Dynamics", "Payoff summed over four months; rank effects followed for six weeks.", "Longer-run effects (e.g. on later sales) are not measured."],
    ], widths=[1.35 * inch, 2.65 * inch, 2.7 * inch]))
    story.append(tcap("Threats to validity."))

    # recommendations (updated)
    sat_ = SAT.set_index(["outcome", "spec"]).loc[("top100_lift_wk0_1", "all_events")]
    story += [para("%d. Recommendations" % (sec + 1), "h1"), para("<b>For a publisher:</b>"), bullets([
        "Discounts sell: expect roughly %s on the chance of a top-100 week in the first two weeks of your own discount. They pay off "
        "only if enough buyers would not have bought at the full price: our revenue bounds straddle zero." % pp(rr("publisher").avg_wk0_1),
        "Depth works the same way at every price point (elasticity %s overall, −3 to −4 in every tier): a deeper discount raises revenue in the discount month "
        "(about %s per 10 points), but it lowers the lift of your next discount (%s on the top-100 chance per 10 points)."
        % (f(at("pooled", "log").elasticity, 2), pct(100 * cf("X6 elasticity", 10).rev_alone_median, 0), pp(10 * sat_.b_prev_depth)),
        "Space discounts out rather than chasing every cool-down restart: a longer gap since the last discount brings a larger lift.",
    ]), para("<b>For Valve:</b>"), bullets([
        "Shortening the cool-down (2022) changed when constrained publishers discounted, not how often relative to others, and each "
        "of their later discounts lifted demand less. Their revenue proxy rose modestly (%s log points) but drifted up through the year "
        "instead of jumping at the change, so the evidence that a shorter cool-down helped them is weak." % f(CDD[(CDD["sample"] == "all") & (CDD.outcome == "ln1p_R_upper")].did.iloc[0], 3),
        "Discounts do not measurably take buyers from same-genre rivals (nested-logit λ ≈ 0; estimate %s): a discount's lift is not "
        "simply reshuffled among similar games, which matters for how Valve values its sale calendar." % f(N3T.set_index("variant").loc["1_main", "lambda"], 2),
    ])]

    # appendix
    story += [PageBreak(), para("Appendix", "h1"), para("A. Decisions log", "h2"),
              para("Reproduced from <font name='DVM' size='7'>DECISIONS.md</font>: every judgment call, the alternatives and the reasons.", "small")]
    story += markdown_flow(os.path.join(ROOT, "..", "docs", "DECISIONS.md"))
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
    import sys as _sys
    out = _sys.argv[2] if len(_sys.argv) > 2 and _sys.argv[1] == "--draft" else next_path()   # --draft PATH: check build outside report/
    build(out)
    print("wrote", out)
