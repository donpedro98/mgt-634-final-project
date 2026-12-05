# Related literature (step I12, Kevin's request)

The original search was on 2 Dec 2026. This note and the [formatted source](source/related_literature.html) include corrections since the archived PDF. Refresh the PDF before sharing it. WP means working paper. Price data for our 2019–26 comparisons come from [IsThereAnyDeal](https://isthereanydeal.com), used with permission.

## A. Studies that use Steam data

| # | Citation | Data and method | Finding that matters to us | How we differ |
|---|---|---|---|---|
| 1 | Cao, J. & Wang, X. (2024). Endogenous consumer reviews and promotion incentives: Evidence from an online game platform. NUS WP, 17 Jun 2024. **Closest to ours.** | 26,999 Steam games, weekly, 2019–21; sales = SteamSpy estimated owners; DiD around the Summer Sale; structural demand + dynamic pricing | Month after the sale: +0.5% owners, +1.2% reviews, +10.3% recent reviews vs non-discounted games. Price elasticity ≈ −2.2 (coef −0.186 at mean price $11.82). Prices 14% higher without the review effect | Their −2.2 benchmarks our −3.65 (different sales measure and design). We add the top-100 revenue chart, 2019–26 daily prices, the 2022 cool-down experiment, a within-genre stealing test |
| 2 | Choi, H. S. & Chen, C. (2019). The effects of discount pricing and bundling on the sales of game as a service. *J. Electronic Commerce Research* 20(1), 21–34 | ~5,570 Steam GaaS apps (SteamSpy/SteamDB); panel regressions | Discounts and bundles raise daily sales; weaker when more rivals are on sale | Causal designs (event study, IV); nested logit asks about within-genre stealing (λ ≈ 0) |
| 3 | Jeong, S., Cho, S. & Chung, M. (2026, online 3 March 2026). [Cross-Platform Spillover Effect of Promotion: Evidence from the PC Game Market](https://doi.org/10.1177/10591478261421045). *Production and Operations Management* 35(8), 3002–3022 | Synthetic control for Epic giveaways | Estimated Steam sales of the same games rose 59.2% **during the giveaway week** | A precedent for synthetic control. The estimate covers a concurrent cross-store effect. |
| 4 | Reimers, I., Riedl, C. & Waldfogel, J. (2025). Information and the welfare benefits from differentiated products. NBER WP 33401 | Steam playtime, 50,000 consumers, 100 games | >10% of purchases appear regretted; fully informed buyers get 90% of playtime for 40% of spending | Discount buyers may rarely play or review, so review-based measures may undercount discount sales |
| 5 | Murrian, R., Raschky, P. A. & Ackermann, K. (2024). Friends, key players and the adoption and use of experience goods. arXiv:2409.14351 (WP) | 108M Steam users' friendships and ownership; IV from second-degree friends' timing | Strong same-week peer effects in buying | A channel inside our discount lift that we don't separate |
| 6 | Lin, D., Bezemer, C.-P., Zou, Y. & Hassan, A. E. (2019, online 15 June 2018). An empirical study of game reviews on the Steam platform. *Empirical Software Engineering*. [24(1), 170–207](https://doi.org/10.1007/s10664-018-9627-4) | Reviews of 6,224 Steam games vs mobile-app reviews | Background on how Steam reviews arrive (an unverified press figure was dropped) | We use review counts only as a monthly sales stand-in |

## B. Video-game pricing and demand

| # | Citation | Data and method | Finding that matters to us | How we differ |
|---|---|---|---|---|
| 7 | Nair, H. (2007). Intertemporal price discrimination with forward-looking consumers: console video-games. *QME* 5(3), 239–292 | US console games; dynamic demand + forward-looking firm | Buyers wait for price drops; ignoring it is costly | Our demand is static: caveat for Models 3–4 |
| 8 | Liu, H. (2010). Dynamics of pricing in the video game console market: Skimming or penetration? *JMR* 47(3), 428–443 | N64 vs PlayStation; dynamic oligopoly with network effects | Today's price builds tomorrow's base | Our 4-month payoff (Model 2) captures part of this |
| 9 | Haviv, A., Huang, Y. & Li, N. (2020). Intertemporal demand spillover effects on video game platforms. *Management Science* 66(10), 4788–4807 | Console games; natural experiment from exclusive releases | +1% platform sales → +0.153% other games' sales next month (habit-like) | Related: positive cross-game spillovers over time; our nested logit finds little evidence of extra within-genre substitution (λ ≈ 0) |
| 10 | Ishihara, M. & Ching, A. T. (2019). Dynamic demand for new and used durable goods without physical depreciation: Japanese video games. *Marketing Science* 38(3), 392–416 | 20 games, Japan 2004–08; dynamic structural | Satiation; lower new-game prices raise profits | No resale on Steam; satiation fits our fatigue result (Model 6) |
| 11 | Ghose, A. & Han, S. P. (2014). Estimating demand for mobile applications in the new economy. *Management Science* 60(6), 1470–1488 | US App Store + Google Play, 4 months; structural demand | Revenue-maximizing discount ≈ 50% on paid apps | Benchmark for our optimal discount (Model 4) |
| 12 | Li, M., Huang, Y. & Sinha, A. (2020). Data-driven promotion planning for paid mobile applications. *ISR* 31(3), 1007–1029 | App sales; demand model, then longest-path promotion planning | Promotions work directly and through rank, which persists after the promotion; shorter, more frequent promotions ≈ +10% lifetime revenue | Precedent for the planned dynamic discount optimization |

## C. Methods we borrow

| # | Citation | Data and method | Finding that matters to us | How we differ |
|---|---|---|---|---|
| 13 | Chevalier, J. & Goolsbee, A. (2003). Measuring prices and price competition online: Amazon.com and BarnesandNoble.com. *QME* 1(2), 203–222 | ~20,000 books; sales ranks as quantity | Ranks can stand in for quantity and give elasticities | Precedent for our top-100 chart measure (Kevin's sales preference) |
| 14 | Garg, R. & Telang, R. (2013). Inferring app demand from publicly available data. *MIS Quarterly* 37(4), 1253–1264 | App Store ranks; rank→downloads from public data | #1 paid iPhone app ≈ 150× rank 200 | Template for the ranks-to-units conversion |
| 15 | Liebowitz, S. J. & Zentner, A. (2024). The challenges of using ranks to estimate sales. *JEMS* 33(1), 3–24 | Book sales; linear vs nonlinear rank–sales fits | Log-rank/log-sales is curved; linear fits can badly mis-estimate; a simple nonlinear form helps | Fit a curved rank–sales relationship |
| 16 | Berry, S. T. (1994). Estimating discrete-choice models of product differentiation. *RAND J. Econ.* 25(2), 242–262 | Method | Share inversion → linear IV for logit / nested logit | Used in Model 7 and the Iteration 1 logit |
| 17 | Dana, J. D., Jr. & Williams, K. R. (2022). Intertemporal price discrimination in sequential quantity-price games. *Marketing Science* 41(5), 966–981 | Theory: capacity, then prices over advance-purchase periods | Competition can prevent intertemporal price discrimination when demand gets less elastic; inventory controls can restore it | Frame for Steam's sale calendar and Valve's rules (Model 5) |
| 18 | Hendel, I. & Nevo, A. (2006). Measuring the implications of sales and consumer inventory behavior. *Econometrica* 74(6), 1637–1673 | Household scanner data; dynamic stockpiling model | Static models overstate own-price elasticities ~30% | If buyers wait for sales, our static model likely overstates price sensitivity. The size of that bias on Steam is uncertain. |
| 19 | Cao, Z., Hui, K.-L. & Xu, H. (2018). When discounts hurt sales: The case of daily-deal markets. *ISR* 29(3), 567–591 | 19,978 Groupon deals + lab experiment | Very deep discounts lower sales (quality signal) | Second mechanism for our fatigue result (Model 6) |

## D. Data

| # | Source | Why it matters |
|---|---|---|
| 20 | Wannigamage, D., Barlow, M., Lakshika, E. & Kasmarik, K. (2020). Steam games dataset: Player count history, price history and data about games. Mendeley Data v1, 17 Aug 2020, doi:10.17632/ycy3sy3vj2.1 | Our Iteration 1 data; CC BY 4.0 requires credit on the data slide and README |

**Measurement warning (industry sources, not peer reviewed):** Steam added a review prompt at the end of October 2019. GameDiscoverCo's NB-number survey of 237 games (S. Carless, 3 Aug 2020) reports average sales per review of 81 for games launched before 2017, 57 for 2019 launches and 41 for 2020 launches (medians 74, 51, 38; overall 63 / 58); the same post cites Jake Birkett's 2018 survey at 82 (median 77). Gamalytic (Jul 2023) says the prompt halved the ratio. Review counts are therefore not a constant stand-in for sales across 2019–2026; fixed effects and short event windows limit the damage, but cross-year comparisons are exposed.

**Found, not yet read:** Tudón, J. (2022). Distilling network effects from Steam. *QME* 20, 293–312, doi:10.1007/s11129-022-09254-5. Di Lizia, A. (2024). Social influence in online reviews: Evidence from the Steam store. Warwick Economics Research Paper 1505.
