# Polymarket BTC Up/Down bots: the models that work so far

A write-up for an outside review. It covers what the markets are, how the
bots are tested, the shared price model, and then every bot that is in
profit: what it does, its exact settings, its results, and what we know
about when it wins and loses. At the end are the bots in test right now and
the ones we tried and dropped, because the failures say as much as the
winners.

All numbers are **paper trading**. Each bot trades against the live
Polymarket order book with a simulated balance. No real money is at stake.
The period is **17 Dec 2026 16:12 UTC to 19 Dec 2026 09:05 UTC (about 41
hours)** unless a section says otherwise. That is short, so read every
result as "promising" and not "proven".

---

## 1. The markets

Polymarket lists a new **"Bitcoin Up or Down"** market every 5 minutes (and
every 15 minutes, on a separate series). Each market has two tokens, **Up**
and **Down**:

- The **price to beat (K)** is the Chainlink BTC/USD **60-second average
  (TWAP)** at the start of the window.
- The market resolves **Up** if the 60 s TWAP at the end is at or above K,
  and **Down** otherwise.
- The winning token pays **$1**, the losing one $0. Prices trade between
  1c and 99c and read as the market's probability.
- Polymarket publishes the official K about 22 s into the window, and the
  final price at resolution.

**Fees.** Buying at the ask (a *taker* order) costs
`fee per share = 0.05 × p × (1 − p)`, where p is the price. That is 1.25c at
50c and 0.45c at 90c. Posting a bid that waits for a seller (a *maker*
order) pays no fee. Maker rebates exist, but only above about $200k of
30-day volume, so they are **0 for us** and not counted. Liquidity rewards
are not modelled either.

**Taker delay.** Polymarket holds taker orders on crypto markets for a short
delay before matching them, so makers can pull stale quotes. It was 150 ms.
The changelog planned 100 ms from 18 Dec 15:00 UTC, and the simulator uses
100 ms from then. If the change happened later, taker results after 18 Dec
are very slightly flattering.

---

## 2. How the bots are tested

- A server records every order-book update and trade of the BTC 5m/15m
  markets, plus BTC prices from Coinbase, Binance and Chainlink (via a data
  provider), once a second or faster.
- The **paper engine** runs all the bots together on that live stream. When
  a bot sends an order, the engine:
  - fills it against the real book as it stands after the taker delay
    (takers), or queues it behind the real resting size at its price level
    (makers);
  - charges the real fee;
  - pays out at the real resolution.
- Every decision is logged, including every reason a bot did *not* trade
  ("holds"). That is how we diagnose bots.
- **Competition is modelled, not ignored.** A taker order only gets the
  shares still on offer when it reaches the book after the taker delay plus
  our feed lag (p50 ~30 ms, p90 ~0.3–0.7 s from the server); anyone who took
  them first in the real tape wins the race. A maker bid joins the back of
  the queue at its price and is only filled after the real size ahead of it
  has traded.
- **Data-quality gates.** Bots don't trade on a book older than 2 s, and sit
  out during feed gaps (the exchange's websocket drops or lags by several
  seconds a few times an hour). A bot that bought on a stale book in an
  early version looked very profitable; that was an artefact and was fixed.
- The bots are small enough that we assume they don't move the market.
  For the $20–$60 bots that's realistic. For l1b ($150 into 90c+ books with
  thousands of shares on offer) it's still fine.
- The bots restart now and then for upgrades, roughly every few hours. Each
  bot's line continues across restarts. A restart drops positions that
  haven't settled, which costs a little.

**Columns in the result tables:**
- **Net**: profit after fees.
- **Trading**: payout minus cost of shares, before fees.
- **Windows**: windows in which the bot held a position.
- **Win %**: share of those windows with a profit.
- **Worst**: the worst single window.
- **Max DD**: the largest fall from a peak in cumulative profit.
- **Capital**: total money spent on buys, counting each buy (money is
  re-used across windows).
- **ROI**: net divided by capital, i.e. profit per dollar traded.

---

## 3. The shared price model (used by a1*, s*, l*, m*)

Most bots price the market with the same model:

1. **Reference price.** Chainlink BTC/USD spot, the same feed that settles
   the market. If it goes stale, Coinbase/Binance stand in.
2. **What has to happen.** The market settles on the 60 s average at the
   end against K. With r seconds left:
   - more than 60 s out, the final average is modelled as normal around the
     current price, with variance `σ² · (r − 60 + 20)`;
   - inside the last minute, the part of the average already elapsed is
     fixed and the rest has variance `σ² · r³ / (3 · 60²)`.
   So the result "locks in" quickly in the last minute.
3. **Volatility σ** blends the 60 s and 300 s realised volatility of the
   one-second price tape, with a floor of 1.5e-5 per √s.
4. **P(Up)** is the probability that the final average ends ≥ K. Before
   the official K is out, the bot uses its own TWAP estimate and widens
   the uncertainty.
5. **Mixing in the order book** (`mkt_w`). Away from the close the book's
   mid-price forecasts as well as the model, and where they disagree the
   book was right more often. A bot that buys wherever the model alone is
   above the ask ends up buying the model's mistakes. So most bots blend:
   `logit q = (1 − w)·logit(model) + w·logit(book mid)`. The book's weight w
   fades to 0 over the last 60 s, where the model is better.

**Edge** = `q − ask − fee`, i.e. the expected profit per share after the
fee. A taker bot buys when the edge is at least `edge_min`.

---

## 4. The bots that are in profit

Sorted by net profit.

| bot | family | net | trading | fees | windows | win % | worst | max DD | buys | capital | ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|
| a1fav | model taker | **+$837.66** | +$1,303.14 | $483.69 | 448 | 64% | −$61.46 | $730.10 | 1,386 | $27,354 | 3.1% |
| a1 | model taker | +$329.48 | +$862.71 | $555.54 | 466 | 60% | −$62.55 | $705.61 | 1,559 | $29,060 | 1.1% |
| a1fe | model taker | +$279.54 | +$551.81 | $279.11 | 275 | 67% | −$61.55 | $483.01 | 1,218 | $16,084 | 1.7% |
| s1 | late, confident | +$235.32 | +$254.88 | $19.62 | 140 | **94%** | −$20.25 | $37.34 | 143 | $2,840 | **8.3%** |
| a1ff | model taker | +$221.17 | +$506.38 | $293.21 | 275 | 64% | −$61.51 | $545.02 | 835 | $16,548 | 1.3% |
| s3 | late, confident | +$210.52 | +$247.47 | $37.68 | 166 | 84% | −$20.38 | $70.96 | 174 | $3,418 | 6.2% |
| l1b | lock | +$154.83 | +$162.82 | $7.99 | 76 | **100%** | +$1.44 | $0 | 79 | $11,408 | 1.4% |
| s2 | late, confident | +$117.37 | +$126.78 | $9.41 | 96 | 96% | −$20.15 | $29.39 | 101 | $1,929 | 6.1% |
| f4e | momentum | +$68.22 | +$72.23 | $4.01 | 23 | 96% | −$20.43 | $20.43 | 25 | $464 | 14.7% |
| l3 | lock | +$64.24 | +$70.10 | $5.85 | 117 | 99% | −$50.02 | $50.02 | 131 | $5,856 | 1.1% |
| f1sx | momentum | +$60.57 | +$63.55 | $2.98 | 10 | 90% | −$20.28 | $20.28 | 11 | $190 | 31.8% |
| m1one | model maker | +$52.59 | +$52.59 | $0 | 281 | 60% | −$57.70 | $287.80 | 1,393 | $9,829 | 0.5% |
| l1 | lock | +$51.76 | +$54.43 | $2.67 | 76 | 100% | +$0.48 | $0 | 82 | $3,803 | 1.4% |
| l2 | lock | +$25.31 | +$29.22 | $3.91 | 91 | 99% | −$50.05 | $50.05 | 96 | $4,554 | 0.6% |

The bots started at different times:
- a1, a1fav, m1: 17 Dec 16:15 UTC.
- a1fe, a1ff, m1one: 18 Dec 08:20.
- s1–s3, l1–l3, l1b: 18 Dec 16:48–17:03.

So per hour, the s and l bots are doing better than the totals suggest.

### 4.1 a1fav: the main candidate

**What it does.** A 5-minute model taker. Several times a second it computes
P(Up) as in section 3, blended 50/50 with the book. For each side it takes
the edge `q − ask − fee` and buys the better side if:
- the edge is at least **3c**;
- the ask is between **50c and 80c**, i.e. it only buys the favourite, and
  not a heavy one;
- the book is no older than 2 s;
- at least 2 s remain;
- at least 1.5 s have passed since its last buy.

Its limit price still leaves 3c of edge after the fee. It holds every
position to settlement and never sells.

**Sizing.** Quarter-Kelly on a $1,000 bankroll:
`fraction = (q − p − fee) / (1 − p)`, times 0.25. It is capped at **$25 per
order and $60 per window**.

**Exact settings.** These differ from a1 only in min_price/max_price:

```
series 5m, edge_min 0.03, min_price 0.5, max_price 0.8,
mkt_w 0.5, mkt_w_fade_s 60, mkt_max_spread 0.05,
kelly_frac 0.25, bankroll 1000, size_mode kelly,
max_order_usd 25, max_window_usd 60, cooldown_ms 1500,
stop_before_end_s 2, max_book_age_ms 2000, fee_rate 0.05,
sigma_floor 1.5e-5, twap_err0 8, need_official_k 0
```

**Results.** Net **+$837.66** over 448 windows, 64% of them profitable. It
paid $483.69 in fees on $27,354 of buys, for 3.1% net per dollar traded.
- Peak: about +$1,020 on 18 Dec 18:00 UTC.
- Max drawdown: $730.

**Where it came from.** On 17 Dec we split a1's first 1,703 buys by entry
price:
- buys under 40c (underdogs) lost in nearly every bot we ran (−$1,535 for a1
  alone);
- a1's buys at 50–80c made +$1,164 over 1,007 buys (per-window t ≈ 1.35);
- a1 as a whole made +$276 before fees and paid $860 in fees.

Restricting a1 to 50–80c roughly tripled its profit per dollar since then.

**The model's probability is not well calibrated.** Over the first 170
windows, a1fav buys where the model said 60–70% won 71%, but buys where it
said 70–80% won only 66%. The market's ask was the better-calibrated number.
That is also why full Kelly sizing on the model's probability would be a
mistake, and why sizing tests (4.3) matter.

**When it wins and loses** (the most useful part for a reviewer):
- **Trending vs choppy.** It wins when the market trends and loses in
  chop. Over 17–18 Dec it made +$1,060 in stretches where the side leading
  60 s into a window went on to win at least 2 of 3 times (over the last 12
  windows), and −$740 in the rest. But a bot that only traded in
  "trending" stretches (a1fr, section 6) failed out of sample: overnight,
  the windows it skipped did better than the ones it traded. So
  "trending recently" does not predict the next window.
- **Morning UTC.** At 07:00–11:00 UTC it lost on both days we have:
  −$622 over 57 windows (−$10.9 per window), against +$1,434 in all other
  hours (+$3.7 per window). Only two mornings, so this may be chance; a1fq
  (section 5) tests it.
- **Volatility.** Its buys when BTC's 5-minute volatility was high made
  about +16% each, against +1.2% overall. a1fv8/a1fv10 (section 5) test
  this.
- **Edge size doesn't predict wins.** A buy with 8c of model edge is no
  more likely to win than one with 3c. Its profit comes from the price
  filter and the timing, not from trusting the model more when it shouts.
- **Last two minutes.** Buys with two minutes or less left won 80–92% of
  the time.

### 4.2 a1: the unfiltered original

The same bot with min_price 0.03 / max_price 0.97, so it buys any side the
model likes. Net **+$329.48** on more volume ($29,060). Its trading profit
(+$862.71) is good, but fees ($555.54) take two thirds of it. The cheap
underdog buys and the expensive 85c+ buys are where a1fav's filter removes
its losses.

### 4.3 a1fe and a1ff: a1fav with different sizing

Both use a1fav's exact rules with a different bet size:
- **a1ff:** a flat **$20** per buy.
- **a1fe:** sized by edge. **$10** at the minimum edge (3c), rising linearly
  to **$30** at 8c of edge and above.

| | net, full period | win % | max DD | ROI |
|---|---|---|---|---|
| a1fe (by edge) | +$279.54 | 67% | $483 | 1.7% |
| a1ff (flat $20) | +$221.17 | 64% | $545 | 1.3% |

Over the same hours (18 Dec 08:20 to 19 Dec ~08:10 UTC, 267 windows each):

| sizing | net |
|---|---|
| a1fav, quarter-Kelly | +$376 |
| a1fe, by edge | +$296 |
| a1ff, flat $20 | +$187 |

So Kelly did best, then sizing by edge, then flat sizing. Kelly also bets
more when the edge is bigger. Edge doesn't predict *wins*, so the gain
probably comes from smaller bets on thin-edge buys losing less when they
lose.

### 4.4 s1, s2, s3: late, confident, small

**What they do.** The same model and buying logic as a1, but:
- **only late in the window**;
- **only on the exact price to beat** (the official number or Chainlink's
  own TWAP, never our estimate);
- **only favourites at high prices**;
- **one flat $20 buy per window.**

| | buys only in the last | ask range | edge_min | book weight |
|---|---|---|---|---|
| s1 | 150 s | 80–95c | 3c | 0.5 |
| s2 | 90 s | 85–97c | 2c | 0.5 |
| s3 | 240 s | 70–90c | 5c | 0.3 |

All three: `need_exact_k 1, size_mode flat, max_order_usd 20,
max_window_usd 20`.

**Results.**
- s1: +$235 over 140 windows, **94% won**, worst window −$20, max drawdown
  $37.
- s2: +$117, 96% won, max drawdown $29.
- s3: +$211, 84% won, max drawdown $71.
- ROI is 6–8% per dollar traded, versus 1–3% for the a1 family.

**Why they work.** Late in a 5-minute window most of the settling average
is either fixed already or close, so the model is much sharper than the
book there. The book still prices some favourites at 80–90c when the model
says 95%+. One flat buy per window caps the downside at the $20 stake.

**Risk.** A loss costs the whole $20 stake, while a win at 90c pays about
$2. s1 can absorb one loss per ~10 wins and still profit. So far it has
lost 9 of 140.

**Correlation.** The s bots are unrelated to the a1 family hour by hour:
correlation with a1fav is −0.11 to +0.28. That makes them good partners
for a portfolio, but they are small.

### 4.5 l1, l1b, l2, l3: the lock takers

**What they do.** They buy the leader only when the window is all but
decided:
- With 20–120 s left, compute `z = |expected final average − K| / sd`,
  i.e. how many standard deviations the result is from flipping.
- If z ≥ `z_min`, the ask is 90–99c, Chainlink is fresh (≤ 3 s), and the
  exchanges' live nowcast agrees on the side, buy the leader **once**, flat.

| | z_min | sd | size per buy |
|---|---|---|---|
| l1 | 3.5 | model sd | $50 |
| l1b | 3.5 | model sd | **$150** |
| l2 | 3.0 | robust: the largest of the 10/60/300 s volatilities | $50 |
| l3 | 3.0 | model sd | $50 |

**Why.** In the first 292 windows of live data, every window with z ≥ 3.5
in that time slot was won by the leader (90 of 90). With z ≥ 3, it lost
once in 151.

**Results.**
- l1 and l1b: **100% won** (76 windows each), no drawdown at all.
  - l1: +$51.76.
  - l1b: +$154.83 on $11,408 traded, 1.4% per buy.
- l3 (z ≥ 3): 99% won. Its one loss cost −$50, which wiped out the profit
  of about 50 wins. Net +$64.
- l2 (z ≥ 3, robust sd): 99% won, one −$50 loss, net +$25.

**Risk.** Each win earns about 1.4%, while a loss costs about 100%. So
one loss erases roughly 70 wins. l1/l1b haven't had one yet. The stricter
z ≥ 3.5 has been worth it so far: the z ≥ 3 versions each took the one
loss.

### 4.6 m1one: the maker version of a1fav

**What it does.** It posts **post-only bids** on both Up and Down at the
blended model price minus **3c**, 20 shares each, only between 50c and
80c, and waits for sellers. It pays no fee.
- It moves its bid when the model moves by a tick (at most every 500 ms).
- It skews its prices against inventory it already holds.
- It holds at most 60 shares and $60 per window.
- It pulls its bids 20 s before the close, and for 3 s when BTC jumps $25.
- **The m1one twist (`one_side 1`):** once one side fills in a window, it
  stops bidding the other side.

**Results.** Net **+$52.59** over 281 windows, all 1,393 fills as maker, no
fees.

**Why one side matters.** Plain m1 (both sides) lost: −$47.78 over 460
windows. Its live data showed that windows where it got filled on both
sides lost about $900, and windows filled on one side made about $950.
Getting filled on both sides means the price crossed back and forth, i.e.
chop.

**The maker problem.** Sellers tend to hit a resting bid just before the
price falls ("adverse selection"). m1one's profit per dollar (0.5%) is far
below a1fav's (3.1%), even with no fees. m1 and a1fav share the model, so
they win and lose together (hourly correlation 0.78).

### 4.7 f4e and f1sx: momentum, rare trades

These come from public write-ups of 5m/15m bots. They ignore the model and
buy the side that BTC (on Binance) has moved toward:

- **f4e:** 5m window, **240–280 s** in:
  - BTC has moved **≥ 5 bp** from the price to beat;
  - the Polymarket favourite agrees with the move;
  - the ask is **60–90c**;
  - $20 per buy, up to 3 attempts 3 s apart.
  - Result: +$68 over 23 windows, 96% won.
- **f1sx:** 5m window, **160–240 s** in:
  - BTC has moved **≥ 10 bp** from the price to beat;
  - the ask is **35–72c**;
  - $20 per buy.
  - Result: +$61 over 10 windows, 90% won.

Both trade rarely (fewer than 25 windows in 41 hours), so the results are
thin. f4e grew out of f4, which tried the last 5–15 s and almost never
traded: by then the leader's side usually has no sellers left below 99c.

---

## 5. Variations in test right now (started 19 Dec, no results yet)

All four are a1fav's exact settings plus one change, each testing one of
the patterns in 4.1:

| bot | change | tests |
|---|---|---|
| a1fq | no buys 07:00–11:00 UTC | the morning losses |
| a1feq | a1fe (edge sizing) + no buys 07:00–11:00 UTC | the same, with the better sizing |
| a1fv8 | trades only while BTC's 5-min volatility (s300) ≥ 8e-5 | "a1fav earns in busy markets" |
| a1fv10 | the same with s300 ≥ 1e-4 | the same, stricter |

---

## 6. Tried and dropped (or losing)

| bot | idea | result | why it failed |
|---|---|---|---|
| p1 | maker joining the best bid on both sides (copying a top maker wallet) | −$427 | Got filled when the price moved against it. The wallet it copied earns mainly from maker rebates and liquidity rewards, which we don't get at our volume. |
| p1w | p1 with wider quotes | −$36 | Same |
| m1 | maker version of a1fav, both sides | −$48 | Filled on both sides in choppy windows (see 4.6) |
| a1fr | a1fav, but only while early leaders kept winning in 2 of 3 of the last 12 windows | −$68 | Picked the wrong windows overnight: the skipped windows made +$240, the traded ones +$14 |
| a1fr6 | the same over 6 windows | +$124 | Smoother only because it traded less; no better selection. Stopped with a1fr. |
| c3r / c3b / c3h | 15m + 5m pair that pays $1 at least and $2 if BTC ends between the two prices to beat | −$44 / −$50 / −$59 | Very few trades (2–3 windows). The losses were **legging**, not the idea: the bot bought the dear leg (e.g. 50 shares at 80c) first, and by the time its second order arrived the cheap leg's ask was gone, so it held one naked leg that lost. Fixed 19 Dec (cheap leg first, the second may pay up to 2c over $1 for the pair, two tries); being re-tested. |
| f3k / f3s / f1s / f3 / f3x | momentum variants (post-shakeout, 15m, other entry slices) | −$74 to +$4 | Close to coin-flips after fees |

**Dropped earlier (14–17 Dec), all negative after fees on replays and live
paper:**

| bot | idea | why it failed |
|---|---|---|
| a3 / a3m | model taker only in the last 90 s, official K only | Positive on one replay set, negative live; the late edge is better captured by s1–s3 |
| a4 | uses the exchanges' price (Binance/Coinbase) as a nowcast of Chainlink, last 60 s | The book already reacts to Binance/Coinbase moves within ~250 ms; our Chainlink data arrives ~1.5 s later, so there is no speed edge for us |
| b1 / b2 | model maker with symmetric quotes / quoting only into wide spreads | Picked off: −2c per fill one second later; spreads ≥ 3c are rare |
| c1 / c2 | buy Up + Down together under $1 (taker / maker) | Fees eat it (c1 lost every hour, t −2.8); maker pairs rarely completed |
| d1 | buy cheap underdogs (the crowd overprices favourites?) | No bias big enough to pay the spread and fee |
| e1 / e3 | Binance momentum copies of public bots | Lost on the first live day; momentum at ~1 s latency is already priced |
| g1 | buy a side after a sudden dump, hedge later | −$523 (t −3.4) |
| a1 + exits | sell back when the mid converges to the model | The mid does move 1–4c toward the model in 30–60 s, but fee + spread cost ~2.5–3c |
| large model edges | a1 with edge_min .06 / .10 | The bigger the disagreement with the book, the worse the trade: other traders have better or faster information |

---

## 7. Combining bots

Hour by hour, the a1 family and m1 move together (correlation 0.7–1.0), so
running several of them is one bet sized up. The late bots are different:
s1/s2 correlate −0.2/−0.14 with a1fav. From 18 Dec 17:00 to 19 Dec 07:35
UTC:

| mix | net | max drawdown |
|---|---|---|
| a1fav alone | +$26 | $488 |
| s1 + s3 + l1b | +$602 | $71 |
| 0.5 × a1fav + 3 × (s1, s3, l1b) | +$1,819 | $396 |

The late bots' books are deep enough (hundreds to thousands of shares at
90c+) that tripling their size should fill about the same. The dashboard
draws this as a "combined" line; there is no merged bot yet. We plan one only
if the mix stays smooth for several more days.

---

## 8. What we think, so a reviewer can disagree

1. **a1fav's edge is mostly in *which* trades it takes**: favourites at
   50–80c, the fee kept small. The model's confidence matters less. Model
   edge size doesn't predict wins.
2. **The late bots (s1–s3, l1/l1b) are the most stable**: 84–100% wins,
   small drawdowns, unrelated to a1fav. But they're small, and each
   carries a "rare big loss" (−$20 against ~+$2 wins; −$50/−$150 against
   ~+$0.70/+$2 wins).
3. **Filters picked from past data are fragile.** The trend filter looked
   great on 17–18 Dec and failed the next night. The morning-hours and
   volatility filters need the same out-of-sample test before we trust
   them.
4. **Makers don't win at our size** without rebates/rewards. Their fills
   are adversely selected.
5. **Caveats:**
   - 41 hours is a small sample. One bad hour of a1fav (−$365) is 40% of
     its total.
   - Paper fills assume we don't move the book.
   - The taker-delay date is assumed (section 1).
   - Restarts drop open positions.

**Questions we'd like a second opinion on:**
- Is there a better way to tell trend from chop *in advance* than recent
  continuation (which failed)?
- How would you size the late bots against a1fav for the smoothest
  combined curve?
- Is anything in the fill simulation (section 2) obviously too kind?
