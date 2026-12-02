# Data dictionary: `output/panels/`

Built by `02_build_panels.py`. Raw sources: Mendeley Steam Games Dataset (CC BY 4.0, doi:10.17632/ycy3sy3vj2.1) and the Steam review-histogram and appdetails endpoints (downloaded 18 Nov 2026 by `01_download.py`). Settings: COOLDOWN_DAYS = 42.

**Sample (Checkpoint A):** DLC and mods dropped, and games released on or after 2019-05-01 dropped; see `sample_dropped` in `build_report.json`. Sale windows and the pilot checks use all 1,512 games.

## `game_day.parquet`

One row per game x day, full grid 2019-04-07..2020-08-12 (sample games x 494 days). Key: (appid, date).

| Column | Meaning |
|---|---|
| `appid` | Steam app id |
| `date` | calendar day |
| `list_price` | Mendeley Initialprice (USD); NaN if the day is missing |
| `final_price` | Mendeley Finalprice (USD), price actually charged |
| `discount` | Mendeley Discount (%), clipped below at 0 |
| `on_discount` | discount > 0 |
| `data_error` | Finalprice > Initialprice, Discount > 100 or Discount < 0 (counted in build_report.json) |
| `price_observed` | the day has a price row |
| `spell_id` | discount spell the day belongs to (spells.parquet); NA if not on discount |
| `in_sale_window` | day falls inside a platform-wide sale window (sale_windows.csv) |
| `sale_window_id` | which window; NA outside windows |
| `cooldown_eligible` | 1 if the game's last custom (non-platform) spell ended >= COOLDOWN_DAYS before the day; 1 if no custom spell yet and >= COOLDOWN_DAYS since the first price day; NaN if unknown |
| `players_mean` | mean concurrent players that day (Mendeley player counts); NaN if the game has no player file |
| `players_max` | max concurrent players that day |
| `players_n_obs` | number of player readings that day (288 expected for part1, 24 for part2) |
| `player_source` | part1_5min (top 1,000 apps) or part2_hourly (next 1,000) |

## `game_month.parquet`

One row per game x month, 2019-05..2020-07, for months with at least one price day. Key: (appid, month).

| Column | Meaning |
|---|---|
| `appid` | Steam app id |
| `month` | YYYY-MM |
| `price_avg` | p_jt: mean Finalprice over the observed days in the month |
| `list_price` | mean Initialprice over the observed days |
| `share_days_disc` | share of observed days on discount |
| `max_depth` | max Discount (%) in the month |
| `n_price_days` | observed price days in the month |
| `q_up` | positive reviews written in the month (Steam review histogram) |
| `q_down` | negative reviews written in the month |
| `q_reviews` | q_jt = q_up + q_down; 0 if no rollup for the month |
| `cum_up_prev` | positive reviews from launch to the end of the previous month |
| `cum_all_prev` | all reviews from launch to the end of the previous month |
| `cum_score_prev` | cum_up_prev / cum_all_prev; NaN if no earlier reviews |
| `nest_genre` | nest, definition 1: first listed Steam genre in {Action, Adventure, Indie, Casual, RPG, Strategy, Simulation}, else Other (genre lists are mostly alphabetical) |
| `nest_tag` | nest, definition 2: first of the same labels among the game's user tags (ordered by votes), else Other |
| `publisher` | first listed publisher (Mendeley; Steam appdetails if missing) |
| `metacritic` | Metacritic score from Steam appdetails; NaN if none |
| `age_months` | months from release month to this month (negative before release) |
| `in_sale_month` | any platform sale-window day falls in the month |
| `sale_days_in_month` | number of sale-window days in the month |
| `share_days_cooldown_eligible` | mean of game_day.cooldown_eligible over the month's days (NaN days ignored) |
| `market_size` | M_t: Steam monthly active users for the calendar year (Valve Year in Review: 2019 95M, 2020 120.4M) |
| `n_rivals_{genre,tag}` | games of other publishers in the same nest and month (suffix = nest definition) |
| `n_rivals_disc_{genre,tag}` | of those, games with any discount day in the month |
| `rival_score_sum_{genre,tag}` | sum of rivals' cum_score_prev (missing scores count as 0) |
| `rival_score_mean_{genre,tag}` | mean of rivals' cum_score_prev over rivals with a score |
| `rival_age_mean_{genre,tag}` | mean rival age_months over rivals with a release date |
| `n_own_pub_nest_{genre,tag}` | other games of the same publisher in the same nest and month |

## `spells.parquet`

One row per discount spell (run of consecutive observed days with on_discount; missing days do not split a spell, as in the pilot).

| Column | Meaning |
|---|---|
| `spell_id` | id, matches game_day.spell_id |
| `appid` | Steam app id |
| `start` | first day |
| `end` | last day |
| `days` | end - start + 1 |
| `n_obs_days` | observed days in the spell |
| `depth` | max Discount (%) |
| `list_price` | Initialprice on the first day |
| `starts_in_sale` | start day is in a sale window |
| `touches_sale_pilot` | start or end day is in a sale window (pilot's definition) |
| `overlaps_sale` | any day of the spell is in a sale window |
| `custom` | not overlaps_sale: a publisher-timed discount |
| `days_since_prev_spell` | discount-free days since the game's previous spell; NaN for the first spell |
| `pre14_observed_days` | price-observed days among the 14 days before start |
| `clean` | no discount in the previous 14 days, and all 14 days observed (event-study sample) |
| `clean_pilot` | no discount in the previous 14 days (pilot's rule, allows unobserved days) |
| `left_censored` | spell starts on the game's first price day, so its true start is unknown |

## `players_daily.parquet`

Daily player aggregates for the 1,512 priced games that have a player file, from 2019-03-01. Key: (appid, date).

| Column | Meaning |
|---|---|
| `date` | day (timestamps truncated to the date as given) |
| `players_mean` | mean of the readings |
| `players_max` | max of the readings |
| `n_obs` | readings that day |
| `appid` | Steam app id |
| `player_source` | part1_5min or part2_hourly |
| `obs_per_day_expected` | 288 or 24 |

## `games.parquet`

One row per game: metadata (Mendeley first, Steam appdetails to fill gaps).

| Column | Meaning |
|---|---|
| `appid` | Steam app id |
| `name` | title |
| `type` | app type |
| `freetoplay` | Mendeley free-to-play flag |
| `genres` | genre list, | separated, in listed order |
| `genre_source` | mendeley / appdetails / none |
| `nest_genre` | see game_month.nest_genre |
| `nest_tag` | see game_month.nest_tag |
| `nest_first_listed` | the literal first listed genre |
| `publisher` | first listed publisher |
| `publisher_source` | mendeley / appdetails / none |
| `release_date` | release date |
| `release_source` | mendeley / appdetails / none |
| `metacritic` | Metacritic score |
| `appdetails_ok` | Steam store API returned data (False = delisted) |
| `tags` | first 20 user tags, | separated |

## `sale_windows.csv`

Platform-wide sale windows found from the price data (pilot rule).

| Column | Meaning |
|---|---|
| `sale_window_id` | 1..6 |
| `start` | first day |
| `end` | last day |
| `peak_share` | max share of games discounted |
| `days` | length |
| `name` | Steam sale name |

## `cooldown_gaps.csv`

For every custom spell followed by another spell of the same game: the discount-free gap. Computed on all 1,512 games (evidence for the cool-down rule; the variable is not used as an instrument).

| Column | Meaning |
|---|---|
| `appid` | Steam app id |
| `prev_end` | end of the custom spell |
| `next_start` | start of the next spell |
| `gap_days` | discount-free days in between |
| `next_custom` | the next spell is also custom |
