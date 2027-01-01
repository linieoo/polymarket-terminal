# Strategy bots (phase 2)

The first three bots of the plan's catalogue (build step 8), on one shared
fair-value model. Each is a separate bot with its own demo balance and
writes the telemetry tables of the plan's section 7, so runs can be compared
and rebuilt from the numbers.

## Fair value

The markets resolve Up when the Chainlink BTC/USD 60 s TWAP at the end is at
least the TWAP at the start (the price to beat). Gamma publishes both for
every window in `eventMetadata`: `priceToBeat` about 22 s after the start,
`finalPrice` with the resolution (checked 14 Dec 2026 on
`/events?slug=btc-updown-5m-…`). The plain URL is served from a CloudFront
cache (`max-age=300`) that showed the number only 212 s in, so the poll adds
a unique parameter.

Measured on 14 Dec with `polysim-twap-check` (288 official numbers): the
official price is exactly Gravia's Chainlink `twap_60s` value at that
second (sd $0.00). Recomputed from Chainlink spot it fits best over the
seconds t-62 .. t-3 (sd $0.23), so the model's window ends 2 s early
(`twap_lag_s`); from public exchanges the mean of Coinbase and Binance fits
best 3-4 s early (sd about $1.0; Coinbase alone $1.7, Binance about $31
lower because it is priced in USDT), and the model uses 3 s.

Chainlink's own BTC/USD stream (spot and the 60 s TWAP) comes through
Gravia's data API when a key is set (`chainlink.py`): the reference price
is then Chainlink itself and the price to beat is Chainlink's TWAP at the
start, before the official number is out. Measured live on 14 Dec
(18:03-18:45 UTC, Mac): one spot and one TWAP price a second, each
arriving 0.88 s after Chainlink's observation time (p90 1.15 s, p99 1.5 s;
the TWAP about 65 ms after spot); Gravia relays at once. History rows
only carry whole seconds, so `polysim-chainlink-history` lines are played
at the later of `time` and `received_at` plus 1 s: against the live feed
for the same seconds that is 1.05 s late at the median (p90 1.4 s, earlier
in 3 of 3,274 seconds), with identical prices. Replays from history are
therefore a little pessimistic, never ahead of what a live bot would see.
Without it (and for hours
recorded before 14 Dec 18:00 UTC unless `polysim-chainlink-history` filled
them in):

- the model runs on Coinbase BTC-USD trades (Binance BTCUSDT moved by the
  running gap when Coinbase is quiet), sampled once a second;
- every official price to beat is compared with our own 60 s TWAP over the
  same seconds; the smoothed difference is the **basis** and the spread of
  single windows around it the **TWAP error**, which widens the model;
- before the official number arrives a bot can use its own TWAP
  (`need_official_k=1` makes it wait).

P(Up) follows the plan: more than 60 s out, the final TWAP is normal around
the current price with variance sigma^2 (r - 60 + 20); inside the final
minute the elapsed part of the average is fixed and the rest has variance
sigma^2 r^3 / (3 * 60^2). Sigma blends the 60 s and 300 s realised
volatility of the one-second tape (floor 1.5e-5 per root-second). On
simulated random walks the model is calibrated in every probability bucket.

**Corrected volatility (`vol_model` 2, 21 Dec).** Chainlink's price is
smoothed, so its one-second returns are correlated and sigma from them
understates how far BTC moves in minutes. Over all 5m and 15m windows of
14-21 Dec (1,990 and 660), the real distance between the model's mean and the
final price was 1.4-2.7 times the model's sd with more than 20 s left, worst
in calm hours: the model was far too sure of the favourite, and most of the
a1 family's "edge" was that mistake. From 60 s out the book's price was the
better forecast (log loss 17-19 Dec .446 against .456, 19-21 Dec .513 against
.549). With `vol_model` 2 the variance per second is

    ln v = -3.22 + 0.24 ln rv(1 s, 1 min) + 0.30 ln rv(10 s, 5 min) + 0.26 ln rv(10 s, 90 min)

(rv = mean squared log return over that step, per second; fitted on half of
17-19 Dec) and the tails are a Student t's with 5 degrees of freedom. Its sd
matches the real error within 0.8-1.1 at every distance to the close and in
all three stretches of the week. Use it with `spot_lead` 1 (the exchanges'
nowcast instead of Chainlink's 1.5 s old tick) and `twap_err0` 1 (the default
8 widens the model for two hours after each restart). It scores like the
book, no better: there is no mid-window edge for a taker in it, but it says
when a window is really decided (`LockTaker`). The default stays 1 so running
bots do not change.

**Mixing in the book.** On the 14 Dec hours the model beat the book's mid
only in the last minute; further out the two scored about the same, and
where they disagreed the book was right more often (at 60-120 s left, model
P(Up) 0.45-0.75 came true 23-38% of the time). A taker that buys whenever
the model is above the ask picks exactly those disagreements. With
`mkt_w` > 0 the bots use the logit pool
`logit q = (1 - w) logit p_model + w logit mid`, where the weight falls
linearly to 0 over the last `mkt_w_fade_s` seconds (60) and the mid counts
only on a book no wider than `mkt_max_spread` (0.05); features rows keep
both `p_model` and the pooled `p_up`. `polysim-calib` scores the model, the
mid and the pool by seconds to close on a run's features rows, with the
weight fitted on the earlier windows and scored on the later ones:

    polysim-calib data/replays/v5/*.jsonl --bot a1 --split-at 2026-12-14T18:00Z --json calib.json

Each window weighs the same in a bucket (rows one second apart are nearly
the same observation), so the window counts are the sample size.

On hours 14-20 of 14 Dec (81 five-minute windows; weight chosen on the
windows before 18:00 or 17:00, scored on the rest), the pool without an
intercept scored at 120-300 s left 0.186 against the model's 0.193 and the
mid's 0.186 (split at 17:00: 0.186 / 0.189 / 0.187); at 60-120 s it was even
(0.115 / 0.114 / 0.119; 0.130 / 0.131 / 0.138); in the last minute a weight
of 0.2-0.4 still helped on the few windows with a two-sided book. A fitted
intercept did worse on the later hours: the sample's Up rate (41%) is the
hours' drift, not something to learn. Hence `mkt_w` 0.5 fading over the last
60 s. Seven hours is a small sample: the server's hours check it.

**How often is the leader wrong (90 days).** 14-21 Dec was an easy week. The
same rules on Binance's BTC seconds of 22 Sep - 20 Dec (25,900 windows; the
model's form refitted, the window's average settled on Binance; about twice
as strict as our real Chainlink setup, so read the ratios, not the levels):

| Leader at | wrong, last 7 days | wrong, 90 days | ... after 3 s without a break | ... after 10 s |
|---|---|---|---|---|
| z >= 1.5 | 3.6% | 4.7% | 3.9% | 2.7% |
| z >= 1.75 | 2.2% | 3.0% | 2.4% | 1.6% |
| z >= 2 | 1.2% | 2.0% | 1.6% | 1.0% |
| z >= 3 | 0.2% | 0.5% | 0.4% | 0.2% |

The same on 85 days of exact Chainlink seconds with the model as it runs live
(25,476 windows, 22 Sep - 20 Dec, US open left out). This is the table to plan with:

| Leader at | wrong, 14-20 Dec | wrong, 85 days | ... after 3 s without a break | US open |
|---|---|---|---|---|
| z >= 1.5 | 1.3-2.6% | 2.3% | 1.8% | 4.7% |
| z >= 1.75 | | 1.3% | 1.0% | 2.9% |
| z >= 2 | 0.4-0.5% | 0.8% | 0.5% | 1.6% |
| z >= 3 | | 0.1% | 0.1% | |

`fair.leader_wrong(z, seconds left)` is the formula fitted on them. 17 more inputs (momentum, volatility ratios,
jumps, hour, weekend, how far the exchanges stand from Chainlink) did not forecast better on days they had not seen.

- *First half hour of US stocks* (9:30-10:00 New York, weekdays): 11.0% wrong
  at z >= 1.5 against 4.6%, 3.9% at z >= 2 against 1.8%. Hence `skip_us_open`.
- *Very calm markets* (under 3 bp a minute, a fifth of the 90 days, none of the
  last week): 2.5-3.9% wrong at z >= 2 against 1.5%. A floor of 3 bp a minute
  under the volatility evens it out: `sigma_floor` 4e-5.
- Strong one-way moves before the buy are wrong about twice as often (3.2%
  against 1.4%), but adding them to the volatility did not forecast better on
  the other half of the days. BTC neither trends nor reverts over the minutes
  of a window (R2 0.1-0.8%).

**Hourly and 4-hour windows** settle like the 5-minute ones (Chainlink's 60 s average, start against end) but pay a
fifth of the fee (0.01 instead of 0.05) and draw fewer bots. **The 1 % only applies since 21 November 2026, before
that these markets cost 7 % like all others. All results here from before that day charge 1 % and are too good by 0.06·p·(1−p)
a share and side, 1.5c at 50c** (found 22 December; the calm rules with the right fee: slow-markets.md). All 790 hourly BTC windows since the series started on
18 Nov, at prices real takers paid in the last four minutes:

| Side bought, by z | Windows | Paid | Won | Per share after the fee |
|---|---|---|---|---|
| underdog, z -1 to 0 | 213 | 31.7c | 24.0% | -7.9c |
| favourite, z 0-0.5 | 146 | 63.3c | 66.1% | +2.5c |
| z 0.5-1 | 210 | 83.5c | 87.6% | +4.0c |
| z 1-1.5 | 269 | 92.0c | 94.4% | +2.3c |
| z 1.5-2 | 296 | 96.9c | 98.9% | +2.0c |
| z 2-3 | 330 | 98.6c | 98.6% | 0 |

- One $50 buy per window: the safe rule (z >= 1.5, 85-98c) 261 buys, 4 lost, +2.35% (t 2.9), about twice what it
  earns in 5-minute windows; any favourite priced under `leader_wrong`'s chance (z >= 0.5) 293 buys, 29 lost, +5.4%
  (t 2.4), first half +8.5%, second half +2.3%.
- The cheap prices last: buying at a later taker's price, 2, 5, 10 or 20 seconds on, gave the same result. Takers
  spent a median of $350 per window at such prices, so this is good for a few hundred dollars a window, not more.
- 791 hourly Ether windows show the same picture (z 0.5-1: +6.0c, z 1-1.5: +1.7c, underdogs -5.4c). 4-hour
  windows look alike, with too few trades to say more (19 safe buys, none lost).
- Bots: h1 (g8's rules), h2 (`value_edge` 0.01, held to the end), h2b (h2 at $250), all on 1h and 4h windows.

*Earlier in the hour.* The 5-minute model knows nothing beyond 90 minutes, so `minutes.LeadFair` forecasts the volatility
to the end from moves over 5 minutes to 30 days and the hour of the week, and looks up how often a leader that far ahead
won in two years of candles (up to 31 October; within half a point everywhere). Against this fair price, all takers'
trades in hourly and 4-hour windows since 18 November, 10 minutes or more before the end, line up: 3-10c too dear lost
8-11% of the stake, 1-3c too dear 1-4%, 1-5c too cheap gained 2-4%. To see an edge through the luck of Bitcoin's
direction, every trade is also counted with that direction hedged out minute by minute on the model's delta (unbiased even
if the model were wrong, and half the noise):

| BTC hourly, favourite 50-98c, one buy per window at the first price a taker paid | Buys | Direction-free | t |
|---|---|---|---|
| 18 Nov - 20 Dec (the rule was made here), 7-50 min left, 2c / 3c under fair | 695 / 618 | +2.4% / +2.9% | 2.3 / 2.6 |
| **1 Sep - 17 Nov (never looked at before), 7-50 min left, 2c / 3c** | 1,789 / 1,708 | **+3.9% / +4.7%** | **5.3 / 6.2** |
| the same, 7-30 min left, 3c | 1,378 | +5.7% | 7.0 |
| the same, 7-40 min left, 3c, on a Bitcoin price 5 s / 30 s / 2 min old | 1,493-1,776 | +3.4% / +2.6% / +2.9% | 4.2 / 3.4 / 4.0 |
| the same, up to 5 buys 5 minutes apart, 4-50 min left, 3c (h5) | 6,000 | +5.3% | 8.8 |
| up to 5 buys on 18 Nov - 20 Dec, 3c / 5c (h5 / h6) | 1,590 / 850 | +3.0% / +4.2% | 3.4 / 3.9 |

(Each line averages five runs that judge the trades with a Bitcoin price 0, 1, 2, 3 and 5 seconds older than the trade: which
trade comes first changes with the smallest detail, and one run alone is off by a point or two. The first version of this
table had one such run, +5.1%. The older windows settled on Binance's hourly candle, the newer ones on Chainlink. The tables
behind the fair price were refitted on minutes before 1 September for the older ones.)

- In the older windows results line up with our edge from end to end: favourites 5c or more too dear lost 5.6%, at our price
  0%, 3-5c too cheap gained 3.4%, 8c or more 7.7% (t up to 10). Underdogs too, but only with a fresh Bitcoin price.
- Expect +3% to +5% a buy. Raw results swing far more than that: with $50 a buy and 48 buys a day the daily result has a
  standard deviation of about $320 against a gain of $73. Judge the bots by the hedged number.
- Takers spent a median of $350 a window at such prices since 18 November.
- Ether +1% to +3% (t about 1); 4-hour windows +2% to +4% (t 1 to 2, 100 buys).
- One wallet lives from this (0x20f35464...): $640,000 of favourites in 30 days, +2.4%, 77% of days up. Its gain rises with
  our edge: +1.7% at 0-1c, +3.6% at 1-2c, +5.1% at 2-3c.
- Bots: h3 (2c, $50), h3b ($250), h4 (3c, $50), h5 (3c, up to five $20 buys), h6 (5c, up to five $40 buys), h7 (h5 sold at
  fair), h8 (either side, 5c, five $20 buys, sold at fair): `LockTaker` with `slow_fair` 1, hourly windows only.

**Selling early makes it calm** (`sell_edge`, bots h7 and h8). Once the market pays our fair price there is no reason left to
hold. Tested the hard way: the sale happens at the next price somebody really sold at, 2 s or more after the signal, whatever
it is; decisions on a Bitcoin price 1 s and 3 s old; $50 a buy, up to five buys 5 minutes apart:

| | 1 Sep - 17 Nov: a day / standard deviation / days up | 18 Nov - 20 Dec |
|---|---|---|
| favourites 3c under fair, held to the end (h5) | $171 / $405 / 67% | $24 / $360 / 56% |
| the same, sold at fair (h7) | $159 / $199 / 79% | $42 / $150 / 61% |
| the same, sold 2c over fair | $172 / $280 / 75% | $59 / $211 / 56% |
| either side at 30-90c, 5c under fair, sold at fair (h8), price 1 s old | $217 / $189 / 91% | $131 / $204 / 79% |
| the same with a price 3 s / 5 s old | $157 / $60 | $36 / -$2 |

(Raw dollars, Bitcoin's direction included.) The buys are held for about ten minutes. Underdogs only work like this: with a
fast price and an early sale. A first test that sold at the very price of the signal looked twice as good and was wrong: the
best prices of a second belong to whoever is first.

About half of h8's bargains are asks that were left behind when Bitcoin moved in the last 5 seconds (+9.6% a buy in the older
windows, +6.6% in the newer ones). The rest had been there for longer (+4.9% and +4.1%) and need no speed. Gaps of 15c and
more, which all these tests leave out, paid even better.

**Other hourly and 4-hour windows** (18 Nov - 20 Dec, either side at 30-90c, 4c under fair, five buys, sold at fair, price 2 s
old): Bitcoin hourly +3.7% (t 7.4), Ether hourly +4.5% (t 4.0, 19 buys a day), Bitcoin 4-hour +3.7% (t 3.0), Ether 4-hour
nothing. Bots v6 (hourly windows of Ether, Solana and XRP) and v7 (Bitcoin 4-hour) run in `polysim-slow`, which looks at them
every 8 seconds.

**How much money fits?** Real takers spent $8,000 to $15,000 a day at the prices h8 wants, $16,000 at h7's, $1,300 in Ether's
hourly windows. A bot gets a part of that, so these are strategies for thousands of dollars, not for millions.

**Resting orders don't beat it.** A bid 3c under our fair price, filled only by takers who sold for less: +2.2% a fill in the
older windows and +1.6% in the newer ones with a quote 1-2 s old, +0.8% and -0.3% with one 3-5 s old.

**The safe rule at prices real takers paid, 27 Nov - 14 Dec** (1,718 windows of 5 minutes, before the exchange moved to NEX;
first trade 1-2 s after the signal, a wrong buy costs 89%): g8 +1.8% a buy (t 3.9, 3.0% of the buys wrong), g6 +1.6%, g2 +0.5%,
g1 +0.3%, g7 +0.6%. One second later still: g8 +1.0% (t 1.9). With the price also 1.5c under the measured chance of the lead
holding (g10): +2.5% (t 4.5), a second later +1.6%. In 15-minute windows g8 makes +0.3% (t 0.7): still nothing there.

**Tested on 21 Dec and dropped** (17-21 Dec telemetry, prices real takers
paid, and order-book tapes with the exact 145 ms from decision to fill):

- *Mid-window takers.* Once the model is right, nothing is left between 10
  and 90 cents after the fee. The large "edges" our quotes still show are
  frozen books: where the model said 3+ points, the quote was 0.3-4 s old and
  real takers paid 0.90 for what it showed at 0.81. Always check
  `book_age_ms` (fresh = 300 ms or less) before believing an edge.
- *Order-book imbalance* (shares on the five best levels). It does predict
  the mid, 2.5-5 cents within two seconds, but only 5-18% of the orders still
  fill after the delay and those make nothing. The exchange's own 100 ms hold
  is most of that delay, so a server next to the exchange would not save it.
- *Limit orders in the middle of the range.* 3-5 cents a share lost in every
  variant, also with 6 ms to the exchange.
- *Bids on an almost certain winner.* Fill on a third of the windows and earn
  2.6 cents a share, but a wrong window fills completely: about zero.
- *Buying before a window opens.* The market already prices what is known
  about the start price (correlation .88 with ours); zero after the fee.
- *15-minute windows with the safe rule.* 3% of them lost with z >= 2, too many
  at 90-99 cents; with the price bands 11 of 214 lost (-2% a buy).

## Bots

While nobody can trade on Polymarket, its messages come late or a stop is announced, every bot waits, whatever its rule
below says: [stops.md](stops.md).

| Bot | Plan | What it does | Main parameters |
|---|---|---|---|
| `TwapTaker` | A1 | Buys the side whose ask is below the model probability by more than the fee plus `edge_min`; FAK market order with a price cap that keeps that edge; quarter Kelly, capped per order and per window; `size_mode` flat (always `max_order_usd`) or edge (`size_lo` at `edge_min`, rising to `max_order_usd` at `edge_min + size_edge_span`); `regime_n` > 0 trades only while the leader 60 s into a window went on to win in at least `regime_min` of the last `regime_n` windows (sits out choppy stretches); `min_s300` > 0 trades only while the 5-minute volatility is at least that; `whole_cents` 1 keeps the limit on whole cents where the market moves in 0.1c steps (a1fav, so that it stays as it was) | `edge_min` 0.03, `max_order_usd` 25, `max_window_usd` 60, `cooldown_ms` 1500, `size_mode` kelly |
| `LateTaker` | A3 | `TwapTaker` limited to the last `only_last_s` seconds of a window and only once the official start price (or Chainlink's own TWAP) is known, where the model beat the market mid on 14 Dec; lower edge bar, higher price cap | `only_last_s` 90, `need_exact_k` 1, `edge_min` 0.02, `max_price` 0.99, `max_order_usd` 30, `max_window_usd` 100 |
| `FairMaker` | B1 + B5 | Post-only bids on Up and Down at the model price minus `half_spread`, skewed by net inventory, never at or through the ask; requotes when the target moves a tick; pulls everything `pull_before_end_s` before the close and when the reference moves `pull_move_usd` in 2 s; `one_side` 1 stops bidding the other side of a window once one side is filled | `half_spread` 0.02, `size` 10, `max_inventory` 60, `pull_before_end_s` 20, `max_window_usd` 250 (cash put into one window, maker fills included; quotes are pulled once reached) |
| `WideMaker` | B2 | `FairMaker` that quotes only while the book's spread, without our own quotes, is at least `min_book_spread`; pulls when it tightens. B1 was picked off in tight books on 14 Dec (1 s mark-out -0.017): the idea is to add liquidity only where it is missing | `min_book_spread` 0.04, `half_spread` 0.015 (any `FairMaker` takes `min_book_spread`) |
| `LeadTaker` | A4 | `LateTaker` (last 60 s) whose model prices the still-open seconds of the final average from Coinbase/Binance moved by their gap to Chainlink at the same source time (`spot_lead`), not from Chainlink's last tick, which reaches us ~0.9 s after Chainlink observed it. Test only on hours recorded with live Chainlink timing (the server's, from 14 Dec 21:40 UTC): the history files are stamped ~1 s late and would fake a lead | `spot_lead` 1, `only_last_s` 60, `edge_min` 0.03 |
| `LockTaker` | L1 | One flat buy per window of the leader once the result is all but decided: model distance to the price to beat >= `z_min` sd (`robust_sigma` 1: sd from the largest of the 10/60/300 s volatilities), `min_secs_left`-`max_secs_left` before the close, exact price to beat, fresh Chainlink, exchanges' nowcast on the same side, ask in `min_ask`-`max_ask`. `z_min_95` / `z_min_98` ask for more certainty above 0.95 / 0.98, where a win pays less, and cap the limit price at the band z is good for (g6: 1.5 up to .95, 1.75 up to .98, 2 up to .99; g8 stops at .98). `z_for_ms` asks that the leader has been that sure for this long without a break: wrong buys mostly come in the first seconds of a spike (g7, 3000). `skip_us_open` 1: no buys in windows that start 9:30-10:00 New York time on weekdays (see "How often is the leader wrong"). On 422 recorded windows (15-21 Dec, exact delay, $50 a buy, US open left out): g6 297 buys, 4 lost, +2.1% a buy; g8 252, 4 lost, +2.3%; g7 136, 2 lost, +1.8%; z >= 2 everywhere (g2) 259, 2 lost, +0.8%. At the prices real takers paid 1-3 s after the signal (1,911 windows, 14-21 Dec, a loss counted as 89%): g2 1,006 buys, 7 wrong, +0.75% (t 3.1); g6 1,295, 37, +1.1% (t 2.5); g8 1,104, 37, +1.2% (t 2.3); g7 719, 19, +1.5% (t 2.6). On 14-17 Dec, which no threshold was chosen on: +0.7%, +0.7%, +0.8%, +1.7%. `exit_z` > -90 sells the position at the bid once the model has it losing by that many sd (-0.5: the leader has changed) for `exit_for_ms` without a break (3000: without the wait, spikes of a second sold winners). On the recorded books that exit comes late: a losing trade still costs about 89%. `exit_bid` sells at once when our side's best bid is down to that price (g9, 0.5): a losing trade costs about 55%, 3 of 253 winners are sold as well, and the average stays the same. On the old volatility z >= 3.5 lost 4 of 430 windows of 17-21 Dec; on the corrected one (`vol_model` 2) z >= 2 lost 0 of 519 at the shown ask (+1.4% a buy), and 2 of 426 on prices real takers paid a second later (+0.8%) | `z_min` 3.5, 20-120 s, ask .90-.99, `usd` 50, `exit_z` -99 (hold). g1: `vol_model` 2, `spot_lead` 1, `twap_err0` 1, `z_min` 2, `exit_z` -0.5, `exit_for_ms` 3000, `skip_us_open` 1, `sigma_floor` 4e-5 |
| `SlowBot` (`polysim-slow`, its own service) | V-slow-value | BTC and ETH "above $K at noon" and "between" markets: twice a minute, buy favourites whose ask is `edge_min` or more below our fair price, one buy per market, no more than `max_exposure` dollars gained or lost per 1 % move of the coin, hold to the end (or sell at `exit_edge` over the fair price). Results and doubts: [slow-markets.md](slow-markets.md) | v1: `edge_min` .02, .60-.95, 24-168 h left, `usd` 20, `max_exposure` 2 · v2: v1 with `exit_edge` 0 · v3: `edge_min` .04, 48-168 h |
| `TweetBot` (`polysim-tweets`, its own service) | T-tweets | "How many posts" markets of Elon Musk and Donald Trump: a fair price for every bucket from the posts counted so far and his pace; buys what has been `edge_min` too cheap for half an hour while he is silent, holds it or sells at `exit_edge` over the fair price. Results and doubts: [tweets.md](tweets.md) | t1: `edge_min` .03, `usd` 20 · t2: `weight` .5, `edge_min` .02 · t3: `exit_edge` .05 · t4: only Yes, 1c and 25 % · t5: 4 × $10 · t6, t7, t8: t1, t3 and t2 on Trump · t9: 1c and 25 % on either side, sold at +5c (best in all three tests) · t10: t9 on Trump · t11: t9 with 4 × $10 |
| `TempBot` (`polysim-kalshi` and `polysim-temps`, two services) | W-weather | The highest or lowest temperature of a day, eleven ranges a city. `k` bots: Kalshi's prices for the same US cities, which run 10 to 60 minutes ahead, moved by the usual difference of the two results; the fair price lies `trust`/2 of the way from Polymarket's middle to them; `lasting` 0 counts only their fresh moves. `w` bots: `google` 1 = Google's newest hourly forecast alone, three parts (the forecast, the market's price, less what Google's runs said three to eight hours before); under 1 a mix of ten weather models. Buys what is `edge_min` under the fair price, holds it or sells at `exit_edge` over it. Results and doubts: [temps.md](temps.md) | k1: `edge_min` .04, `usd` 20 · k2: `lasting` 0 · k3: k2 at .07 with $50 · k4: Yes up to 20c, $10 · k5: lows, only Yes · k6: k1 sold at +3c · k7: k1 at .07 with $50 · k8: k2 in New York, Chicago, Dallas · k9: by day only · k10: `trust` 1.4, `lasting` .4 · k11, k12: k1, k2 plus .35 of Google's news (`google` .35) · w1 to w4: stopped buying · w5: highs, No, −24 to 13 h, `edge_min` .06 · w6: highs, Yes, 0 to 13 h, up to 50c · w7: w5 at .08 with $50 · w8: Yes up to 35c, a quarter off, $10 · w9: lows, No, −36 to −24 h · w10: lows, Yes, 8 to 13 h · w11: w6 sold at +2c · w12: w5 at .05, only in the half hour after a new run |
| `TwinBot` (`polysim-twins`, its own service) | Q-twins | Small questions that Kalshi asks too and trades far more: daily rain, gas price, film scores, weekly ship traffic. Takes Kalshi's price for the chance and buys Yes or No when it costs `edge_min` less, fee included; `sure` 1 goes by Kalshi's own bid instead of the middle. Held to the end or sold at `exit_edge` over the fair price. Results and doubts: [twins.md](twins.md) | q1 rain, q2 gas, q3 films, q4 ships (`last_h` 140): .04, $20 · all kinds: q5 .02 · q6 $50 · q7 `sure` 1, .02 · q8 `exit_edge` 0 |
| `ExpertBot` (`polysim-experts`, its own service) | E-experts | Does what wallets with a good record do in questions that take days. `skill`/`least` say whom it follows, `worse` how much more than the expert it pays (3c), `window_h` how long after, `against` how many experts may stand on the other side (none), `kinds` and `due_max_d` which questions; it holds, or sells after `sell_h` hours or `gain` up. See `experts.md`. |
| `PairTaker` | C1 | Builds Up + Down pairs for less than 1 over a window: buys the side asked at most `first_max`, then the other side once both legs together (fees included) cost at most `pair_max`. The two NEX books mirror each other, so ask(Up) + ask(Down) is never below 1 at one moment (14 Dec: 1.00 for 11% of the time, 1.01 for 88%); the pair only comes from the book swinging back. Until then it is a one-sided bet | `first_max` 0.45, `pair_max` 0.97, `leg_usd` 10, `max_unpaired` 25, `first_until_s` 60, `first_need_fair` 0 |
| `PairMaker` | C2 | `FairMaker` whose two bids sum to at most 1 - `pair_margin`, and once one side is held the other side's bid stays below 1 - `pair_margin` - its average cost (makers pay no fee) | `pair_margin` 0.02, `max_inventory` 30 |
| `BidJoiner` | P1 | Copy of a top BTC maker wallet (0xf1f2…, which earns from rebates plus ~1% on pairs): bids at the best bid on Up and Down from the open, so a taker lifting one side fills the other (mint); `PairMaker` pair limits; pulls 60 s before the end and on spot jumps | `pair_margin` 0.01, `size` 10, `max_inventory` 30, `improve` 0, `max_window_usd` 120 |
| `UnderdogTaker` | D1 | No model: a few minutes before the close (5m: 270-150 s left, 15m: 600-120 s) buys the side whose ask is in `min_price`-`max_price` when the book is tight, once per window, held to the end. Tests a crowd bias seen by `polysim-marketcal` on 13-15 Dec (465 windows): favourites at 0.5-0.9 lost 2-7c per share there, ~1.5-2 standard errors, so only an out-of-sample test can tell | `min_price` 0.25, `max_price` 0.48, `max_spread` 0.02, `usd` 10 |
| `MomentumTaker` | E1 | Rules shared by linie's friend (15 Dec). Follows a fast Binance move into the 5m book: `mode` replica (big entry: $12 in 6 s, up to 50 shares at <= 0.46, seconds 10-271, once; small entry: $20 in 1 s, $5 at <= 0.90, seconds 150-285, 9 tries 12 s apart) or v3 (2 bp in 3 s; early 15-150 s like the big entry, late 155-255 s $5 when ask 0.23-0.75). `late` 1 adds a last-minute $5 buy at <= 0.05 after a $30/5 s move; `filter` 1 needs the model's probability (Chainlink TWAP) to beat price + fee by 0.03 | `mode`, `late`, `filter`, `eval_ms` 50, `max_book_age_ms` 500 |
| `SpotMoveTaker` | F | From public 5m/15m bot write-ups (15 Dec). Buys the side BTC's move since the window open (Binance) points to, inside an entry slice, held to settlement: late momentum (15m min 8-12, > 20 bp, ask <= 0.72), late snipe (15m min 13+, > 10 bp, ask 0.93-0.97), post-shakeout (15m min 5-10, direction held 60 s, 10-50 bp, spread <= 0.02), last seconds (5m T-15..T-5 s, > 2 bp, favourite agrees, ask <= 0.95); optional choppy filter (`max_range_bp` over `range_ms`) | `from_s_*`/`to_s_*`, `min_move_bp`, `max_move_bp`, `hold_ms`, `min_ask`/`max_ask`, `need_leader`, `usd` 20, `tries` 3 |
| `DumpHedgeTaker` | G1 | Dump-and-hedge (15m, public write-ups): in the first 8 min, when one side's ask falls >= 15% within 20 s, buy it ($20); then buy as many of the other side once first-leg cost + other ask + fee <= `sum_target`; else hold to settlement. Like C1 but triggered by a dump | `drop_frac` 0.15, `drop_ms` 20000, `sum_target` 0.95, `open_until_s` 480 |
| `ChainArb` | C3 | **Lock**: in the third 5m window of a 15m window, with K5 >= K15 (official numbers, or our own TWAPs at least `k_margin_own_usd` apart before those are out) the pair 15m Up + 5m Down pays at least 1 in every outcome (5m Up + 15m Down when K5 < K15); buys it when the two asks plus fees are below 1 - `lock_edge_min` (the cheaper leg first as FOK, then the dearer one as FAK, which may pay up to `leg_slip` over 1 for the pair, two tries; a leg still missing is logged as `leg_risk`). **RV**: prices the 15m market from the 5m mid (implied position against K5, plus K5 - K15, plus the moves after the 5m end) and buys the cheap 15m side; `band_w` > 0 also counts the model's chance that the final lands between K5 and K15 (both legs pay, 2 per pair), so a pair may cost a little over 1, at most `max_pair_loss` per pair | `lock_edge_min` 0.01, `leg_slip` 0.02, `max_pair_usd` 50, `rv_edge_min` 0.04, `rv_max_spread` 0.04 |

Parameters are set with `--param <bot id>.<name>=<value>` on
`polysim-replay` and `polysim-paper`. Shared ones: `series` (5m, 15m),
`eval_ms` (250), `features_ms` (1000), `bankroll` (1000), `kelly_frac`
(0.25), `need_official_k` (0), `max_book_age_ms` (2000; 0 turns the stale-book hold off),
`mkt_w` (0: model only; 0.5 for `TwapTaker`, `LateTaker` and `FairMaker`
since 15 Dec), `mkt_w_fade_s` (60), `mkt_max_spread` (0.05), `vol_model`
(1; 2 = the corrected volatility above), `spot_lead` (0), `twap_err0` (8),
`max_host_lag_ms` (1000: no orders while our own process runs later than this).

## Testing many variants

```bash
polysim-replay data/raw/market-20261214-15.jsonl.gz --prices ... --feed-delay-ms 20 --isolated \
    --bot polysim.strategy.bots:LateTaker=a3 --vary a3.edge_min=0.01,0.02,0.04 --vary a3.only_last_s=60,90,120 \
    --bot polysim.strategy.bots:ChainArb=c3 --out data/replays/sweep-h15.jsonl
```

`--vary` turns a bot into one bot per combination (here 9, with ids like
`a3[edge_min=0.02,only_last_s=90]`). `--isolated` makes every bot trade as
if it were the only paper bot: its takes do not hide liquidity from the
others and its resting orders do not queue behind theirs. Without it, bots in
one replay compete for the same shares, which is right for bots that will run
side by side live but spoils a comparison of variants. The report's
`ranking` lists the bots by clean P&L. With many variants a few will look
good by luck alone: choose on some hours and judge only on hours not used to
choose.

## Telemetry

Next to the exchange's own records (orders, answers, fills, races,
settlements), each bot writes:

| Row | When | Main fields |
|---|---|---|
| `bot_run` | start | strategy, params and hash, code version, mode |
| `features` | 1/s per window | exchange/receive/decision clocks, book age, seconds left, K (ours, official, source), basis, TWAP error, reference price and its age, sigma 10/60/300 s, P(Up), mean and sd of the final TWAP, top 5 levels of both books, mids, depth imbalance, positions, open orders |
| `decision` | every action; holds once a second per reason | decision_id, action, reason code (`stale_book` when the book is older than `max_book_age_ms`), book age, edge before/after fee, Kelly fraction, size wanted and used, what clipped it |
| `order_link` | every order and cancel | decision_id, order id, outcome, price/amount, send and answer times, status, error text |
| `k_calib`, `final_calib` | official start / end price | our TWAP, official, gap, basis, delay of the official number |
| `window_end` | resolution | winner, shares, cost, fees, payout, P&L, last P(Up) |
| `mark` | after every fill | what the shares were worth 1, 5, 15 and 30 s later (middle of the book), less price and fee; empty after the window's end or in books wider than 5c |

`polysim-report` turns a run into: P&L split into entry edge against the
model, fees and settlement luck; mark-outs at 1, 5, 30, 60 s and settlement;
Brier score and log loss of the model and of the market mid on the same
rows by seconds to close; decisions, answers, race outcomes, maker fill
ratio; P&L by seconds to close at entry (fills, cost, entry edge, luck);
P&L per settlement time, worst, drawdown, win rate; and the
price-to-beat calibration.

## How a fast bot is judged

A few hundred windows held to the end say little: one window is worth $20 up
or down, an edge a few cents. Two measures from the audit of 22 Dec say more:

- **5 seconds later** (`marks.py`, column on the dashboard): the middle of the
  book 5 s after a buy, less price and fee. A buy that knew something is ahead
  by then; a buy that knew nothing is behind by half the spread and the fee.
- **Random buys** at the same second of another window and the same price
  (+-0.5c), held to the end: takes Bitcoin's luck and the price level out.

All 38,634 buys from 17 Dec 16:10 to 21 Dec 20:30 UTC, cents a share after 5 s:

| Bots | 5 s later | Reading |
|---|---|---|
| a1 and its 18 variants | -1.6 to -3.1 | half the spread plus the fee: the signal knows nothing. a1fav 3,266 buys -1.83 (+-0.14), result -3.3% of the money, random buys -1.0% |
| makers m1, m1w, m1one, p1, p1w | -2.3 to -2.5 | filled when the price is about to pass them |
| s1, s2, s3 | -1.2, -1.2, -2.0 | same as a1 |
| l1, l1b, l2, l3 | -0.3 to -0.5 | dear shares, small fee: about the cost |
| f1s, f3, f3s, f3k, f3x | -2.0 to -2.8 | momentum, priced within 0.2 s since NEX |
| c3b, c3h | -0.5 | about the cost (c3r +2.1 in only 11 windows) |
| **f4e** | **+2.7 (+-1.5)** | 57 buys, 48 of 51 windows won; the best of about 45 bots, so partly luck |

**Does an old picture of the market cost money?** (22 Dec, `stalefills.py` and
`stalejudge.py` on the analysis-data branch: 26,006 taker buys since 17 Dec, by
how late the newest message of the market had come. One buy in ten was sent on
a picture 0.44 s old or older, one in a hundred on 1.5 s.) Cents a share, 5 s later:

| Newest message came late by | all bots | limit 94c or more |
|---|---|---|
| under 0.05 s | -1.4 (+-0.1) | -0.4 (+-0.1) |
| 0.05 to 0.2 s | -1.7 (+-0.2) | -0.5 (+-0.4) |
| 0.2 to 0.7 s | -1.1 (+-0.3) | +1.7 (+-0.9) |
| 0.7 to 1 s | -2.1 (+-0.7) | -10.4 (+-4.1), 15 windows |
| over 1 s | -2.7 (+-1.1) | -11.2 (+-8.1), 20 windows |

For most bots it makes no difference. For buyers of dear shares it does: a late
feed is the sign of a crash under way. Of the 45 windows in which they bought on
a picture half a second old or older, 12 had a fill 10c or more under the limit;
of the 778 others 15. Such a buy can be lucky (g1, g2 and g7 on 22 Dec, 15:18
UTC: 97c shares for 7c, and they won, +$1,918); all the others together lost
$583 on $6,000. `g8f` is g8 with `max_book_age_ms` = 500, to measure it side by side.

**f4e tested on recorded books** (Bitcoin at least 5 bp past the price to
beat 240-280 s into a 5m window, favourite agrees, ask 60-90c):

| Books | Buys | Won / price | A share, held |
|---|---|---|---|
| 21 Nov-12 Dec, once a second, same second | 447 | 90.6% at 81.5c | +8.4c (t 6.1) |
| the same, at the next second's price | 373 | 89.0% at 83.9c | +4.5c (t 2.8) |
| 17-21 Dec, our own, same second (holds f4e's own trades) | 63 | 95.2% at 84.5c | +10.1c (t 3.9) |
| 15-20 Dec, every 100 ms, order 200 ms later, real depth | 36 | 77.8% at 86.4c | -9.2c (t -1.3) |
| **15-17 Dec and 21 Dec 20:22 to 22 Dec 17:00, our own, never used before** | 126 | 86.5% at 82.3c | +3.5c (+-3.1), 5 s later +0.1c (+-1.2) |

From 3 bp on there are about three times the buys and a little less on each
(+7.0c, +3.5c, +4.9c, -8.4c). So it is good before the exchange switch and on
our own days, and it lost on the 426 windows of 15-20 December. On the fresh
days a buy was worth just what it cost five seconds later (f4g: 246 buys
+2.6c (+-2.3), 5 s later +0.3c). Not proven, and probably luck; f4e runs on, and `f4g` (3 bp, 240-285 s) collects answers three times as fast.

**A better rule for the last minute, tested and not built.** The chance that
the leader wins can be worked out properly: what is already in the final
average, the price of the moment, today's volatility, fat tails. In the last
minute that chance holds news the market's price lacks (weights 1.0 for ours
and 0.5 for the market at 260 s, before and since the switch). Put together
with weights learned on 21 Nov-12 Dec, bought where it beats the ask and the
fee by 1 to 8 cents: since the switch 100 to 570 buys and -4 to +4 cents a
share, never clearly different from zero (all |t| < 2). The difference is
real, but no larger than the spread and the 5% fee. Two traps on the way: a
price from the last full second next to a book of this moment makes +20c out
of nothing, and before the switch everything paid (+10 to +22c), because the
market followed Bitcoin only after 1.3 to 2 seconds.

## Every trade of five days (26 December)

All 53,475 buys of the fast bots from 17 December, 16:15 UTC, to 26 December, 12:43 UTC, bot by bot; the h and g bots run since
21 December, 20:22 UTC (analysis-data `analysis/1226-everytrade`).

- **h3b (+$1,178) buys the right side, but too often for too small a gap, and with too much money.** Its buys under 4c of gap
  lost $707, the others made $1,885. Three minutes after a buy the price had moved -2.9c where the gap was under 3c and +5.2c (t 3.4)
  where it was 5c or more. On real takers' trades since September the side that is ahead at 5c or more earned +7.1%, +6.7% and +5.8%
  of the money in Bitcoin and +4.1% in Ether. Most of the profit came from "Up" while Bitcoin rose from 45,473 to 49,260. $250 of $1,000
  a buy is three to four times too much: of random two-week stretches of its rule 69 to 77% fall under $250.
- **h9** is h3b from 5c on, one buy an hour, a quarter of the Kelly stake: two weeks end at $1,944 to $2,325 in the middle
  and at $928 to $975 in one case of twenty, none runs dry.
- **More than half of the g bots' buys have no margin** (chance of such a lead less price and fee). With 3c or more of it g8's rule earned +2.7% a
  buy on past takers' trades (1,077 buys, t 4.4), +6.6% on our books of 17 to 21 December (50, t 2.9) and +4.0% on those of 21 to 26
  December a second late (231, t 2.4). g8b lost $835 on shares at 97 and 98c. **g11** is g8 with that margin and 15% of the Kelly stake.
- **Bets that move with the balance** (`bet_kelly` of `LockTaker`): the stake is this part of the full Kelly stake of all the bot
  owns, `usd` at most. It never runs dry.
- **Near copies.** In the same windows g8f made what g8 made (+85, +83), g9 too (+139, +142); g6 is g8 plus 175 windows for $41, g2 is g1 plus 123
  windows for $28, h3 is h3b with $50. They stopped, with a1, s1, h1, h2b, h4, h5, h7, h8, c3r and c3h.
- **Late data costs a little.** A third of the buys since 21 December was sent while prices were more than 0.15 s late; five seconds later these were worth
  1.0c less than the same bot's others (t -3.5), at the end there is no clear difference. h and g bots don't feel it. Nine breaks of the server's
  line of up to 50 s in five days cost $218 together.
- **Half of the red spikes in the lag graph were our own program.** 1.4% of the ten-second pieces are marked late, 287 for the exchange, 239 for a pause of our own of about a second, nearly all in the first 30 seconds of
  a 5-minute window, and more of them the longer the program ran. Each time a market opened every bot walked over all markets since the start (1,467 after 86 hours) and logged old windows' `k_calib` rows once more. Now a bot
  looks only at the new ones: 1 ms instead of 200 here. No bot decided anything differently: the 5-minute bots buy from 60 seconds on.

**A restart keeps the balances** (`polysim-paper --carry`, `carry.py`): until 26 December every restart gave all fast bots a fresh $1,000. Now each goes on with
what it owned (open shares at what they cost, their result comes after the run); a new bot starts with $1,000. The dashboard draws no refill line then.

## The bet follows the gap (30 December)

linie's guess after a morning that cost h3b $656 (four bets of $250): it loses when the gap between our fair price and the ask is thin, and wins when it is
wide. That holds, checked in three places (analysis-data `analysis/1230-review`). All results here are "hedged": without what Bitcoin's own move after the buy
explains, which takes most of the luck out.

| gap after the fee | past trades, Sep - 17 Nov | past trades, 18 Nov - 20 Dec | our recorded books, 22 - 30 Dec |
| --- | --- | --- | --- |
| 2 - 3c | +2.3 % | +2.9 % | -0.1c a share |
| 3 - 5c | +4.1 % | +2.9 % | +3.9c (t 2.3) |
| 5 - 7c | +5.7 % | +4.3 % | +6.8c |
| 7 - 10c | +6.8 % | +6.3 % | +6.6c (t 2.4) |
| 10c and more | +12.0 % | +5.9 % | +14c (t 1.9) |

- **h3b's own 176 bets:** under 3.5c of gap 127 windows lost $642, above it 49 windows made $2,606. All eight bets from 7c on won. h6 and h9 say the same (7c and more: +13.5c and +21.5c a share, t 3.2 each).
- **The first minutes of the hour are worth nothing.** 96 of the 176 bets were made with 45 to 50 minutes left: -0.1c a share. 35 to 45 minutes: +2.9c, 25 to 35: +12.5c (t 3.6), later +8 to +9c. v36, v37 and v9 show it as well,
  and so do past trades since the middle of November.
- **Waiting doesn't help:** a gap that was not there a look before pays more (+3.9c, t 2.5) than one that has been there for a while (+0.7 to +1.8c). The side that is behind loses at every gap.

| rule | past trades, Sep - 17 Nov | 18 Nov - 20 Dec | our books, 22 - 30 Dec |
| --- | --- | --- | --- |
| h3b: $250 once a window, from 2c | t 5.4 | t 2.7 | +5.9 % (t 2.7), deepest fall $3,165 |
| **h10**: h3b with a quarter of the Kelly stake, more when the gap opens | +5.1 %, $92 a day (t 8.0) | +4.2 %, $57 a day (t 4.3) | +7.7 % (t 2.9), deepest fall $293 |
| **h11**: h10, but only gaps from 5c on until 40 minutes before the end | +5.5 %, $102 a day (t 8.3) | +5.4 %, $72 a day (t 5.4) | +8.7 % (t 3.2), deepest fall $233 |

Their real code on the same 200 hours of books (`realh.py`, a look every 10 s) keeps to the plan: never both sides, never more than the Kelly stake, additions of $20 and more. The order is the same, the numbers are smaller, mostly because it doesn't buy while the
Chainlink price is over 3 s old: h3b +2.6 % (t 1.0, deepest fall $1,534), h9 +3.0 % (t 0.7, $161), h10 +3.8 % (t 1.6, $187), h11 +4.6 % (t 1.9, $183).

- **That guard is right, and the hedge has a trap.** In 16 windows the price was 3 to 13 s old and the gap looked like 5 to 19c. Ten seconds later our own price had come down to the ask nearly every time: the market knew first (`hstale.py`). "Hedged" from the moment of the buy
  credits us with that move. The strict measure counts the coin's move from the look 10 s later: h3b -0.2 %, h9 -1.0 %, h10 +1.5 %, h11 +2.7 % (t 1.1). So nine days of books prove nothing yet, they only rank the rules.
- With the strict measure, too, our real buys earn at wide gaps and not at thin ones: from 7c on h3b +7.3c a share (t 1.1), h6 +10.8c (t 3.0), h9 +17.6c (t 3.0), the older h bots +11.0c (t 3.5); under 7c between -2.9 and +3.9c.
- Thin gaps in the first ten minutes cost 1 to 7c a share at nearly every price, after that they earn about 2c (`hband.py`). That is h11's rule.

h3b and h9 stay as they are. New settings of `LockTaker`: `top_up` (with `bet_kelly`: the bet follows the gap; when it asks for at least so many dollars more than the bot has put into this window, it buys the difference,
always the same side, nothing is sold when the gap closes; `max_buys` and `rebuy_ms` space the buys), `early_edge` and `early_secs` (another `value_edge` while more than so many seconds are left).

### A lucky streak and an ordinary dip (31 December)

linie asked why g8b climbs while the h bots struggle more than before. Scripts: analysis-data `analysis/1231-g-and-h`.

- **g8b: luck on top of a small edge.** Of 214 windows since 28 December, 11 PM New York, it lost 3; its prices implied 10.2 and its usual rate 9.4. The price
  5 seconds after a buy stood 0.5c under what it had paid, as before (746 windows: 0.45c), so the buys are no better. In all 1,061 windows it lost 40, the prices implied 51 (t 1.8 on the money).
- **h3b: an ordinary dip.** Since its top at midnight of 28 December (+$3,122) it lost 17 of 46 bets and $757. The prices it paid implied 17. Before that it had lost 48 of 150, implied 54. On
  past hours (2,508 bets since September) a flat $250 loses more than that in 20% of all stretches of 54 hours.
- **The gap is still there.** The side that is ahead is 2c or more too cheap in 4% of the looks (3% until 28 December), and the market closes 9% of a gap within a minute, Bitcoin's own move taken out (11% before).
- **The two groups don't feed each other.** On 45 past days with both rules the link between their results is -0.10 (rank, p 0.56), by the hour none (914 hours). By Bitcoin's volatility or by how straight an hour was neither rule turns bad on
  past data, except that every bet on the side ahead loses in hours that end where they began (h3b's rule -16% and -9% of the money there, g8's still +0.8%).
- **h10 and h11 in their first 18 hours:** +$111 and +$54 with $1,296 and $1,185 bet and falls of $112 and $130; h3b in the same hours +$67 with $3,430 and a fall of $712. On our recorded looks since h3b's top the rules made +$104 and +$404, h3b's -$480.
  Without Bitcoin's own move all three are about zero there: no proof yet.
- **g8b's shares over 97c earn nothing:** 481 of its 1,061 buys, -$207; on past weeks 959 buys -0.05% each. The same rule up to 95c, which waits for a cheaper offer, made +$15,053 against +$13,540 there with 1,864 instead of 2,831 buys (a signal one second
  old; +$8,084 against +$7,664 with two seconds), with falls of the same size. **g12** is g8b with that limit.

### A real start with $20, and where paper is still too kind (31 December)

linie thinks of a first real test with $20 from a server in Dublin, all winnings back into the bot. Nothing live exists yet. Scripts: analysis-data `analysis/1231-twenty`, `1231-harsher`, `1231-h9-small`, `1231-twice`.

- **The smallest order is 5 shares**, for market orders too: $3 to $4 of the $20. Whole past days drawn at random, two weeks, every winning put back:

| start | v4b, 5 shares | h9, past prices | h9, at the pace of its first 70 paper hours |
| --- | --- | --- | --- |
| $20 | 18 % lose nearly all, $42 in the middle | 18 %, $76 | 38 %, $37 |
| $50 | 0 %, $77 | 1 %, $122 | 4 %, $77 |

- **h12 and h13 rehearse it with h9's rule from $20 and $50, v39 with v4b's from $20.** New settings: `min_order` (never less than 5 shares, even at the highest price the order pays) and `deposit` (fast bots: the dollars it starts with). h9's own bet, 4 to 5 % of
  the balance, passes 5 shares at about $75; until then the bet stays the same and a bad day weighs a fifth of the account.
- **What the paper orders really got.** Of 5,112 orders of the fast bots since 26 December 19 % got nothing and 5 % only a part: they get what is still in the real book when they arrive, about 140 ms after they were sent. Nobody shares that rest with them.
  With only half of it h9, h10 and h11 earn the same, g8b 5 % less, h3b half (its $250 orders take most of an offer).
- **The delay is not fixed.** Each fast order travels 24 to 93 ms (lognormal, 41 in the middle, 1 % longer) plus the exchange's 100, on a feed with its real lags: from a price to our trade 171 ms in the middle, over a second in the worst 1 %. Missing: orders
  that fail or are refused. The slow bots wait a fixed 0.3 s and then ask for the book again.
- **The slow bots took real orders more than once** (the friend's AI saw it in v26): `docs/slow-markets.md`, "Taken twice". The fast bots' simulator never did.

## Known limits

- Our reference is a proxy: the basis and TWAP error say how good it is.
  Back-filled official prices (`polysim-official`) are placed at an assumed
  time (start + 20 s, the final at the market's close time); the live poll
  records when they really appeared.
- Reference prices reach replayed bots when the Mac received them, also
  with `--feed-delay-ms`.
- **Recorder lag and holes (found 14 Dec).** Through the Mac's VPN the market
  recording ran up to 34 s late at times and dropped 12-25 times an hour.
  Before 15 Dec the replay read the recording only ~10 s ahead by receive
  time, so during such lag a bot on a 20 ms feed traded against a book 6-14 s
  old while its Chainlink price was fresh: A3's +$883 over 14-18 UTC came
  from fills on books 5 s or more old (+$1,072; on books under 1 s old it lost
  $321). Now the replay reads ahead by exchange time too, orders arriving in
  a feed hole (seq gap or dropped link, until the next full book) are refused
  with `engine.ERR_FEED_GAP`, bots hold when their book is older than
  `max_book_age_ms` (2 s), and the report gives `pnl_by_book_age` and
  `pnl_resolved_clean` (settlements without a window that lost 1 s or more).
  Fills on resting orders inside a hole cannot be known and are not
  simulated, so maker results in gap windows are doubtful; use the clean
  P&L.
- **Late feed at the exchange (15 Dec).** At 00:25-00:33, 00:54-00:59 and
  01:06-01:09 UTC every frame on the server's connections (recorder and
  paper) came ~4.1-4.3 s after its exchange timestamp, at normal volume and
  also in quiet minutes, with a correct clock (chrony), and each episode
  ended without a reconnect. A fresh connection opened during the third one
  (`polysim-lagprobe`) was just as late (p50 4.2 s), so the delay is the
  exchange's, not a queue on our connections, and reconnecting does not help.
  The exchange also closes connections with 1013 "slow consumer" / "server
  delivery lag" ~3 times an hour, with or without paper running. Takers hold
  on such books (`stale_book`, book older than 2 s); makers also pull their
  quotes when the whole feed is late (`feed_late`), a market that is merely
  quiet keeps them. Live, orders still execute in real time during such an
  episode while our view is 4 s old: the bots must sit out.
- The lock relies on Polymarket's start and end TWAP of the 15m window being
  the same stream values as the 5m windows' (same Chainlink stream and
  lookback; the bots log both so this can be checked).
