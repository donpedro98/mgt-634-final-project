# Steam discounts project: checking our sales stand-ins against real sales

**MGT 634 Final Project: "Do Steam Discounts Pay Off?"**
Written 1 Dec 2026 (Danny approved the plan in chat, ~15:45). Deadline: all materials before class on **Thu 10 Dec 2026**.

**Why.** Valve publishes no sales. The project measures a discount's effect with stand-ins: daily players (2019–20), monthly reviews, and the weekly top-100 (revenue-ranked) chart. Kevin's main comment, and Iteration 1's weakness 1, is that none of these is sales. Some developers publish their own Steamworks sales around a discount. This step collects those first-hand numbers and asks one question: **when real sales jump more, do our stand-ins also jump more?**

This is a **validation check**, not a new dataset: the cases are few, self-selected and skewed to small games.

---

## 1. Ground rules
- All of `NEXT_STEPS_RUNBOOK.md` §2 and `PREDICTION_RUNBOOK.md` §1 still hold. `DECISIONS.md` is append-only; nothing existing is edited or overwritten.
- **New names only:** `SALES_VALIDATION_RUNBOOK.md` (this file), `26_sales_validation.py`, `output/sales_validation/`. Log under `## Sales validation (V), from 1 Dec 2026` in `DECISIONS.md`.
- **Pre-register:** the comparison in §3 is written to `DECISIONS.md` before any case is collected. Anything decided after seeing the proxy results is marked **"added after results"**.
- **Sources:** only public pages. Every number keeps its URL and the exact quoted sentence, or "read from chart" if it was read off an image. No logins, no paywalls, no scraping of sites whose terms forbid it. Developers' names stay as published; no personal data beyond what the source shows.
- **Steam review data:** the same public review-histogram endpoint as `01_download.py`, for the case games only, at least 1 s between requests. Raw JSON goes to `steam_data/steam/review_histograms_validation/` on scratch and is not redistributed.

## 2. Steps

| Step | What | Output | Stop? |
|---|---|---|---|
| V0 | Pre-register §3 in `DECISIONS.md` | `DECISIONS.md` | no |
| V1 | Search for first-hand cases (parallel searchers, fixed source list, fixed budget) | `output/sales_validation/cases_raw.jsonl` | no |
| V2 | Screen against the inclusion rules; dedupe; resolve Steam appids | `output/sales_validation/cases.csv`, `screening_log.csv` | no |
| V3 | `26_sales_validation.py`: review histograms for the case games; our review lift (and top-100 lift if the game is in our universe) for each case | `output/sales_validation/comparison.csv`, `summary.json`, check figure + CSV | no |
| V4 | Read-out | `DECISIONS.md` | **CHECKPOINT M** |

## 3. Pre-registered specification

**A case is one discount event of one game, and qualifies only if:**
1. Steam (PC), a single identifiable discount: start date known to at least the month, and depth known (or "Steam sale" with the depth stated).
2. The numbers come from the developer's or publisher's **own** sales data (Steamworks), published by them: a blog, postmortem, talk, forum or social post, or an article quoting them directly.
3. There is a **before vs during/after** comparison of the same quantity: units or gross revenue during the discount window vs a stated pre-discount baseline (e.g. "sold 2,400 copies in the sale week vs ~150 a week before"). A multiple stated by the developer ("10× our normal daily sales") counts.
4. The discount starts **≥ 60 days after release** (launch discounts have no baseline) and from 2017-01-01 on.
5. Not a free weekend, bundle, giveaway or price cut that is permanent.

**Real sales lift** = ln(sales per day in the discount window / sales per day in the stated baseline). Record units vs revenue, window lengths, and whether the numbers are stated in text or read from a chart.

**Our stand-ins for the same event**
- **Review lift (main):** as in I8, ln q_m − mean(ln q_{m−3..m−1}), where q is the game's monthly review count from the Steam review histogram and m the month the discount starts; requires q > 0 in all four months. Months whose rollup is not monthly are aggregated to months.
- **Top-100 lift (secondary):** if the game is in our 919-game top-seller universe, the X6.A weekly measure (weeks 0–1 minus −4..−1).
- Player counts are not available for most case games and are not used.

**Comparison (main statistic):** Spearman ρ between real sales lift and review lift across cases, with a bootstrap 95% CI (2,000 resamples, seed 634). Also:
- share of cases where both lifts are positive;
- the slope of review lift on real lift (OLS), to show whether reviews move less than proportionally;
- the same by sale type (publisher-timed vs platform sale), if each has ≥ 8 cases.

**Selection-bias notes recorded per case:** framing (`success`, `disappointment`, `neutral report`), game size (lifetime reviews), and whether the post was written to show a sale result.

**Search budget and stopping rule (fixed now):**
- Three parallel searchers, with these source groups:
  - (a) developer blogs, newsletters and postmortems (e.g. Game Developer / Gamasutra postmortems, devlogs, Substack/Medium posts, indie-marketing newsletters that quote developers' data);
  - (b) forums (Reddit r/gamedev, r/IndieDev, r/Steam, Steamworks community posts);
  - (c) talks and social posts (GDC and other talk write-ups, X/Bluesky/Mastodon threads, video devlogs with written summaries).
- Each searcher stops at 40 candidate cases or when its source group is exhausted.
- **No further searching after V3's proxy results are seen.** If fewer than 10 cases qualify, report that and stop: the check is then descriptive only.

## 4. CHECKPOINT M: report
- the number of cases (found, screened out by reason, qualifying), and their mix (sale type, size, years);
- ρ with its CI, direction agreement and slope;
- the honest reading: do reviews track real sales jumps well, badly, or can we not tell with n cases;
- what the report and slide may say (proposed: one line on the Credibility slide and a README/appendix table).

The team decides whether and where it goes in the report and deck.
