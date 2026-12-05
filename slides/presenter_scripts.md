# Presenter scripts

*Do Steam discounts pay off? · Team Rocket · MGT 634 · Thursday 10 December 2026, 10:05 am*

One page per presenter. Each script covers that person's two slides and runs about two and a half minutes at a slow pace (about 310 words at 125 words a minute); the five scripts make the 15-minute talk, leaving 5 minutes for questions. Say it in your own words, but keep the numbers as written. Every number comes from the deck and its speaker notes.

## Don-Pedro · Slides 1–2 · Opening; how we measure sales

**Script**

Good morning. We're Team Rocket: Megan, Conor, Danny, Jacob, and I'm Don-Pedro.

Our question is one every publisher on Steam faces several times a year: how deep should a discount be, and how often? And for Valve, which sets the rules: should it change how long publishers must wait between sales?

Steam doesn't publish sales, so we built our own picture. We mapped 3,673 games and got daily price histories for 3,648 of them from IsThereAnyDeal. We matched those prices to Steam's weekly top-100 revenue chart and to monthly review counts, from 2019 to 2026.

Three numbers sum up what we found. First, discounts sell: during a publisher's own sale, the chance a game makes the weekly top 100 rises by 19 percentage points compared with similar games not on sale. Second, buyers are price-sensitive: our main elasticity is minus 3.65, so a 1% lower price goes with about 3.7% more reviews. Third, depth: our main model favors about 43% off, and up to 58% if fatigue is weaker, against the 67% that is typical today.

**[Slide 2]** How do we measure sales without sales data? We use two public signals. Reviews come from people who own the game, so monthly reviews times the average price gives us a revenue proxy. And Steam's weekly top-sellers chart ranks games by revenue.

To link the two, we borrowed a method from research on Amazon book ranks. For 47 games that stayed on the chart every week of a month, 401 game-months in all, we asked: when the same game ranks higher, how much more revenue does our proxy show? About 0.39% more for each 1% better rank, so rank 11 earns roughly twice what rank 69 does. App-store research finds a steeper slope, about 0.95, so we carry both values through as a low and a high case.

With that conversion in hand, Megan will show whether discounts actually sell.

**Numbers to remember**

- +19 percentage points: chance of a top-100 week during a publisher's own sale (slide 1)
- −3.65: price elasticity from monthly reviews (slide 1)
- b = 0.39 (0.95 as the steep case): rank 11 earns about twice rank 69 (slide 2)

**Likely questions**

- *Why reviews and not real sales?* No public source has sales by game and month. Slide 9 checks reviews against developers' published sales: they move in the same direction.
- *Is 43% a recommendation?* It's the discount we'd test first; slide 10 frames it as a test.
- *Why only 47 games?* A monthly rank needs a game on the chart all month, and few are. The slope is then applied to the wider sample.

**Careful wording:** Say “19 percentage points,” not “19%.”

## Megan · Slides 3–4 · Do discounts sell? Do they pay off?

**Script**

Do discounts sell? We used an event study: 7,267 discounts that publishers chose themselves, each compared with games not discounted in the same eleven weeks, so whatever else was happening on Steam cancels out.

The highlighted row is the headline. In the first two weeks of a publisher's sale, the chance of a top-100 week rises by 19 percentage points against those comparison games. The week before, that chance was under 8%, so it's a big jump. Steam-wide sales show a smaller rise, about 12 points, because many games are on sale at once.

The chart turns ranks into estimated units sold: they rise 76 to 94% during the sale. But the grey line is price, down 39%. Units rise mostly because price fell, so the chart implies a revenue gain during the sale of only 7 to 18%.

**[Slide 4]** Selling more during a sale doesn't mean it paid off. Some buyers would have paid full price, and a sale can pull purchases forward. So we add up the revenue change over four months, the sale month and the three after, in months of normal revenue.

We only see posted prices, so we use two price assumptions: the dark dots use the month's average posted price, the blue squares the price after its largest discount. The answer flips depending on which we use, and we don't have the receipts to settle it.

Our headline, on the right, is a Poisson model that keeps zero-review months and leaves out games known to be under six months old. It gives plus 0.97 months under the average price and minus 0.83 under the discounted price. On all games it shows losses either way, because a few new hits, whose reviews fall after launch, dominate it. We chose the six-month cutoff after seeing that, so we show both.

So whether a discount pays depends on what buyers actually pay, and on costs we can't see. Conor will show how price-sensitive buyers are.

**Numbers to remember**

- +19.0 percentage points; +12.4 for Steam-wide sales (slide 3)
- Units +76% to +94%, but price −39%, so revenue +7% to +18% during the sale (slide 3)
- Four-month payoff +0.97 / −0.83 months of revenue (six-month cutoff); −2.08 / −2.62 on all games (slide 4)

**Likely questions**

- *Isn't this just publishers discounting at good times?* Partly possible. When Valve's rule set the timing, the lift is still +14.6 points; against an earlier baseline it's +18.1.
- *So do discounts pay off?* We can't sign it: it depends on the prices buyers paid. Publishers have the transaction data to settle it.
- *Why choose the cutoff after seeing the results?* New releases' natural post-launch decline drove the all-games result. We label the cutoff exploratory and show the pre-registered result next to it.

**Careful wording:** Don't say “discounts raise revenue 76–94%”: that range is units.

## Conor · Slides 5–6 · Price sensitivity; choosing a discount

**Script**

How price-sensitive are Steam buyers? An elasticity is the percentage change in sales for a 1% price change. Watch the dotted line at minus 1. Left of it, a small price cut could bring in more money during the sale, if price alone explains the extra purchases. But a sale also gets the game noticed.

Publishers don't cut prices at random, so we use discount timing as an instrument, keeping only price changes from the discount calendar. We chose this method in advance.

The headline, in blue, is minus 3.65 from monthly reviews: a 1% lower price goes with about 3.7% more reviews. The other review estimates run from minus 2.25 to minus 3.21. The grey one, minus 0.20, includes all games, and new launches make it unstable. The diamonds, minus 1.12 to minus 2.55, come from the chart: we estimate copies sold by dividing revenue by price, so if revenue stays the same, a lower price automatically gives us more estimated copies.

**[Slide 6]** How deep should a discount be? A one-sale model says keep cutting until the elasticity reaches minus 1: 67% off, about what publishers do today, the dotted line.

Model A, the black curve, chooses depth, length and gap together within Steam's rules. It assumes a deep discount weakens the next one, lifts fade within a sale, and sales dip beforehand. It picks 43% off for 14 days, then 34 days off, about 22% more annual revenue than today's typical 67% off for 7 days, then 31 off. With the weaker fatigue the review data suggest, it moves to 58%.

Model B, our robustness check, keeps 7 days on and 31 off, leaves out fatigue, and lands at 44%, or 33% with the Poisson elasticity.

Both main models suggest testing a smaller discount. But if a big sale doesn't weaken the next one, model A gets close to today's usual 67%. Jacob will show us what happens after a sale.

**Numbers to remember**

- −3.65 headline elasticity; −3.21 with the current month alone (slide 5)
- Model A: 43% off for 14 days, then 34 off; 43–58% across fatigue estimates; +22% (slide 6)
- Model B: 44%, or 33% with the Poisson elasticity (slide 6)

**Likely questions**

- *What exactly is the instrument?* Indicators for the month a discount starts and the month after.
- *Is +22% realistic?* It's a model projection from changing the whole schedule, before costs. Compare policies, not the curves' heights.
- *Why do the two models agree?* For different reasons: A through fatigue, B because a 7-day sale moves the month's average price only a little. Reassuring, but not proof.

**Careful wording:** Say “model A favors 43%,” not “the optimal discount is 43%.”

## Jacob · Slides 7–8 · Discount fatigue; Valve's rule change

**Script**

Discount fatigue is the idea that each discount makes the next one less effective: buyers who wanted the game have already bought it, and others learn to wait. We looked at 22,207 sales and asked what predicts a bigger or smaller lift in the chance of a top-100 week.

Two things stand out. First, the previous sale's depth: every 10 points deeper last time predicts a lift about 3 percentage points smaller this time. The average lift is 9.5 points, so that's about a third. Second, the gap: going from 30 to 60 days between sales predicts a lift about 5 points bigger. The number of recent sales shows no consistent penalty, and monthly reviews, in the third column, point the same way on depth, less precisely.

These are associations, not experiments. Publishers may run sales closer together when demand is already weak, which would produce the same pattern. That's why Conor showed the answer under weaker fatigue.

**[Slide 8]** Valve sets a minimum wait between a game's discounts. On 28 March 2022 it cut that wait from 42 days to 28. The dark line, discounts starting right at the old 42-day limit, was common before and almost vanished after. The light blue line, at 28 days, spiked right after the change, and the 30-day line took over later. Publishers clearly time their sales to the rule.

Did constrained games then discount more often? We compared 154 games the old rule held back with 1,308 other games, a year either side. New custom sales show essentially no relative change, and neither do days on sale. Chart weeks and our revenue proxy rose for the constrained games, but the groups were already on different paths before the change, so we can't credit the rule.

The clear finding is timing, not frequency. Danny will take us through how confident we are.

**Numbers to remember**

- −3.0 percentage points per 10 points of prior depth, against a 9.5-point average lift (slide 7)
- +5.2 points when the gap goes from 30 to 60 days (slide 7)
- 154 constrained vs 1,308 other games; new custom sales −0.001 (slide 8)

**Likely questions**

- *Is fatigue causal?* Not established. Fading games may get deeper, closer sales; slide 6 shows how much the answer depends on it.
- *Why not credit the rule with the revenue rise?* The pre-trend tests reject for every outcome (p < 0.03): the groups were diverging before March 2022.

**Careful wording:** Don't say “the rule change raised revenue”; say “no clear relative change in frequency.”

## Danny · Slides 9–10 · Uncertainty; recommendations

**Script**

Before the recommendations, here's how much weight each result can bear: six places we could be wrong, what we checked, and what's still open.

Rows one and two: do discounts sell? When Valve's rule set the timing, or with an earlier baseline, the chart lift is still 14.6 and 18.1 points against 19 overall, so the direction is solid. The size is less certain: units rise 76 to 94%, but that rests on our rank conversion and on counting off-chart weeks at rank 101.

Rows three and four: do discounts pay? The payoff moves with the baseline and with which games we include. With the age cutoff it runs from minus 0.83 to plus 0.97 months, and we chose that cutoff after seeing results, so the sign is open.

Rows five and six: our two instruments disagree somewhat, but the current month alone still gives minus 3.21. Across a thousand re-estimates of model A, the central 95% of best depths lies between 39 and 50%; the bigger risk is the fatigue assumption. And developers' published sales agree on direction in every usable case.

**[Slide 10]** So what should a publisher do? Treat our numbers as a test plan. One: track chart lift. Two: test 43% off against the usual 67%. Three: vary the gap; model A favors 34 days off, up to 53 if fatigue is weaker. Four: judge it on four-month revenue, where we're least certain.

For Valve: the 2022 cut shifted timing, not relative frequency, and in model A the 30-day minimum binds in only 167 of 1,000 draws, so another cut is unlikely to help much. Judge any rule change on total store revenue, since one game's climb can be another's fall.

Our bottom line: test 43% off for 14 days and track revenue through the next sale. Thank you; we're happy to take questions.

**Numbers to remember**

- +14.6 (rule-timed) and +18.1 (earlier baseline) against +19.0 overall (slide 9)
- 39–50%: central 95% bootstrap interval for model A's depth, versus 43–58% across fatigue assumptions (slides 9–10)
- 167 of 1,000 draws where the 30-day minimum binds (slide 10)

**Likely questions**

- *What's the difference between 39–50% and 43–58%?* The first is sampling noise; the second changes an assumption about fatigue. Assumptions move the answer more.
- *What one piece of data would help most?* Transaction data from a publisher: prices paid, units and revenue around discounts.
- *Does this apply to every game?* No. By price tier, model A gives 36% under $10, 58% for $10–20 and 43% for $20 and up.

**Careful wording:** Say “robust in direction, uncertain in size,” not “all results are robust.”

## Hard questions for anyone

- *Is any of this causal?* The chart lift holds when Valve's rule set the timing, and the elasticity uses discount timing as an instrument. Fatigue and the Valve-rule results are associations.
- *Does a discount just steal sales from other games?* We can't rule it out: the nested logit fails its own check (slide 14). That's why Valve should judge rules on total store revenue.
- *Why not profit?* We don't see costs or the prices buyers actually paid, so we stop at revenue.
