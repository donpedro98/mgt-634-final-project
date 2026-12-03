# Decisions log: ITAD expansion (Step I10, `ITAD_EXPANSION_RUNBOOK.md`)

Kept separate from `DECISIONS.md` under rule E5 while another session runs `IMPROVEMENTS_RUNBOOK.md`. Merged into `DECISIONS.md` (under `## Improvements: ITAD expansion (I10)`) and `ITERATIONS.md` at CHECKPOINT G. Same D/E/F style as `DECISIONS.md`.

---

## Step X0: preflight (20 Nov 2026)

**Session start:** integrity check `sha256sum -c iterations/iter1_live_files.sha256 --quiet` → only `DECISIONS.md` fails (appended by the other session; allowed). `squeue` showed one `claude-<netid>` job (4372111), so E5 applies: this session does not touch `DECISIONS.md`, `ITERATIONS.md`, scripts 10–17 or the other session's `_v2` scripts.

**Run:** Slurm job 4372139 (`sbatch --job-name=itad_pre run_py.sbatch 18_itad_preflight.py --data /gpfs/scratch60/$USER/steam_data`), node c021, 10:17:40–10:17:45 EST, 4 requests. Log: `logs/itad_pre_4372139.log`. Output: `output/itad/preflight.json`. Raw test history: scratch `itad/preflight/history_620.json`.

**New code:** `itad_common.py` (key check, redaction, rate-limited client; imported by every ITAD script) and `18_itad_preflight.py`.

### X0.1 Key check: passed
| Check | Result |
|---|---|
| `~/.itad_key` exists, regular file | yes (container and cluster) |
| Mode | 600 |
| Length after `strip()` | 40 |
| Test call `GET /games/lookup/v1?appid=620` | HTTP 200, found: Portal 2 (`type = game`) |

Key never printed, logged or saved: `grep -F -f ~/.itad_key` over the job log, `output/itad/`, the scripts and scratch `itad/` finds 0 matches.

### X0.2 Documentation read
- **Source:** `https://docs.isthereanydeal.com/`, fetched with plain `curl` (no user-agent spoofing), HTTP 200 on 20 Nov 2026. The page is Redoc with the OpenAPI 3.1 spec embedded (**API version 2.11.0**). The 19 Nov 403 did not recur, so Danny did not need to paste anything.
- **Authentication:** API key as query parameter `key` **or** header `ITAD-API-Key`. **Choice: header.** The key then never appears in a URL, so it cannot leak through logged URLs or exception messages (E1). `redact()` is still applied to every logged string.
- **Rate limits (documented):** window-based; "1000 requests in a 5 minute window" for accounts with a verified email (≈ 3.3/s average); over the limit → `429 Too Many Requests` with `Retry-After`. "You should not be constantly maxing out your usage." No rate-limit headers were returned on the 4 test calls (`rate_headers_seen = {}`).
- **Limits used (E2):** one request at a time, ≥ 1.0 s between requests (stricter than documented), honour `Retry-After`, 60 s on a bare 429, stop after 5 errors in a row. The client also sleeps if a `*RateLimit-Remaining` header ever reports ≤ 5.
- **Terms of service (summary of the relevant points):** API provided in good faith; "Private use beyond personal requires approval, contact us" (we have it: `docs/itad_approval_2026-11-20.md`); "You SHOULD provide a link to IsThereAnyDeal.com or mention IsThereAnyDeal API" (matches E3 credit); "You MUST NOT change provided data in any way … You MAY use only part of data provided and enrich them from your own sources" (we only aggregate and analyse; we publish no price data, raw or altered); must not imply affiliation. **Attribution text to use:** "Price data: IsThereAnyDeal (isthereanydeal.com) API."

### X0.3 Endpoints confirmed
| Purpose | Endpoint | Test result |
|---|---|---|
| Base URL | `https://api.isthereanydeal.com` | as expected |
| Steam shop id | `GET /service/shops/v1?country=US` (no key needed) | Steam = **61** (35 shops listed) |
| One lookup | `GET /games/lookup/v1?appid=620` | 200, Portal 2 → `018d937f-21e1-728e-86d7-9acb3c59f2bb` |
| Bulk lookup | `POST /lookup/id/shop/61/v1`, body `["app/620", …]` | 200; returns every key sent, `null` for no match (`app/1`); `app/620` agrees with the single lookup. **No maximum batch size documented** → use 100 (runbook default). |
| Price history | `GET /games/history/v2?id=…&country=US&shops=61&since=2019-01-01T00:00:00Z` | 200, 84 entries, USD, Steam only, newest first |

- **History format:** a list of `{timestamp, shop{id,name}, deal{price{amount,amountInt,currency}, regular{…}, cut}}`; `deal` may be `null` (documented; 0 in the test). Timestamps carry a UTC offset (CET/CEST).
- **Pagination / caps:** none documented. Without `since` only the last 3 months are returned, so `since` must always be set.

### X0.4 How far back the history goes
- Portal 2 with `since=2019-01-01`: entries in every year 2019–2026 (2019: 11, 2020: 8, 2021: 10, 2022: 8, 2023: 16, 2024: 12, 2025: 12, 2026: 7); latest 2026-10-08. **The history reaches back to 2019**, so no stop is needed.
- **Quirk at the `since` boundary (for X4):** three entries are stamped exactly `2019-01-01T00:00:00Z` with conflicting states ($19.99 regular, $1.99 at −80% of $9.99, $19.99 regular). The next entry (2019-01-03 18:53 UTC = 10:53 PT, $9.99, cut 0) is consistent with the 2018 Winter Sale ending on 3 Jan 2019 at $1.99. So the boundary entries appear to be the carried-in state plus older log rows clamped to `since`.
- **Choice for X3/X4 (provisional, to confirm on the full download):** keep `since=2019-01-01` as committed in the request email. In X4, when several entries share the boundary timestamp and disagree, mark the days up to the next later entry `price_observed = False` instead of guessing the order. Count how many games this affects at CHECKPOINT F.
- **Alternative:** request from 2018-12-01 to get a burn-in month (same number of requests). Rejected for now because the email says "2019 to the present".

**Status:** X0 passed.

---

## Step X1: weekly top sellers extended to Nov 2026 (20 Nov 2026)

**Runs:** job 4372142, `10_download_topsellers.py --data /gpfs/scratch60/$USER/steam_data --skip-panel --through 2026-11-10` (run as is, not edited), 10:18:54–10:26:08, 323 new weeks, **0 failures**. Then job 4372149, `19_build_topsellers_long.py` → `output/itad/topsellers_2019_2026.parquet` + `topsellers_2019_2026_checks.json`.

### X1.1 Choice: `--through 2026-11-10`, not `2026-11-17`
- The runbook's command says `--through 2026-11-17`. The chart week starting Tue 17 Nov runs to Mon 23 Nov, so on 20 Nov it is incomplete. The downloader caches each week forever (it skips weeks already on disk), so a partial week saved today would never be refreshed.
- **Last week used:** the one starting **10 Nov 2026** (the last complete week). A later rerun with a later `--through` adds weeks without touching these.

### X1.2 Checks (`topsellers_2019_2026_checks.json`)
| Check | Result |
|---|---|
| Weeks 2019-01-01 → 2026-11-10 | 411 expected, 411 on disk, none missing |
| Duplicate weeks / echoed start = requested / all Tuesdays | none / yes / yes |
| 100 ranks per week (1..100, unique) | yes, every week |
| Appid unique within week | yes |
| Distinct appids ever in the top 100 | **3,046** (2,428 with `item_type = 0`) |
| Distinct Mendeley games ever in the top 100 | 279 |
| Mendeley games per weekly chart (mean) | 47.7 (2019) → 37.8 (2020) → 31.8 → 26.9 → 23.2 → 19.9 → 15.3 → 14.0 (2026) |

- `item_type` in the chart: 0 = game (38,399 rows), 4 = DLC (1,760), 10 = hardware (702; Valve Index, Steam Deck, dock, controller), 14 = Call of Duty MW3 / Black Ops 6 (86), 6 = software (52), 11 = soundtracks (6), missing (95; F1 2019, MahjongSoul and unnamed items).
- `output/topsellers/` (the other session's 2019–20 panel) was not touched.

---

## Step X2: Steam appid → ITAD id (20 Nov 2026)

**Run:** job 4372150, `20_itad_lookup.py`, 10:26:58–10:27:37, 38 requests (1 key check + 37 bulk batches of 100). Raw responses: scratch `itad/lookup/batch_*.json`. Outputs: `output/itad/id_map.parquet`, `id_map_unmatched.csv` (empty), `id_map_coverage.json`.

### X2.1 Non-game rule (judgment call)
- **Drop** top-seller items with `item_type` 4 (DLC, 587 appids), 10 (hardware, 7), 11 (soundtrack, 5), 6 (software, 2): **601 appids** dropped, unless the appid is a Mendeley game (Wallpaper Engine, RPG Maker MV and two others are in the Mendeley sample and stay).
- **Keep** `item_type` 0, 14 (the two Call of Duty titles are games sold through a launcher product) and missing types (some are games; the lookup decides).
- First draft kept only `item_type = 0`; changed before running because it would have dropped Call of Duty, F1 2019 and MahjongSoul.

### X2.2 Coverage
| List | Appids | Found |
|---|---|---|
| Mendeley sample | 1,507 | 1,507 (100%) |
| Top-seller games (all) | 2,445 | 2,445 (100%) |
| of which top-seller-only | 2,166 | 2,166 |
| of which also Mendeley | 279 | 279 |
| **Total to download** | **3,673** | 3,673 |

- Even the 41 Mendeley games without a Steam store page (D1) map to ITAD ids; whether they have price histories is checked in X3.
- **Shared ITAD ids (8 appids, 4 pairs):** Civilization IV (3900/34440) and Beyond the Sword (8800/34460), the original and re-listed appids; Wasteland 2 (240760) and its Director's Cut (404730); Space Hulk: Deathwing (298900) and its Enhanced Edition (816090). ITAD treats each pair as one product, so both appids get the same history. Validation (X5) shows whether that fits the Mendeley prices of both.
- `id_map.parquet` contains ITAD ids (not prices). The runbook keeps it in `output/itad/`; **open question for CHECKPOINT G:** whether to exclude it from the submission zip with the panels (the code can rebuild it with a reader's own key).

---

## Step X3: price histories (20 Nov 2026)

### X3.1 Rate limit: ITAD enforces a lower limit than documented (judgment call)
- **Test run:** job 4372151, `--max 10`, 10 ids in 10 s, fine.
- **First full run:** job 4372152 at 1 request/s got **HTTP 429 with `Retry-After: 119`** at 10:30:01, after about 90 history requests in 90 s. Counting the lookup calls, that was **about 140 requests in the 5-minute window**, far below the documented 1,000. The 429 carried no rate-limit headers other than `retry-after`. The client honoured it; no data was lost (writes are atomic).
- **Choice:** cancel the job (it is resumable) and rerun at **one request every 2.5 s (≤ 120 per 5 minutes)**, below the observed limit, instead of running into a 429 every few minutes. This follows the docs' "you should not be constantly maxing out your usage". `21_itad_history.py` gained `--min-interval` (never below 1.0 s), and `itad_common` now logs the response headers on any 429.
- **Second full run:** job 4372153 (`--min-interval 2.5`, `--time=04:00:00`). Its first request at 10:30:49 still fell in the old window (429, `Retry-After: 71`). It resumed at 10:32:02 with 3,572 ids to go, about 2.5 hours.
- **For Danny:** ITAD's app page (isthereanydeal.com/apps/my/) shows the account's actual limits. If they say 1,000 per 5 minutes, the low limit may come from the account's email not being verified. Docs: "We are about to lower the limits for accounts without verified email".
- **Request budget so far:** 4 (preflight) + 38 (lookup) + 11 (test) + about 91 (first run) + 1 (429) + the second run. Every history id is requested once; only gaps are re-requested (E3).
- **Third run (10:42):** at 2.5 s/request the 429s continued, every ~100 requests (10:36:12 after 102 requests, 10:41:13 after 203), each with `Retry-After` ending exactly 300 s after the window opened. **The enforced limit is therefore 100 requests per fixed 5-minute window.** Job 4372153 was cancelled (298 files on disk, none partial) and restarted as job 4372169 with `--min-interval 3.2` (≤ 94 per window). Throughput is the same as running into the limit; this rate just avoids the 429s. Expected end about 13:45 EST.
- **Result:** job 4372169 finished at 13:42:34, **3,373 ids saved, 0 failed, 0 HTTP 429s** (3,374 requests). Resume job 4372183 found all 3,673 files on disk (1 request). `_failed_last_run.json` = `[]`.

### X3.2 Checks (`output/itad/history_coverage.json`)
| Check | Result |
|---|---|
| Files = appids found | 3,673 = 3,673 |
| Failures after retry | 0 (target < 2%) |
| Empty histories (no Steam price on ITAD) | 25 games (top-seller list; probably free-to-play) → no observed days |
| Log entries | 266,739; median 70 per game |
| Only Steam (shop 61), only USD, `deal = null` | yes, yes, 0 entries |
| Earliest entry, Mendeley games | 2019 boundary for 1,505; 2024 for 2 (ITAD history starts late; their Mendeley days have no ITAD price) |
| Earliest entry, top-seller-only games | 2019: 440, then 208–271 per year 2020–2026 (release dates) |
| Last full day | 2026-11-19 |

---

## Steps X4 and X5: panels and validation (20 Nov 2026)

**Run:** job 4372184 (`22_build_itad_panels.py --require-complete`, chained after the download), 13:42:48–13:43:12, no Traceback. Dry runs on 100/300 games beforehand (`output/itad/_test/`, can be deleted).

### X4.1 Choices
- **Day convention: `pacific_end`** (state at 24:00 US/Pacific). Picked by the highest price agreement with Mendeley; `utc_end` is almost identical (98.80% vs 98.87%), but `pacific_end` matches more spell starts on the exact day (12,612 vs 12,111 of 13,171). `utc_start` is clearly worse (95.3%; 106 exact-day starts), so Mendeley's snapshots were taken after Steam's 10:00 PT switch.
- **Ambiguous timestamps** (several disagreeing states at one time): 424, at the 2019-01-01 boundary for 162 games and elsewhere 262 times. Days from such a timestamp to the next entry are `price_observed = False` (X0.4 rule).
- **Spells, clean events, sale windows:** Iteration 1 rules D2/D3 unchanged; windows from the Mendeley games only.
- **Window labels** (`label_guess`, `seasonal_guess`) are a heuristic by month and length, for the team to confirm. Autumn = November, or late Sep/early Oct (Valve's Autumn sale moved there in 2025); a November window in a year whose Autumn already ran in Sep/Oct is "other".
- **`q_reviews`** only for Mendeley games (their 18 Nov histograms run to Nov 2026; 1,247 end in 2026-11). Top-seller-only games have no histograms → `q_reviews` NaN, `age_months` NaN. Download them only if the team picks the wider sample.
- `game_week.neg_log_rank = −log(min(rank, 101))`, as in I2.

### X4.2 Panel sizes (`output/itad/panels/`, excluded from submission)
`game_day_itad` 10,506,240 rows (3,648 games with any entry × 2,880 days; observed share 0.719 overall, lower for top-seller games released after 2019); `spells_itad` 130,255 (clean 106,885; clean publisher-timed 51,443); `game_month_itad` 246,869 (3,632 games, 2019-01..2026-10); `game_week_itad` 1,004,895 (2,445 games × 411 weeks); 34 sale windows.

### X5 Validation vs Mendeley (Apr 2019 – Aug 2020; `output/itad/validation/`)
| Measure (pacific_end) | Result | Target |
|---|---|---|
| Game-days compared (1,505 games) | 721,313 | |
| Final price within $0.01 | **98.87%** (99.35% without the 9 games below 50%) | ≥ 90% ✅ |
| On-discount status agrees | 99.48% | |
| Mendeley spells matched by ITAD start ±1 day | **97.28%** (12,812 of 13,171; 95.8% same day) | ≥ 90% ✅ |
| ITAD spells matched by Mendeley ±1 day | **99.70%** (of 12,852) | ≥ 90% ✅ |
| Depth difference, matched spells | median 0; 99.6% within 1 point | |
| Sale windows 2019–20 | **reproduce Iteration 1's 6 windows exactly** | ✅ |
- **Disagreements** (8,183 game-days): 3,740 list price differs while neither is discounted (price-change timing), 2,949 Mendeley discounted but ITAD not, 776 the reverse, 718 depth differs. 43% of them sit in 9 games with < 50% agreement (candidates: the shared-ITAD-id pairs of X2). A 200-row sample is in `panels/_validation_disagreements.csv` (holds ITAD prices, so it stays in `panels/`).
- 1,537 Mendeley game-days have no ITAD price (mostly the 2 games whose ITAD history starts in 2024).

### X5.1 Sale windows 2019–2026 (`panels/sale_windows_itad.csv`)
Threshold 0.30 (median daily share 0.106; the rule binds at 0.30 as in Iteration 1). 36 runs, 34 windows ≥ 3 days. Guess: 31 seasonal (Summer and Winter every year; Autumn every year; Spring 2023–2026; Lunar New Year 2019–2022), 3 themed (Halloween 2019–2021). **Not detected:** a Spring 2022 sale, Halloween 2022+, Lunar New Year 2023+ (below the 30% share threshold, or not run). Peak shares fall from ~0.85–0.89 (2019) to ~0.73–0.76 (2025–26).

### X5.2 Clean events per year (not left-censored; `output/itad/event_counts_by_year.csv`)
| | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|
| Mendeley, platform | 5,210 | 5,095 | 4,745 | 3,779 | 3,656 | 3,591 | 3,794 | 2,742 |
| Mendeley, publisher-timed | 3,067 | 3,091 | 2,796 | 3,423 | 3,543 | 4,154 | 3,999 | 3,466 |
| Top-seller-only, platform | 938 | 1,733 | 2,323 | 2,503 | 3,147 | 3,764 | 4,704 | 3,718 |
| Top-seller-only, publisher-timed | 534 | 1,150 | 1,505 | 2,234 | 3,005 | 4,523 | 5,323 | 5,630 |
"Platform" = the spell overlaps any of the 34 windows (including Halloween); this changes with the team's choice of platform windows.

**CHECKPOINT F** reached 20 Nov 2026 ~13:50. Integrity check: only `DECISIONS.md` fails (allowed). Key: 0 matches in job logs, `output/itad/` and the ITAD log files.

---

## CHECKPOINT F decisions (Danny, 20 Nov 2026 ~14:00)
1. **Sample: all data collected** = 1,507 Mendeley games **plus** the 2,166 top-seller-only games (3,673 total). Report Mendeley-only as a robustness check next to Iteration 1.
2. **COVID (2020-03..2020-12): keep** in the headline for now.
3. **Platform windows:** Danny asked why any would be dropped. Explanation given: nothing is dropped from the data; the question is only how to *label* a discount (platform sale vs publisher-timed). **Default adopted, pending objection: all 34 windows count as platform** (same as Iteration 1, which counted Halloween and Lunar New Year). Robustness: the 3 Halloween windows reclassified.
**Next (X6):** first download review histograms for the 2,166 top-seller-only games into `steam_data/steam/review_histograms_2026-11-20/` (Steam, free, ~1 req/s, ~40 min, new script in the 18–24 range or `01_download.py` run as is if it accepts an appid list; it does not have such an option, so write a small new one), merge them into the monthly outcomes, then `23_itad_event_studies.py`.

---

## Step X6 / X7 setup (20 Nov 2026, new session from `ITAD_HANDOFF.md`)

**Session start:** integrity check passes (only `DECISIONS.md`); one `claude-<netid>` job (this session); the other session has added no scripts since 19 Nov (I2/I4/I5 outputs do not exist yet, so `compare_iterations.csv` has Iteration 1 counterparts only).

### X6.0 Review histograms for the top-seller-only games
- `22a_download_review_histograms.py` (numbered 22a to stay inside the 18–24 range, E4): same Steam endpoint and success check as `01_download.py`, 2,166 appids, into the **new** folder `steam_data/steam/review_histograms_2026-11-20/` (the 18 Nov folder is untouched). 1 request/s, resumable. Job 4373198.
- Release dates for top-seller-only games are not downloaded; `age_months` is not used in X6/X7.

### X6.1 `pyfixest` not installed (blocked)
- The runbook asks for `pyfixest` (PPML for reviews in I4). `pip install --dry-run pyfixest` showed it would only add packages (pyfixest 0.70.0 + dependencies; numpy/pandas/scipy unchanged), but **the install was blocked by the session's permission system**. Not worked around; Danny to decide.
- **Fallback (labelled in every output):** linear models use `linearmodels` (already installed) or a numpy within-transform + CR1 cluster-robust OLS. Reviews and revenue proxies use **log-OLS on units with q > 0 in all 7 months** (Iteration 1 rule A4) instead of PPML. `23_itad_event_studies.py` switches to PPML automatically if `pyfixest` is importable.
- `requirements.txt` is a frozen Iteration 1 file; if packages are added, the environment goes to `requirements_itad.txt`.

### X6.2 Design choices in `23_itad_event_studies.py`
- **Weekly universe:** games in the top 100 at least 4 times in 2019–2026 (I2 rule over the long period). Every unit needs 7 observed price days in each of its 11 window weeks.
- **Platform events:** a spell overlapping a sale window that has started by the window's first week, no discount in weeks −4..−1; controls not discounted in −4..+6 (so: discounted vs not discounted during the sale).
- **Tiers** by list price in week −1 (weekly) or month −1 (monthly); weekly tier results compare treated and controls of the same tier; depth bins keep all controls.
- **α headline = all event months**, not sale-free months: Iteration 1's 0.137 is the all-months estimate (151 events; its sale-free estimate was 0.185 from 13 events), so like is compared with like. With 34 windows almost every month m or m+1 has a sale, so the sale-free variant has few events.
- **y = ln q** in the α 2SLS: equal to Iteration 1's ln s − ln s0 up to the month × stack FE (market size and the outside share vary only by month), so no Steam MAU figures for 2021–2026 are needed.
- **Counterfactuals:** list price × (1 − depth) at the actual and the shifted depth (clipped to 0–95%); dollar logit R'/R = (p'/p)·exp(−α(p'−p)), log spec R'/R = (p'/p)^(1+ε); "inside support" = new month-0 log price change within the 5–95% band of observed changes in the tier. Both α variants.
- **Bootstrap:** 500 game-clustered draws as frequency weights (exact for the balanced stacks), seed 634, for NP of R_upper and R_lower (pooled).
- **Test run** (job 4373207, `output/itad/_test/event_studies/`, partial top-seller reviews): runs in 17 s; Mendeley games in Iteration 1's window give α = 0.151 (147 events) vs Iteration 1's 0.137 (151 events).

### X7.0 Design choices in `24_cooldown_change.py`
- Gaps = discount-free days between consecutive **custom** spells (custom = not overlapping any of the 34 windows).
- **Constrained:** ≥ 2 restarts after a 41–43-day gap in the 12 months before 28 Mar 2022; **unconstrained:** ≥ 2 custom spells in those months, never a 41–43-day gap.
- DiD 2021-03..2022-02 vs 2022-04..2023-03 (March 2022 skipped), game + month FE (PanelOLS), SEs by game; reviews and revenue proxy as ln(1+y) (no PPML, X6.1).
- **Test run** (job 4373215, `output/itad/_test/cooldown/`): the gap mode is 42 days through 2021, 28 days in 2022, then 35/30; 28-day gaps disappear between Jan and Mar 2023 while 30-day gaps rise (**28 → 30 change ≈ Feb–Mar 2023**). The 35-day spike is the weekly grid (gaps cluster at multiples of 7; 35 is the shortest week-aligned gap ≥ 30). Gaps under 27 days vanish after Apr 2022.

---

## X6 and X7 results (20 Nov 2026, ~14:50)

**Runs:** histograms job 4373198 (2,166 of 2,166, 0 failures, 14:45); X6 job 4373218 (`23_itad_event_studies.py`, 44 s, no Traceback) → `output/itad/event_studies/`; X7 job 4373219 (`24_cooldown_change.py`, 20 s) → `output/itad/cooldown/`. Reviews/revenue estimator: log-OLS fallback (X6.1). Review histograms exist for 3,630 games (2 without). Price source: IsThereAnyDeal.

### X6.A Revenue rank (`revenue_rank_summary.csv`; 919-game universe)
| | Weeks 0–1 (pp in top 100) | Weeks 2–6 | Events | Week −1 baseline |
|---|---|---|---|---|
| Publisher-timed, pooled | **+19.0** (0.7) | +3.6 (0.4) | 7,267 | 7.6% |
| 2019–20 / 2021–Mar 2022 / Apr 2022+ | +33.1 / +22.5 / +15.5 | +6.2 / +2.5 / +3.2 | 1,051 / 746 / 5,470 | 15.3 / 11.1 / 5.6% |
| < $10 / $10–20 / ≥ $20 | +13.1 / +12.7 / +20.8 | | 239 / 1,521 / 5,507 | |
| Depth < 50% / ≥ 50% | +21.0 / +17.9 | | 2,142 / 5,125 | |
| Mendeley games only | +21.8 (1.6) | +4.7 | 2,034 | |
| Platform (discounted vs not during the sale), pooled | **+12.4** (1.0) | +3.4 (0.6) | 4,804 | 8.5% |
- No pull-forward in rank terms: weeks 2–6 stay **above** zero (hangover = 0 rejected, positive). Treated games are not restricted after week 0, so later discounts can contribute.
- Pre-trends: publisher p = 2e-5 but small (+1.4 pp at week −4); platform p = 0.06.

### X6.B Monthly payoff (`payoff_summary.csv`, `coefs_payoff.csv`; 1,079 events with reviews > 0 in all 7 months)
- Reviews vs controls: +78% (month 0), +60%, +38%, +34% (months 1–3). Price: −$3.74, then −$2.66, −$2.29, **−$2.09 at month +3** (prices stay lower).
- **Net payoff NP (baseline months of revenue): R_upper +1.45 [1.24, 1.65]; R_lower −0.70 [−0.85, −0.55]** (500-draw game-clustered bootstrap). The two valuations straddle zero.
- Robust to dropping COVID event months (+1.44 / −0.68), to dropping 2019-11 and 2020-05 (+1.44 / −0.68) and to Mendeley games only (+1.49 / −1.07). By period R_upper: +1.72, +1.76, +1.27.
- **Pre-trend (important):** relative to month −1, treated reviews are +21% at month −3 and +8% at month −2 (p ≈ 4e-14). Publishers discount after a dip, so measuring against month −1 overstates the payoff. Against the month −3/−2 level, the upper bound would be roughly halved (rough calculation from `coefs_payoff.csv`; not yet an output file).

### X6.C α by tier (`alpha_by_tier.csv`, `depth_counterfactuals.csv`)
| Variant / subset | Dollar α (SE) | Log-price elasticity (SE) | F | Hansen J p | Events |
|---|---|---|---|---|---|
| All event months, pooled (headline) | **0.152** (0.008) | **−3.65** (0.16) | 713 | 0.006 | 1,105 |
| Same window/games as Iteration 1 | 0.151 (0.018) | −2.92 (0.33) | 153 | 0.0003 | 147 |
| 2019–20 / 2021–Mar 2022 / Apr 2022+ | 0.179 / 0.179 / 0.128 | −4.04 / −4.38 / −3.09 | | | 360 / 134 / 611 |
| < $10 / $10–20 / ≥ $20 | 0.405 / 0.244 / 0.105 | −2.95 / −3.85 / −3.78 | 199 / 601 / 610 | 0.54 / 0.03 / 0.02 | 159 / 426 / 520 |
| Sale-free event months, pooled | 0.140 (0.016) | −4.12 | 168 | 0.003 | 240 |
- **Iteration 1 replicated:** 0.151 vs 0.137 on the same games and months.
- The dollar-α tier gradient is mostly mechanical: in percentage terms the elasticity is about −3 to −4 in every tier (a constant elasticity implies α ∝ 1/price). This relaxes Iteration 1's single-α "$7.30 for every game" optimum.
- **Within-support counterfactuals** (all months, median per event, inside the 5–95% band only): +10 points of depth → revenue +15% (< $10), +40% ($10–20), +32% (≥ $20) with the dollar logit, +30% / +46% / +45% with the log spec; −10 points → −20% / −28% / −25%. Only 12–29% of events stay inside the support for +10 points and 4–7% for +20, so +20 is mostly extrapolation.
- **Caveat:** these are month-0 elasticities of reviews; they include buyers shifting purchases into the sale month, so they overstate the long-run response. B is the net-of-timing check, and its bounds straddle zero.
- Hansen J rejects at 5% except for the < $10 tier (as in Iteration 1).

### X7 Cool-down change (`output/itad/cooldown/`)
- **First stage:** gap mode 42 days (2019–2021) → 28 days (Apr 2022–Jan 2023) → 35/30 days; **28 → 30 change ≈ Feb–Mar 2023** (first month with 30 > 28 for ≥ 3 months: 2023-03). Gaps < 27 days disappear after Apr 2022. 35 = shortest week-aligned gap ≥ 30.
- **Groups:** 154 constrained (119 Mendeley), 1,308 unconstrained. Constrained median gap 42 → 31 days; 45% of their post-change gaps at 27–29 days.
- **Frequency:** custom spells per game per year 6.0 → 7.0 (constrained, +17%) and 2.7 → 3.2 (unconstrained, +19%): no differential change. DiD discount days −0.07/month (0.22), custom starts −0.001 (0.015), mean depth −0.7 pts (0.8).
- **Outcomes:** ln(1+reviews) **+0.088** (0.036, p = 0.014), ln(1+R_upper) **+0.116** (0.040, p = 0.004), top-100 weeks +0.07/month (p = 0.003; only 46 constrained games in the top-seller universe). Mendeley only: +0.065 (p = 0.09), +0.099 (p = 0.017).
- **Pre-trends:** discount outcomes reject strongly because the constrained group's 6-week cycle produces a sawtooth in the monthly pre-period coefficients (selection by construction). Revenue proxy p = 0.02 (all) / 0.33 (Mendeley). Post coefficients **drift upward** to +0.25 by months 11–12 rather than stepping up at the change.
- **Per-discount lift:** constrained × post **−0.071** (0.026): after the change each constrained-game discount lifts reviews about 7% less than before, relative to unconstrained games; the number of spells in the previous 180 days adds nothing (−0.0006). Consistent with discount fatigue (I8).
- **Reading (runbook §10):** constrained games moved to the new limit, but discount frequency rose as much for everyone, so the change did not differentially free them. Their revenue proxy rose modestly with an upward drift, and their per-discount lift fell. This does not show cleanly that the shorter cool-down helped constrained games.

**CHECKPOINT G reached** ~15:00. Integrity: only `DECISIONS.md` fails (allowed). Key: 0 matches in logs, outputs, scripts and the ITAD logs. No other Claude session job in `squeue`; `DECISIONS.md`/`ITERATIONS.md` unchanged since 19 Nov 20:48. **Merge not done yet:** it waits for the team's headline decisions and confirmation that the other session is not writing those files.

## CHECKPOINT G decisions (Danny, 20 Nov 2026 ~15:30; provisional, teammates may change)
Danny accepted Claude's recommendations as defaults. **Teammates: edit or strike any line below and record who changed it and why.** Nothing downstream (log merge, report section, submission) has been built yet, so changing a decision costs no rework.

| # | Decision | Chosen default | Why | Alternative if changed |
|---|---|---|---|---|
| G1 | Headline story | (a) **X6.A weekly rank study** = main "do discounts sell?" evidence (+19 pp top-100, no pull-forward); (b) **X6.B payoff bounds** = the "do they pay off?" answer, reported as a range (+1.45 / −0.70 months of baseline revenue) **with the pre-dip caveat stated next to the number**; (c) **X7 first stage** (42 → 28 → 30 days) = clean descriptive finding. X7 DiD outcomes and per-discount lift go in a secondary section, framed as "no clean evidence the shorter cool-down helped constrained games". | Rank is the most direct, best-identified outcome; payoff bounds straddle zero, so a single number would overclaim; X7 outcomes drift rather than step and pre-trends reject. | Lead with payoff instead of rank; drop X7 outcomes entirely. |
| G2 | Price response | **Lead with the constant-elasticity (log-price) spec**, ε = −3.65 (0.16), stable at about −3 to −4 across tiers. Report the ITAD dollar α = **0.152** (0.008) as the replication/update of Iteration 1's 0.137 (0.151 on the same games and months). Dollar-logit counterfactuals become a robustness row. Counterfactuals stay within support (±10 points); +20 points labelled extrapolation. | The dollar α varies 4× by tier (0.40 / 0.24 / 0.10) while the elasticity does not, so one dollar α imposes the same optimal price on every game. | Keep the dollar logit as the headline with tier-specific α. |
| G3 | `pyfixest` (PPML) | **Approved in principle:** add `pyfixest` to the venv (listed in `requirements_itad.txt`, not the frozen `requirements.txt`), rerun X6 part B (~10 min) and report PPML next to log-OLS. Until then, all reviews/revenue results are log-OLS on units with reviews > 0 in every month (drops zero months). | PPML keeps zero-review months and is the runbook's planned estimator. | Keep log-OLS only and state the zero-month exclusion as a limitation. |
| G4 | `id_map.parquet` in submission | **Exclude** it, together with `output/itad/panels/` and raw histories. Submit `id_map_coverage.json` and the aggregates; `20_itad_lookup.py` regenerates the map with a key. | Conservative reading of ITAD data terms; the map is reproducible and not needed to check results. | Include it (small, ids only) if the team reads the terms as allowing it. |
| G5 | Log merge (runbook §11.3) | **Wait** to merge this file into `DECISIONS.md` ("## Improvements: ITAD expansion (I10)") and update the `ITERATIONS.md` I10 row until (i) teammates have had a chance to revise G1–G4 and (ii) the other Claude session is confirmed not to be writing those files. | Avoid write conflicts and merging decisions that may still change. | Merge now if the other session has finished. |
| G6 | Pre-trend-adjusted payoff | Turn the rough "upper bound roughly halved" calculation into an output file (NP measured against the month −3/−2 level) before the report section is written. | The caveat in G1(b) should rest on a saved number, not a note. | Report the caveat qualitatively only. |

## CHECKPOINT G follow-ups (20 Nov 2026 evening, `NEXT_STEPS_RUNBOOK.md` S1; session job 4374817)

### G6 Pre-trend-adjusted net payoff (`23b_payoff_pretrend.py`, job 4374821, 74 s, no traceback)
- **Method:** NP_adj(B) = Σ_{k=0..3} (exp(β_k − β̄_B) − 1), β_{−1} = 0, for B = {−1} (X6.B), {−3, −2} (pre-dip) and {−3, −2, −1}. Same stacks, units and log-OLS as X6.B (23's functions imported; 23 not edited, not re-run). 500-draw game-clustered bootstrap, seed 634; the pooled draws use the generator in 23's order, and every draw gives all three baselines. Delta-method SEs alongside.
- **Reproduction check passes exactly** (`payoff_pretrend_reproduction_check.json`): with B = {−1}, all coefficients and SEs (max |diff| 0), every NP point estimate and the pooled bootstrap CIs and SEs are bit-identical to `payoff_summary.csv` / `coefs_payoff.csv`. A 3-draw test run went to `output/itad/_test/g6_boot3/`.
- **No existing output touched:** md5 of all 14 files in `output/itad/event_studies/` unchanged; three new files only (`payoff_pretrend_adjusted.csv`, `payoff_pretrend_reproduction_check.json`, `figures/fig_payoff_pretrend.png`).

| NP, months of baseline revenue [95% CI] | vs month −1 (X6.B) | vs months −3, −2 (pre-dip) | vs months −3..−1 |
|---|---|---|---|
| R_upper, pooled | +1.45 [1.24, 1.65] | **+0.76 [0.54, 1.01]** | +0.98 [0.79, 1.21] |
| R_lower, pooled | −0.70 [−0.85, −0.55] | **−1.12 [−1.28, −0.97]** | −0.99 [−1.13, −0.84] |
| R_upper 2019-20 / 2021–Mar 2022 / Apr 2022+ | +1.72 / +1.76 / +1.27 | +1.22 / +0.71 / +0.57 | +1.38 / +1.03 / +0.79 |
| R_lower 2019-20 / 2021–Mar 2022 / Apr 2022+ | −0.64 / −0.21 / −0.83 | −0.93 / −0.90 / −1.25 | −0.84 / −0.69 / −1.11 |
| R_upper / R_lower, Mendeley games only | +1.49 / −1.07 | +1.20 / −1.23 | +1.30 / −1.17 |

- **Reading:** against the pre-dip level the upper bound roughly halves (+1.45 → +0.76), as the rough calculation at CHECKPOINT G suggested, and stays positive in every subset (all CIs above 0). The lower bound moves further below zero (−0.70 → −1.12). **The bounds still straddle zero under every baseline**, so G1(b)'s framing ("depends on what buyers paid") stands, with a narrower upper side.
- The pre-dip is smaller for Mendeley games (β_{−3} = 0.07 vs 0.19 pooled), so their adjustment is small (+1.49 → +1.20). It is largest in 2021–Mar 2022 (β_{−3} = 0.26).
- **Judgment call:** the report should show the pre-dip column next to X6.B's (G1(b)); the "all pre-months" column is in between and is a robustness row.
- **Figure cosmetics:** in `fig_payoff_pretrend.png` the legend overlaps the 2021–Mar 2022 CI of the upper panel. Not regenerated (no overwriting); the report figure (S5) will be drawn from the CSV.

### G3 PPML: pending
- **PPML pending: pyfixest not installed** (`ModuleNotFoundError`, checked 18:05). Per `NEXT_STEPS_RUNBOOK.md` §2 rule 5 the session does not install packages. Danny approved the install at ~18:00 "if admins allow"; the runbook's no-install rule (written later) wins. If someone installs it outside the session, run 23 with `--out output/itad/event_studies_ppml --parts B` (23 refuses to write into a folder with `summary.json`, so the log-OLS outputs are safe).
- Until then all reviews/revenue results are log-OLS on units with reviews > 0 in all 7 months; X6.B dropped 9,951 stack-units with a zero month (`payoff_summary.csv` `dropped_units_zero`).
- `requirements_itad.txt` written (`pip freeze`, 33 packages; pandas 3.1.1, numpy 2.4.6, linearmodels 7.1, statsmodels 0.15.0).
