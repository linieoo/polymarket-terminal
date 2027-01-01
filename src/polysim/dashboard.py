"""Live P&L dashboard of a paper run, in the browser.

    polysim-dashboard --paper-dir data/paper --port 8787

Follows the runs in ``--paper-dir`` and the services in the ``--steady``
folders, reads their telemetry as it grows and serves a page
(``dashboard.html``) with a leaderboard of all bots and a chart for each. The
page refreshes every 10 s. Listens on 127.0.0.1 only: open it through an SSH
tunnel (``ssh -L 8787:127.0.0.1:8787 server``).

The profit of a bot has two parts that always add up to its total: realized
(``pnl``: finished positions, with fees and rewards) and unrealized (what the
open ones have made so far). The slow bots write what they have and hold every
ten minutes (``open_value``); the fast ones don't, their trades are open for a
few minutes and count once they are finished.
"""

from __future__ import annotations

import argparse
import base64
import bisect
import calendar
import fcntl
import gc
import hmac
import json
import logging
import math
import os
import threading
import time
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .carry import start_of
from .fastjson import dumps, loads
from .guard import EXCHANGE
from .guard import read as read_exchange
from .health import SPIKE_FEED_P90_MS, SPIKE_OWN_P90_MS, SPIKE_STALL_MS
from .marks import AFTER_S, BEFORE, add, gained, nothing

log = logging.getLogger(__name__)

LATER = AFTER_S.index(5)  # the price 5 s after a trade: its own column

DESC = {
    "a1": "Model taker. Buys whichever side the TWAP model prices above the ask by >3c after fees; "
          "quarter-Kelly size, max $25/order, $60/window. 5m.",
    "a1fav": "a1 limited to favourites priced 50-80c. The main candidate; never changed.",
    "a1ff": "a1fav with a flat $20 per buy (sizing test).",
    "a1fq": "a1fav, but no buys 07:00-11:00 UTC (the model takers lost in those hours on 18 and 19 Dec).",
    "a1feq": "a1fe (a1fav sized by edge), but no buys 07:00-11:00 UTC.",
    "a1fs5": "a1fav, but the model never assumes BTC is calmer than 5e-5 per root-second, so it is less confident in quiet markets.",
    "a1fcb": "a1fav with a circuit breaker: when its last 30 settled buys lost money on average it stops buying "
             "and only records what it would have bought, then resumes once those would-be buys are back in profit.",
    "a1fdl": "a1fav with a daily stop: once the day's settled loss passes $200 it buys nothing more until 00:00 UTC.",
    "a1fx": "Switch: a1fav while BTC is busy (5-minute volatility >= 1e-4); in calmer markets it trades like s1 "
            "instead (last 150 s only, exact price to beat, 80-95c, flat $20, one buy per window).",
    "s1d": "s1 that skips buys while BTC is under $15 past the price to beat (17-21 Dec: such 80c+ buys won only 73-85%).",
    "s2d": "s2 that skips buys while BTC is under $15 past the price to beat.",
    "l3d": "l3 that skips buys while BTC is under $15 past the price to beat.",
    "a1fxd": "a1fx whose calm-market mode also skips buys while BTC is under $15 past the price to beat (busy mode unchanged).",
    "a1fxm": "a1fx with a1fm8's busy-market setting: while BTC is busy it trusts the order book more (book weight "
             "0.8); in calm markets it trades like s1, exactly as a1fx.",
    "a1x": "a1 (no price filter) with a1fx's calm switch: a1 while BTC is busy, s1-style late buys at 80-95c when calm.",
    "a1f1": "a1fav that buys only one side per window: once it holds Up it never buys Down in that window (and the "
            "reverse). Since 17 Dec a1fav lost ~$1,000 in windows where it ended up holding both sides.",
    "a1fm8": "a1fav trusting the order book more (book weight 0.8 instead of 0.5): on 19-20 Dec the book was "
             "better calibrated than the model.",
    "a1fe": "a1fav sized by edge: $10 at the minimum edge, up to $30 at 5c more edge.",
    "a1fr": "a1fav that sits out choppy stretches: trades only while the leader 60 s into a window went on to win "
            "in at least 2/3 of the last 12 windows.",
    "a1fr6": "a1fr looking at the last 6 windows instead of 12.",
    "a1fv8": "a1fav that trades only while BTC is lively: 5-minute volatility at least 0.8 bp per second.",
    "a1fv10": "a1fav that trades only while BTC is lively: 5-minute volatility at least 1.0 bp per second.",
    "m1": "Maker version of a1fav. Post-only bids 3c under the model price on both sides, 20 shares, 50-80c, no fees.",
    "m1w": "m1 with bids 5c under the model price.",
    "m1one": "m1, but once filled on one side of a window it stops bidding the other side (both-sided windows lost).",
    "f1s": "5m spot-move taker. Buys the side BTC moved toward (Binance, >=10bp from the window open) at <=72c, "
           "mid-window.",
    "f1sx": "f1s measured from the official strike, ask 35-72c, looser feed gates.",
    "f3": "15m post-shakeout taker. After a dip and recovery, buys the side back in favour (55-65c best).",
    "f3x": "f3 with looser feed gates.",
    "f3k": "f3 measured from the official strike, looser feed gates.",
    "f3s": "f3 on 5m windows, 2:00-3:40 into the window.",
    "f4": "5m last-15-s leader taker (rarely trades: the leader's book is usually one-sided at 99c).",
    "f4e": "Last-minute leader: 240-280 s into a 5m window it buys the side Bitcoin is on when that is at least 5 basis points past the price "
           "to beat, the market agrees and the share still costs only 60-90c. $20, held to the end. The only fast bot whose trades were worth "
           "more 5 seconds later.",
    "f4g": "f4e with a wider net: from 3 basis points on, 240-285 s. About three times the trades, to learn sooner whether the last minute pays.",
    "s1": "'Only when confident' late taker. One $20 buy per window on an exact strike, last 150 s at 80-95c.",
    "s2": "'Only when confident' late taker. One $20 buy per window on an exact strike, last 90 s at 85-97c.",
    "s3": "'Only when confident' late taker. One $20 buy per window on an exact strike, last 240 s at 70-90c "
          "with a 5c edge.",
    "l1": "Lock taker. One $50 buy of the leader when BTC is >=3.5 sd from the strike with 20-120 s left, "
          "ask 90-99c, exchanges agree. Tiny wins, rare big loss.",
    "l1b": "l1 at $150 per buy.",
    "l2": "l1 with z >= 3 and a volatility-robust sd.",
    "l3": "l1 with z >= 3.",
    "g1": "Lock taker on the corrected price model (21 Dec): one $50 buy of the leader when BTC is >= 2 true sd past the "
          "price to beat, 20-120 s left, ask 90-99c, exchanges agree. Sells once the leader has been gone for 3 s. Like all "
          "g bots it sits out the US stock market open (9:30-10:00 New York time). 17-21 Dec replay: 519 buys, no loss; on "
          "prices real traders paid, 2 losses in 426.",
    "g1b": "g1 at $250 per buy.",
    "g2": "g1 with a wider time window: 10-240 s left, so it buys earlier and in more windows.",
    "g3": "g1 with cheaper asks: >= 1.75 sd, ask 90-98c, 20-240 s left. More often wrong than g1, but a win pays more.",
    "g4": "g1 at 70-90c: >= 1.5 sd, 20-240 s left, $25. Rare; a loss costs about 5 wins instead of 70.",
    "g5": "g6 with 20-120 s left. Ran for half an hour on 21 Dec, replaced by g8.",
    "g6": "g1 with price bands: the dearer the share, the surer it has to be (>= 1.5 sd up to 95c, 1.75 up to 98c, 2 up to "
          "99c; from 80c). 10-240 s left, $50. The most buys of the safe bots.",
    "g7": "g8 that also waits: the leader must have been sure enough for 3 s without a break. Fewer buys, fewest wrong ones.",
    "g8": "g6 that never pays more than 98c, so that a loss costs about 25 wins instead of 75. 10-240 s left, $50.",
    "g8b": "g8 at $250 per buy.",
    "g8f": "g8 that pauses while the exchange's prices reach us more than half a second late, as in the crash of 22 December, 10:18 AM.",
    "g9": "g8 with a stop: it sells at once when the price of its share falls to 50c. A wrong buy then costs about half "
          "of the stake instead of nearly all of it; now and then a right one is sold too.",
    "g10": "g8 that also compares the price with how often such a lead held (25,000 windows): it buys only when the share "
           "costs 1.5c or more less than that.",
    "g11": "g8 that buys only when the share costs 3c or more less than such a lead has been worth (25,000 windows). More than half of g8's buys have no such margin and earn nothing. "
           "On three separate stretches since 1 November these made +2.7%, +6.6% and +4.0% each. About 50 buys a day, and the bet moves with its balance and with the margin: 15% of what "
           "Kelly's formula allows, around $100 at first, $250 at most.",
    "g12": "g8b that never pays more than 95c: it waits for a cheaper offer instead. Shares at 97 and 98c were almost half of g8b's buys and lost it $207 from 21 to 31 December; on past weeks "
           "they earned nothing either, and the same rule up to 95c made as much with a third fewer buys. $250 a buy.",
    "a1g": "a1fav on the corrected price model: a test of whether any mid-window edge is left once the model is right.",
    "h1": "g8 on hourly and 4-hour windows: buys the leader in the last four minutes once the result is all but decided, up "
          "to 98c, $50. These windows pay a fifth of the fee and fewer bots trade them.",
    "h2": "Hourly value: in the last four minutes of an hourly or 4-hour window it buys the favourite whenever its price is 1c "
          "or more under the measured chance that this lead holds. Loses about one buy in ten, $50, held to the end.",
    "h2b": "h2 at $250 per buy, to see how much these smaller markets can take.",
    "h3": "Hourly value, earlier: 7-50 minutes before the end of an hourly window it buys the favourite once that costs 2c "
          "or more less than our fair price (from the volatility of the last 5 minutes to 30 days and the hour of the "
          "week). One $50 buy per window, held to the end; loses about one in four or five, at prices that pay for it.",
    "h3b": "h3 at $250 per buy, to see how much these smaller markets can take.",
    "h4": "h3 that asks for more: 3c or more under our fair price.",
    "h5": "h4 that buys again: up to five $20 buys in an hourly window, 5 minutes apart, 4-50 minutes before the end, on "
          "whichever side is 3c or more under our fair price then. Held to the end.",
    "h6": "h5 that is pickier: 5c or more under our fair price, $40 a buy.",
    "h9": "h3b made stricter, after reading all 91 of its windows and three months of other people's trades: it buys once an hour, 4 to 50 minutes before the end, and only when the favourite costs 5c or "
          "more less than our fair price. h3b's own buys lost $707 where that gap was under 4c and made $1,885 where it was more. The bet moves with its balance and with the gap: a quarter of what "
          "Kelly's formula allows, $250 at most, so a bad day cannot empty it.",
    "h10": "h3b with a bet that follows the gap: a quarter of what Kelly's formula says. With $1,000 and a favourite at 75c that is $20 where it costs 2c less than our fair price and $100 where it costs "
           "10c less, $250 at most. When the gap opens further it buys more of the same side, as soon as at least $20 are missing. On 2,600 past hours it made $57 to $92 a day, "
           "and replayed on the books of 22 to 30 December its deepest fall was a tenth of that with flat $250 bets.",
    "h11": "h10 that is pickier early in the hour, so h3b and h9 in one: with more than 40 minutes left only gaps of 5c or more count, after that everything from 2c. Over half of h3b's buys came in the first "
           "minutes of an hour and earned nothing. The best of the three in the tests: $72 to $102 a day on 2,600 past hours.",
    "h12": "h9 from $20, a rehearsal for real money: all winnings go back into the bot. Its own bet would be about 4% of the balance, but the exchange takes no order under 5 shares (about $3.20), so up to about $75 "
           "it always sends that smallest order. On past hours two weeks from $20 went broke in 18% of the cases, at the pace h9 had on paper until 31 December in 38%.",
    "h13": "h12 from $50: the same rule with more air. On past hours two weeks went broke in 1% of the cases, at h9's own pace until 31 December in 4%.",
    "h7": "h5 that sells again as soon as the market pays our fair price, after about ten minutes on average. Earns about as "
          "much as h5 in the tests, with half the swings.",
    "h8": "h7 on both sides: buys whichever side costs 5c or more less than our fair price, also the one that is behind (at "
          "30-90c), and sells at the fair price. Needs a quick reaction: with prices 5 seconds old the gain is gone.",
    "v1": "Slow value: buys favourites at 60-95c in \"Bitcoin/Ether above\" and \"between\" markets 1-7 days before their "
          "end, when they cost 2c or more less than our fair price, and holds them to the end. $20 a buy, and buys on both "
          "sides of the price so that a 1% move of the coin gains or loses only about $2.",
    "v2": "v1 that also sells early, as soon as the market pays our fair price.",
    "v3": "v1 that asks for more: at least 4c below our fair price, 2-7 days before the end.",
    "v4": "Last two hours: the same markets and the daily Up/Down, but 15 minutes to 2 hours before they end (noon in New "
          "York), when favourites at 60-98c still cost 2c or more less than our fair price. $20 a buy, held to the end.",
    "v4c": "v4 that sells as soon as the market pays our fair price. Half the gain of v4 in the tests, a third of its swings.",
    "v5": "Last three hours, either side: 15 minutes to 3 hours before noon in New York it buys whatever costs 4c or more less than "
          "our fair price (30-95c), up to five $20 buys a market 10 minutes apart, and sells as soon as the market pays our "
          "fair price. 1,083 buys from September to December: +6% each, every month up.",
    "v5h": "v5 that holds everything to the end: a bit more per buy, twice the swings.",
    "v5s": "v5 with more money on bigger gaps: $20 when a share costs 4c less than our fair price, $40 at 8c, $60 at 12c and more.",
    "v6": "h8's rule in the hourly windows of Ether, Solana and XRP: buys either side at 30-90c when it costs 4c or more less than "
          "our fair price, up to five $20 buys 5 minutes apart, and sells at the fair price.",
    "v7": "The same rule in Bitcoin's 4-hour windows, from 3 hours to 8 minutes before the end.",
    "v8": "Strikes at every full hour (\"Bitcoin above 45,800 at 10 PM\", also Ether), open for two hours: buys either side at "
          "30-95c when it costs 3c or more less than our fair price ($20, up to $60 on bigger gaps), and sells at the fair "
          "price. In ten days of real takers' prices: 265 buys, +9% each.",
    "v8w": "v8 that also buys long shots from 5c up, when they cost 4c less than our fair price. Until 31 December 2026 it sold several times into the same real bid, which hardly changed its result.",
    "v8l": "Only v8w's long shots: shares at 5 to 30c in the strikes at every full hour that cost 4c or more less than our fair price, held to the end. On the recorded books of 22 to 26 December they made all of "
           "v8w's profit and its dearer shares nothing. It loses a little in most hours and wins big when the coin suddenly runs, which is when most other bots lose.",
    "v9": "All in one, with one balance: v5's, v6's, v7's and v8's markets (strikes at noon and at every full hour, hourly and "
          "4-hour windows of four coins). Either side, 4c or more under our fair price, $20 to $60, sold at the fair "
          "price. In the test from September to December every week was up.",
    "v9b": "v9 with $100 to $300 a buy, to see how much money fits into these markets. Out of money on 23 December, stopped: a single hour cost $410, "
           "while v9 came out even with the same rule and smaller buys.",
    "v9s": "v9, but an offer must have been there for a second: right after a jump the market can know the new price before we do, "
           "and what looks cheap is not.",
    "v10": "15-minute windows of Ether, Solana and XRP (their fee is a fifth of Bitcoin's): either side, 4c or more under our "
           "fair price, $20 to $60, up to five buys a minute apart, sold at the fair price. In the test on XRP it earned 6 % a "
           "buy with prices half a second old and nothing with prices 5 seconds old, so it shows whether we are fast enough. We are not: "
           "out of money on 23 December (1,786 buys, $37,000 turned over, 2.6% lost on it), stopped.",
    "v10s": "v10, but an offer must have been there for 0.6 seconds. Out of money on 23 December, stopped.",
    "v11": "v10 for Bitcoin's 15-minute windows, where the fee is higher and others are faster. Lost 6% of what it put in.",
    "v12": "Limit orders instead of a race: in the last 12 hours before noon in New York it keeps a $20 bid 5c under our fair price on "
           "both sides of every \"above\" and \"between\" market and waits for hasty sellers, then offers what it got 2c over our "
           "fair price. No fees. In the tests from September to December: +3 to +7c a share.",
    "v12b": "v12 with $50 an order.",
    "v12s": "v12 in the strikes at every full hour, 7c under our fair price. A check: here fast traders may take our orders whenever "
            "our price is late, which would cost more than the orders earn.",
    "v12w": "v12 in the hourly and 4-hour windows of four coins, 7c under our fair price. The same check as v12s.",
    "v13": "v5 that starts 12 hours before noon instead of 3 (from 20c up), and sells by a limit order 2c over our fair price instead of "
           "taking the bid: +7 to +10% a buy in the tests of November and December.",
    "v14": "v12 and v13 in one, with one balance: buys what costs 4c or more less than our fair price, keeps $20 bids 5c under it, and "
           "sells by limit order 2c over it, from 12 hours to 15 minutes before noon in New York.",
    "v14b": "v14 with $100 an order.",
    "v15": "Everything that passed the tests, with one balance: v14's limit orders in the noon markets, and v9's rule in the strikes at "
           "every full hour and the hourly and 4-hour windows. $20 to $60 a buy.",
    "v15b": "v15 with $50 to $150 a buy.",
    "v16": "The calm version of v14: never more than one $20 order on a side of a market, and it sells to anybody who pays our fair price. "
           "In the tests of November and December: +$22 to +$39 a day, 72 to 84% of days up, worst day -$39 to -$100.",
    "v16b": "v16 with $50 an order: +$37 to +$66 a day in the tests.",
    "v16c": "v16 with $100 an order: +$50 to +$97 a day in the tests.",
    "v17": "The calm all-in-one: v9's rule in every slower market and v16's limit orders at noon, one balance, never more than one $20 order on a "
           "side of a market. On past trades (17 September to 20 December): +$79 a day when always two seconds late, +$187 when first at every offer.",
    "v17b": "v17 with $50 an order: +$126 to +$265 a day on past trades.",
    "v18": "The calm rule in the 15-minute windows of Ether, Solana and XRP: 4c or more under our fair price, one $20 order on a side, sold from "
           "1c under the fair price on. It needs speed: on the trades since the new exchange it earned $138 a day with prices one second old and "
           "lost $106 a day with prices three seconds old.",
    "v18b": "v18 from 6c under our fair price: half the trades.",
    "v18c": "v18 that buys only when a gap has just opened: what it has disagreed on with the market for the last five minutes is taken out of its "
            "fair price first. In the tests nearly every day was up, but it needs speed too.",
    "v19": "v17 with half of its usual disagreement with the market (last five minutes) taken out of its fair price, from 3c on. On past trades "
           "(17 September to 20 December) a little more money than v17 with less swing: +$92 to +$204 a day.",
    "v19b": "v19 with $50 an order: +$132 to +$269 a day on past trades.",
    "v20": "v18c in the 5-minute windows of Ether, Solana and XRP. The biggest gain of all in the tests with prices one second old, nothing with "
           "prices three seconds old: this bot shows how fast we are.",
    "v18d": "v18c that only takes gaps the coin itself has just opened (its last five seconds moved the fair price by 1c or more towards the buy). "
            "A quarter fewer buys for about the same profit in the tests, and a little more when it is two seconds late.",
    "v20b": "v20 that only takes gaps the coin itself has just opened, like v18d.",
    "v21": "v19 from 2c under our fair price on, made to survive an old price: it asks for 4c in busy markets and never buys right after the coin moved "
           "against the buy. $20 an order: +$99 to +$202 a day on the trades of 17 September to 20 December.",
    "v21b": "v21 with $50 an order: +$143 to +$269 a day on past trades.",
    "v22": "v19 from 2c under our fair price on, everywhere: +$118 to +$202 a day with $20 an order on the trades of 17 September to 20 December, if our price is "
           "no older than a second. If v21 does better than this one, our price is late.",
    "v22b": "v22 with $50 an order: +$170 to +$270 a day on past trades.",
    "v23": "The same idea days ahead: strikes that end at noon, 3 to 72 hours before, and \"will Bitcoin (Ether) hit $X\" markets. Our price alone is not good "
           "enough there, so it takes out what we disagreed on over the last hour and buys only when the market has just moved 2c away from that. One $20 "
           "order on a side, sold as soon as somebody pays our fair price again, half an hour later on average. +$44 to +$109 a day on past trades.",
    "v23b": "v23 with $50 an order: +$87 to +$272 a day in the tests.",
    "v24": "v23 that waits for 4c instead of 2c: a third of the buys, half as much again on each.",
    "v25": "v22 that listens to the market more: everything we disagreed on over the last five minutes is taken out of our price (v22: half), and it sells at our "
           "fair price instead of 1c under it. The calmest version on past trades: +$109 to +$215 a day with $20 an order.",
    "v25b": "v25 with $50 an order: +$149 to +$274 a day on past trades.",
    "v26": "v23 that holds out for 1c more than our fair price before it sells, an hour on average. A little more money in the tests (+$56 to +$147 a day), but its worst "
           "day was -$208 instead of -$20. Until 31 December 2026 it sold several times into the same real bid: about half of the +$294 it had by then is not real, maybe all of it.",
    "v27": "v23 that compares with the last four hours instead of one, and in \"will Bitcoin hit $X\" markets takes out what we disagree on in a way that fits their "
           "prices (we are far off there, and by a different number of cents at every price). The best of the days-ahead bots in the tests: +$68 to +$159 a day with "
           "$20 an order, also better in October, which was not used for choosing. Binds twice as much money as v23.",
    "v28": "v17 that buys from 2c under our fair price on instead of 4c and sells at the fair price. On every live offer of the night of 22 December the best of the "
           "v rules, though only about even, but not in the hardest tests on past trades: this bot shows which of them is right. +$130 to +$223 a day on past trades.",
    "v30": "v28 that buys only where buyers and sellers are at most 2c apart. On the live offers of the night of 22 December wide books lost and tight ones "
           "earned, but that was one night.",
    "v29": "v25 with Binance's futures price built in: the futures run a second or two ahead of the coin's own price, so some offers that look cheap to v25 are not. "
           "About 5% more profit on the trades of 18 November to 20 December.",
    "v29b": "v29 with $50 an order.",
    "v18e": "v18c with Binance's futures price built in, like v29. On the live offers of the night of 22 December that made the short windows better.",
    "v20c": "v20 with Binance's futures price built in, like v18e.",
    "v31": "v19 again, with a clean record from 22 December on: the calm all-in-one with half of its usual disagreement with the market (last five minutes) taken out of "
           "its price, one $20 order on a side, from 3c on. +$92 to +$204 a day on past trades, about zero on the live books of the first day.",
    "v32": "v22 again, with a clean record: v31 from 2c under our price on. More trades, less on each.",
    "v33": "v29 again, with a clean record: all of the usual disagreement taken out, sold at our fair price, with Binance's futures price built in.",
    "v34": "What is left of the v bots' rule after two days on paper: only the markets where it held up in every test. Buys what costs 4c or more less than our fair price and "
           "holds it to the end. In the strikes at every full hour (Bitcoin, Ether) either side, long shots from 5c too; in the noon markets and Bitcoin's 4-hour windows only the "
           "side that leads. No 15-minute and hourly windows: that is where the others lost. One $20 order on a side. +$19 to +$67 a day on a month of past trades, 60 to 80% of days up.",
    "v34b": "v34 with $50 an order.",
    "v9h": "v9 that never sells early: every share is held to the end. A buyer who pays our fair price usually knows more than we do, so early sales cost the v bots 2 to 3c a share. "
           "On the recorded prices of 22 to 25 December that made about 1.7 times as much as v9.",
    "v35": "Only the side that is ahead (50c or more) in all of v9's markets, from 4c under our fair price on, one $20 order on a side, held to the end. From 22 to 25 December that side made "
           "6c a share (±1.8) and was up on each of the four days, while the side that is behind made nothing. On the recorded prices of these days its cash never fell under $790. "
           "At most $160 on everything that ends in the same hour (since the afternoon of 25 December): the four coins move together, so that is one bet. "
           "On a month of past trades +$63 a day if it is first at every offer, about zero in the hardest test.",
    "v35b": "v35 with $50 an order, at most $255 on everything that ends in the same hour.",
    "v36": "v35 without what lost it money: only the 1-hour and 4-hour windows of four coins (at the strikes and at noon a gap of 4c turned out to be worth nothing), only the side that is ahead, from 5c under our "
           "fair price on, held to the end. $40 a buy, at most two in a market and $160 on everything that ends together; all of it moves with its balance.",
    "v37": "Two ideas on one balance that win at different times: v36's side that is ahead in the 1-hour and 4-hour windows, and v8l's long shots at the full-hour strikes. $20 to $40 a buy, at most $160 on "
           "everything that ends together, moving with its balance. On the recorded books of 22 to 26 December it was up on each of the five days, but four fifths of the profit came on the 22nd.",
    "v38": "h11's idea for the other coins: Ether, Solana and XRP in the last 40 minutes of their 1-hour windows, and all four coins in the 4-hour windows. Only the side that is ahead, from 3c under our fair "
           "price on, and the wider the gap the bigger the bet (15% of Kelly's formula, $250 at most). The coins move together, so everything that ends at the same time gets $300 at most. It earned in both "
           "halves of 76 past days, but nothing on our own books of 22 to 30 December: a try.",
    "r1": "Lives on rewards: Polymarket pays people whose orders wait near the middle of a book. r1 keeps a $25 bid and offer in up to 36 small, quiet markets where few others do (politics, films, "
          "technology and so on, no weather) and looks once a minute. The profit is the reward less what the takers' trades cost it. Needs no speed. Since the evening of 22 December none of the r bots "
          "goes into a market on its first day (the price is still being found, that made most of the first losses), into markets on what somebody will say, into the last four days of a market (since 25 December also: of the day its question asks about), or where the price has moved more than 12 cents since yesterday. Since 23 December they sell their oldest shares when cash falls under $300, so that they never run out of money for orders.",
    "r2": "r1 with $50 in up to 18 markets and orders closer to the middle: more reward, more trades against it.",
    "r3": "r1 with $50 in up to 18 markets.",
    "r4": "r3 with orders further from the middle: less reward, fewer trades against it.",
    "r5": "r3 only in the calmest markets: at least two weeks to the end and less than $5,000 traded a day.",
    "r6": "r1 with orders closer to the middle, only in markets where less than $500 is traded a day: they pay about as much, and hardly anybody trades there.",
    "r7": "Like some real reward farmers: r1 with orders closer to the middle, and whatever gets filled is sold again at once to the best bid. That costs 1 to 2 cents a share, "
          "but the money is free for new orders. (Wound down for a few minutes on the morning of 23 December.)",
    "r8": "r1 with orders closer to the middle, only in markets where one side costs 3 to 15 cents: a filled order hurts least there.",
    "r9": "r1 with orders closer to the middle, but always behind at least 50 shares of other people, so they are hit first. Its paper result should be the closest to the real one.",
    "r10": "The same $1,000 stands behind orders in up to 150 markets at once, which the exchange allows and the real farmers do. 100 shares a side, no sport, coins or stocks. "
           "What gets filled is offered near the middle, and sold to the best bid only when cash falls under $300. (Sold most of what it held on the morning of 23 December.)",
    "r11": "r10 with only 25 shares a side: less reward, but it should still win when only people who know more trade with us.",
    "r12": "r10 with 500 shares a side in markets that run for at least two weeks more: like the large wallets that are paid every night and hardly ever filled. The boldest of them. "
           "(Sold most of what it held on the morning of 23 December.)",
    "r13": "r1 that looks every 15 seconds instead of once a minute, to see whether it gets out of the way in time when a price moves.",
    "r14": "r2 that looks every 15 seconds.",
    "r15": "r11 that looks every 15 seconds.",
    "r16": "r14 in up to 75 markets, but only where the less likely side costs 10 to 30 cents: near 50 cents a filled order costs the most.",
    "r17": "r15 only where the less likely side costs 10 to 30 cents.",
    "r18": "Everything the other r bots have taught so far: small orders of 25 shares close to the middle, only in markets that promise at least $5 a day (a market costs about the same whatever it pays), a look every 15 seconds. "
           "What it holds is offered near the middle, and the oldest is sold when cash falls under $300.",
    "r19": "r13 only where less than $2,000 is traded a day. The sturdiest of 20 rules on 40 hours of recorded prices: about $125 a day, and still $100 if every filled order had lost twice as much.",
    "r20": "r19 with only $300, in up to 24 markets and with orders a little further out (half of the largest distance that is paid). A rehearsal for a small test with real money.",
    "r21": "r20's rule with $1,000, in up to 80 quiet markets. From 26 to 30 December the r bots whose orders kept the most distance from the middle earned the most, and r20 made as much with $300 as others with $1,000.",
    "t1": "Elon Musk's post counts (\"how many tweets from ... to ...?\"). It takes his posts so far, adds his usual pace for the hours left, and buys a bucket (or its No) for $20 once it "
          "has cost at least 3c less than that for half an hour. Held to the end. No race: it looks once a minute and waits until he is silent. On the past 13 months: +20% on the money, about $135 a "
          "week, 70% of the weeks up, August and September down.",
    "t2": "t1 that trusts its own count only half: the other half of its price is the market's. From 2c on. On past markets +21%, about $105 a week.",
    "t3": "t1 that sells again when somebody pays 5c more than the fair price. On past markets +27%, about $180 a week.",
    "t4": "t1 for cheap buckets only: Yes shares that cost at least a quarter less than they are worth. Loses most of its bets, a hit pays many times the stake. On past markets +41%, about $125 a week.",
    "t5": "t1 with up to four buys of $10 in the same bucket, twelve hours apart. On past markets +22%, about $180 a week.",
    "t6": "t1 on Donald Trump's posts on Truth Social: the same kind of market and the same counter, but much smaller. On 70 past markets +21% on the money, about $55 a week.",
    "t7": "t6 that sells again when somebody pays 5c more than the fair price, like t3. On past markets +24%, about $60 a week.",
    "t8": "t2 on Donald Trump's posts: half our count, half the market's price, from 2c on. On past markets +32%, about $70 a week.",
    "t9": "The best rule of three separate tests (Elon Musk, Donald Trump and six other accounts, 660 past markets): buys Yes or No when it costs at least a quarter less than it is worth, and sells again when somebody pays 5c more than "
          "the fair price for half an hour. On Musk's past markets +49% on the money, about $190 a week.",
    "t10": "t9 on Donald Trump's posts. On past markets +48%, about $70 a week.",
    "t11": "t9 with up to four buys of $10 in the same bucket, twelve hours apart: more money at work.",
    "k1": "Follows Kalshi, the larger exchange for US weather: its prices for the day's highest temperature run 10 to 60 minutes ahead of Polymarket's. Every 20 seconds it turns them into a price for each range, goes half of the way "
          "from Polymarket's price to that one, and buys Yes or No for $20 when the offer is 4c cheaper. Eight cities where both read the same thermometer, held to the end. On real trades of 62 days: Yes +4c a share (+27% of the money), "
          "No +2c (+3%), the first two weeks down. Played through the last nine days: +$1,228, half of the bets come in, a win brings $34, a loss costs $19.",
    "k2": "k1 that counts only Kalshi's fresh moves of the last hours: a gap between the two prices that has always been there is ignored. No buys from 5 to 9 in the morning. The only one of the two rules that was up in the old "
          "days and in the new ones with every setting tried. Last nine days: +$1,028, 55% of the bets come in, a win brings $25, a loss costs $18.",
    "k3": "k2 for the big moves only: from 7c on, $50 a bet. Last nine days: +$1,633, 54% come in, a win brings $50, a loss costs $38.",
    "k4": "The moonshots of k1: Yes shares for 20c at most, $10 each. Four of five are lost, a hit brings about $86. Last nine days: +$591.",
    "k5": "k1 for the day's lowest temperature in six cities, only Yes, until 5 in the morning. Thin books and few bets, but up in all four parts of the test.",
    "k6": "The calm one: k1 that sells as soon as somebody pays 3c more than the fair price. Last nine days: +$897 with half of k1's swings, 54% of the bets won, a win brings $22, a loss costs $14.",
    "k7": "k1 from 7c on with $50: fewer and bigger bets. Last nine days: +$1,094, half come in, a win brings $66, a loss costs $41.",
    "k8": "k2 in New York, Chicago and Dallas, where Kalshi reads another thermometer than Polymarket. Good on the older days, zero in the last nine: here to see which is true.",
    "k9": "k1 during the day only, from 9 in the morning to 5 in the afternoon, when the thermometer decides. Last nine days: +$821, 56% come in, a win brings $24, a loss costs $19.",
    "k10": "k1 and k2 mixed: Kalshi's fresh moves count most, old gaps a little. Last nine days: +$854, 51% come in.",
    "k11": "k1 with Google's news on top: its fair price goes half of the way to Kalshi's and then further with what is new in Google's newest hourly weather forecast. From 4c on, $20 each. In the 53 days before 17 December the two "
           "together made +$2,958 where Kalshi alone made +$1,204, since then both the same.",
    "k12": "k2 with Google's news on top: only Kalshi's fresh moves and what is new in Google's newest hourly forecast count. In the 53 days before 17 December +$2,683 where Kalshi alone made +$329, since then both about the same.",
    "w1": "tomorrow's lowest temperature, 8c under the price of a mix of ten weather models.",
    "w2": "moonshots on the day's highest temperature between 8 and noon at the place, after a mix of ten weather models. w8 is the tested version.",
    "w3": "No on the day's highest temperature between 8 and noon at the place, after a mix of ten weather models. w5 is the tested version.",
    "w4": "tomorrow's highest temperature after every new run of Google's model.",
    "w5": "The calm half of our best weather rule. Google computes a new weather forecast every hour; what is new in the latest one is not in the prices yet. Buys No on the day's highest temperature in 48 cities, from the day before until 1 in the "
          "afternoon, when it is 6c too cheap by that, for $20, held to the end. In 53 past days +6% on the money, on the offers of 17 to 26 December +$238: 73% come in, a win brings $10, a loss costs $20.",
    "w6": "The other half of w5's rule: Yes on the day's highest temperature, from midnight until 1 in the afternoon at the place, 6c too cheap, for 50c at most, $20 each. Only every third comes in, but a win brings $44 and a loss costs $20. "
          "In 53 past days +15% on the money, on the offers of 17 to 26 December +$368.",
    "w7": "w5 for the clear cases only: from 8c on, with $50. On the offers of 17 to 26 December +$328: 81% come in, a win brings $23, a loss costs $46.",
    "w8": "Moonshots after Google's newest forecast: Yes on the day's highest temperature for 35c at most when it costs at least a quarter less than it is worth, $10 each, from midnight until 1 in the afternoon. "
          "Three of four are lost, a hit brings $38. On the offers of 17 to 26 December +$178.",
    "w9": "No on the lowest temperature of the day after tomorrow, bought in the afternoon and evening, when Google's newest forecast makes it 5c too cheap. $20 each, 88% come in, a win brings $5, a loss costs $20. Few bets in thin books.",
    "w10": "Yes on the day's lowest temperature between 8 in the morning and 1 in the afternoon, after Google's newest forecast, from 5c on, $20 each. Two of three come in, a win brings $11, a loss costs $13.",
    "w11": "The calmer w6: it sells as soon as somebody pays 2c more than the fair price, so two of three bets end in profit. On the offers of 17 to 26 December +$425: a win brings $32, a loss costs $14.",
    "w12": "w5 right after the news: it buys only in the half hour after a new forecast from Google has come in, from 5c on. On the offers of 17 to 26 December +$396: 75% come in, a win brings $10, a loss costs $20.",
    "q1": "Will it rain in Boston tomorrow? Kalshi, the other exchange, asks the same for the same weather station and trades far more of it, so its price knows more. Buys Yes or No here when it has cost 4c less than Kalshi's price says "
          "for more than a minute, $20 a bet, held to the end. (Until 28 December it bought at first sight, and twice took No in the very minute the rain began.) On the real trades of 128 past days +21% on the money.",
    "q2": "q1 for tomorrow's average gas price in the US. On the real trades of 71 past days +61% on the money, about $8 a day: 88% come in, a win brings $14, a loss costs $16. Others hunt the same offers, so expect less.",
    "q3": "q1 for the Rotten Tomatoes score of new films. On the real trades of 46 past films +50% on the money, about $50 a film: 60% of the bets come in, a win brings $23, a loss costs $14. Others hunt the same offers, so expect less.",
    "q4": "q1 for the number of ships that pass Suez, Panama, Hormuz and two more straits in a week. It buys only from the week's Tuesday on: before that nobody knows anything yet. On the real trades of five past weeks +27% on the money: "
          "61% come in, a win brings $16, a loss costs $14.",
    "q5": "Rain, gas price, films and ships together with one balance, already from 2c on, $20 a bet, at most $100 in one question. The only q bot that still buys at first sight: a comparison for q9.",
    "q6": "Rain, gas price, films and ships together with $50 a bet, from 4c on: how much money do these small markets take?",
    "q7": "The careful one: rain, gas price, films and ships from 2c on, but measured by the price at which somebody on Kalshi really buys, not by the middle between its bids and offers.",
    "q8": "Rain, gas price, films and ships from 4c on, but it sells as soon as somebody here pays what Kalshi's price says a share is worth: the money is free again sooner.",
    "q9": "q5 with a minute's patience: when it begins to rain, Polymarket's price falls within seconds, but Kalshi's is read once a minute, so what looks cheap in that minute is the lost side. What is still cheap after a fresh look is bought.",
    "e1": "Does what the experts do. Every trade on Polymarket is public, with the wallet behind it, and some wallets keep winning in slow questions: charts, economy, world news, who says what. When a wallet with a good record from at least ten "
          "finished questions buys something, it buys the same for $20, at most 3c dearer, unless another expert has bought the other side, and holds it to the end. Only questions that end within 30 days. "
          "On the real trades from February to December +$28 a day: 72% come in. Following just anybody that way brings a little too, so expect less.",
    "e2": "e1 for questions that end within a week: the money is free again sooner. On past trades +$22 a day, 73% come in.",
    "e3": "e1 that sells a day after the buy: half of what the experts know is in the price by then, and the money is free again. On past trades +$27 a day.",
    "e4": "The calm one: e1 that sells as soon as it is up 10c a share, and after two days in any case. On past trades +$32 a day, 71% of the bets end in profit, the worst fall was $157.",
    "e5": "e4 with $50 a bet: how much money do these markets take? On past trades +$49 a day, worst fall $336.",
    "e6": "The wide net: e1 for $10 a bet after many more wallets, also those with a shorter or less clear record, in questions that end within two weeks. On past trades +$20 a day, up in 45 of 48 weeks.",
    "e7": "Moonshots of the experts: e1 only when a share costs 30c at most, $10 a bet. Three of four are lost, a hit pays three times the bet or more. On past trades +$9 a day.",
    "e8": "e1 for money and technology only: company results, inflation, interest rates, the best AI model, app store charts, polls. On past trades +$8 a day.",
    "e9": "e1 for show business and talk only: Netflix, music charts, films, awards, what somebody will say, how many posts somebody makes. On past trades +$15 a day.",
    "e10": "e1 for world news, politics and elections only. On past trades +$6 a day.",
    "e11": "e1 only in the first hour after an expert's buy. On past trades +$20 a day.",
    "e12": "e4 in the large questions, over $400,000 traded. The past trades of those were not tested, so this one is a try.",
    "e13": "What is left of e1 after checking 313 real bets of the e bots: only buys that are less than 4 hours old, only while the price is within 3c of what the expert paid, and no tweet counts or questions on "
           "what somebody will say. The 126 bets like that made 1.7%, all the others lost 13%.",
    "v4b": "v4 at $200 per buy, taking all offers that are still 2c under our fair price.",
    "v39": "v4b from $20, a rehearsal for real money: a fifth of the balance per buy like v4b, never less than the exchange's smallest order of 5 shares (about $4), all winnings go back into the bot. "
           "Past fortnights with 5 shares a buy ended at $42 in the middle, 18% lost nearly everything.",
    "c3r": "5m+15m pair in the last 5 min of a 15m window (15m Up + 5m Down or the mirror). Pays $1 at least, "
           "$2 if BTC ends between the two strikes. Buys only riskless pairs (cost < 99c).",
    "c3b": "c3r's pair, also when it costs up to 4c over $1 if the chance of the $2 band makes it worth it. "
           "Worst case a few cents per pair.",
    "c3h": "c3r's pair, also when it costs up to 3c over $1 if the chance of the $2 band makes it worth it. "
           "Worst case a few cents per pair.",
}
for _day, _bots, _why in (
    (22, "v18 v18b v18c v18d v18e v20 v20b v20c",
     "together the eight bots for 5- and 15-minute windows of small coins lost 7.5% (±1.5) of the money they put in: others are faster there."),
    (22, "v19 v19b v21 v21b v22 v22b v25 v25b v29 v29b",
     "our simulator filled its limit orders at noon at prices nobody offered, so its record is too good. v31, v32 and v33 run the rules again."),
    (25, "v11", "it holds nothing any more and there is nothing to win here."),
    (25, "v32", "out of money. Selling at our fair price cost it 7c a share against waiting for the end, $1,170 in its last 28 hours."),
    (25, "v33", "out of money. What it bought was worth less than it paid, held to the end or not."),
    (25, "v9h", "it counted every coin by itself, but the four coins move together, so an hour was one bet of up to $417. Two hours in a row went against it, and after five hours $420 of its $1,000 were gone. "
                 "v35 keeps the half of its rule that earns: only the side that is ahead."),
    (25, "v30", "out of money. Selling at our fair price cost it $1,425 in three and a half days: with every share held to the end it would be up about $500."),
    (26, "a1", "out of money, and 6,312 trades have said it all: each of its buys was worth 1.6c a share less within five seconds."),
    (26, "s1", "1,671 trades have said it all: its buys were worth 1c a share less within five seconds."),
    (26, "h1", "28 windows in four days, about zero: too few to learn anything from."),
    (26, "h2b", "out of money ($245 left, its orders cost $250). h2 goes on with the same rule."),
    (26, "h3", "h3b is the same bot with bigger bets: they shared 89 of 91 windows."),
    (26, "h4 h5 h7", "reading every trade of the hourly bots showed that gaps under 5c are worth nothing there. h6 and h9 go on from 5c."),
    (26, "h8", "+$30 in 69 windows. It also buys the side that is behind, where a gap turned out to be worth nothing. h6 and h9 go on with the side that is ahead."),
    (26, "g2", "it bought in the same windows as g1, and in 123 more that made $28 together. Most of its profit is one lucky window on 22 December."),
    (26, "g6", "it bought in the same windows as g8, and in 175 more at 98-99c that made $41 together."),
    (26, "g8f", "in the 411 windows it shared with g8 it made $85 and g8 $83: waiting while prices are late changes nothing."),
    (26, "g9", "in the 569 windows it shared with g8 it made $139 and g8 $142: the stop changes nothing."),
    (26, "c3r", "no such pair for under a dollar since 21 December."),
    (26, "c3h", "26 pairs since 21 December lost $82. c3b goes on with the same idea."),
    (26, "v1 v2 v3", "a few trades in five days, about zero. v24 and v26 go on with markets days before their end, with a better price."),
    (26, "v4 v4c", "v4b buys the same shares with more money and holds them, which made more."),
    (26, "v5 v5s", "v5h bought the same shares and held them, which made more than twice as much."),
    (26, "v6", "260 positions, about zero. It also buys the side that is behind, where a gap turned out to be worth nothing. v36 keeps the side that is ahead, from 5c on."),
    (26, "v7", "either side of Bitcoin's 4-hour windows: 28 markets, -$100. v36 buys only the side that is ahead there."),
    (26, "v8", "its buys at 30-95c were worth 2.4c a share less after five minutes. What earns in these markets are the long shots: v8w and v8l go on."),
    (26, "v9s", "in the 608 positions it shared with v9 it made $147 and v9 $351: waiting a second only costs."),
    (26, "v12", "the same orders as v12b with $20 instead of $50."),
    (26, "v13", "v14 does the same and keeps orders resting besides, and made more with the same shares."),
    (26, "v15 v15b", "it was v14 and v9 with one balance, and both go on by themselves."),
    (26, "v16", "v16b and v16c are the same bot with bigger orders."),
    (26, "v17 v28 v31", "held to the end its buys would have made a little, selling them at our fair price turned that into a loss."),
    (26, "v17b", "v17 with bigger orders, down $974: its buys lost money sold early and held."),
    (26, "v34 v34b v35 v35b", "at the strikes and at noon a gap of 4c turned out to be worth nothing: the price does not come our way afterwards. v36 is what is left, from 5c on."),
    (26, "v23 v23b v27", "v26 is the same rule but holds out for 1c more when it sells, and made $236 where v23 lost $50."),
    (25, "r10 r12", "people who know more take its large orders, and in three days that cost more than the rewards brought."),
    (30, "l1", "it still ran on our first price model, which was too sure of itself, and lost $216 in its last four days. g1 is the same rule with the corrected price and is up."),
    (30, "v9", "out of money. Shares at 30 to 50c cost it $1,610, more than everything else made. v36 and v38 buy only the side that is ahead."),
    (30, "v16b v16c", "v12b and v14 keep the same orders in the book and hold on to more of what they win. These two were down $452 and $660."),
    (30, "v37", "it was v36 and v8l with one balance, and both go on by themselves."),
    (30, "v24", "v26 is the same rule, buys from 2c on and holds out for 1c more when it sells: it made $305 where this one lost $104."),
    (30, "r2 r7 r9 r16", "its orders stood too close to the middle, where people who know more take them: since 26 December that cost more than the rewards brought. The r bots that keep more distance are up."),
    (30, "w1 w2 w3 w4", "a guess from before we could read Google's past forecasts. On those it lost, so it bought nothing after 27 December, and its last bets are decided."),
    (30, "e1 e2 e3 e4 e5 e6 e9 e10 e11", "copying good wallets like this doesn't work: they buy with waiting orders, and right after their buy the next share costs 7c more. The e bots' 313 real bets lost 5%, the later "
     "they followed the more. e13 goes on with the few that did work."),
):
    for _b in _bots.split():
        DESC[_b] = f"Stopped on {_day} December: {_why} Its rule: {DESC[_b]}"
KEY_PARAMS = ("series", "min_price", "max_price", "min_ask", "max_ask", "edge_min", "half_spread", "usd",
              "max_order_usd", "max_window_usd", "min_order", "deposit", "only_last_s", "value_edge", "max_buys", "sell_edge", "both_sides",
              "z_min", "z_min_95", "z_min_98", "z_for_ms", "exit_z",
              "vol_model", "min_move_bp")


def describe(bot: str, run: dict | None) -> str:
    if bot in DESC:
        return DESC[bot]
    if not run:
        return ""
    p = run.get("params") or {}
    keys = ", ".join(f"{k} {p[k]}" for k in KEY_PARAMS if k in p)
    return f"{run.get('strategy', '')}: {keys}"


def market(run: dict | None) -> str:
    """The kind of market a bot trades, from the settings it started with (CATS on the page)."""
    if not run:
        return "other"
    if own := {"R-rewards": "rewards", "T-tweets": "tweets", "W-weather": "weather", "Q-twins": "small questions", "E-experts": "experts"}.get(run.get("strategy")):
        return own
    p = run.get("params") or {}
    noon = "days ahead" if float(p.get("max_hours") or 0) > 24 else "daily"
    names = {"5m": "5 min", "15m": "15 min", "1h": "hourly", "4h": "hourly", "strikes": "hourly", "noon": noon, "hit": "days ahead"}
    found = {names.get(k.strip(), "other") for k in str(p.get("kinds") or p.get("series") or "").split(",")}
    return found.pop() if len(found) == 1 else "5 + 15 min" if found == {"5 min", "15 min"} else "mixed"


def clip(pts: list, frm: int | None, to: int | None) -> list:
    """The points in [frm, to], led by the last point before frm (the value at the left edge)."""
    if frm is None and to is None:
        return pts
    lo = bisect.bisect_left(pts, frm, key=lambda p: p[0]) if frm is not None else 0
    hi = bisect.bisect_right(pts, to, key=lambda p: p[0]) if to is not None else len(pts)
    return pts[max(0, lo - 1):hi]


def thin(pts: list, n: int = 500) -> list:
    """At most about n points: the series cut into n/2 equal runs, each
    keeping its lowest and highest point (in time order), so peaks and
    drawdowns survive; the first and last points are always kept. The y
    value is each point's second field (cumulative P&L)."""
    if len(pts) <= n:
        return pts
    buckets = max(1, n // 2)
    step = len(pts) / buckets
    ys = [p[1] for p in pts]
    keep = {0, len(pts) - 1}
    for i in range(buckets):
        a = int(i * step)
        part = ys[a:int((i + 1) * step)]
        if part:
            keep |= {a + part.index(min(part)), a + part.index(max(part))}
    return [pts[i] for i in sorted(keep)]


def about(r: dict) -> tuple:
    """(market, Yes or No, the market's end in ms) of what a slow bot's fill ``r`` bought or sold."""
    info = r.get("market_info") or {}
    end = info.get("end")
    side = "" if "yes" not in info else ("Yes" if r["asset"] == info["yes"] else "No")
    return r.get("slug") or r.get("market", ""), side, int(end * 1000) if end else None


def held(fills: list) -> float:
    """Shares left of an asset's fills ([ts, side, price, shares, fee, liquidity])."""
    return sum(f[3] if f[1] == "BUY" else -f[3] for f in fills)


class Tracker:
    """Settled P&L per bot from telemetry rows (fills and settlements).

    ``slow``: rows of the slow bots, which hold a position for hours and may sell it long before the market's end. They
    write a settlement only for what they still hold then (the paper engine writes one for every asset it traded), so a
    position is finished once all of it is sold. And the chart gets one point per position, at the moment it was finished,
    instead of one per trade."""

    def __init__(self, slow: bool = False) -> None:
        self.slow: set[str] = set()  # its slow bots
        self._slow = slow
        self.cost: dict[tuple[str, str], float] = defaultdict(float)  # (bot, asset) -> money in (fees included)
        self.fees: dict[str, float] = defaultdict(float)
        self.fills: dict[str, int] = defaultdict(int)
        self.last_fill: dict[str, int] = defaultdict(int)  # ms
        self.maker: dict[str, int] = defaultdict(int)  # maker fills
        self.rebate_base: dict[str, float] = defaultdict(float)  # taker fee our maker fills generated
        self.capital: dict[str, float] = defaultdict(float)  # buys incl. fees
        self.pending: dict[tuple[str, str], list] = {}  # (bot, market) -> [net P&L, fees] of its settled assets
        self.seen_asset: set[tuple[str, str]] = set()
        self.windows: dict[str, list[tuple[int, float]]] = defaultdict(list)  # bot -> [(settle ts, net P&L)]
        self.wfees: dict[str, float] = defaultdict(float)  # fees of settled windows
        self._last_market: dict[tuple[str, str], int] = {}
        self.known: set[str] = set()  # every bot of the run, also before its first fill
        self.runs: dict[str, dict] = {}  # bot -> its bot_run row (strategy, params)
        self.bankroll: dict[str, float] = {}  # bot -> what it started its newest run with
        self.carries: set[str] = set()  # bots whose row says that itself, as all do since 26 Dec 2026 (carry.start_of)
        self.full_series: dict[str, list] = {}  # the last snapshot's unthinned chart series, for ranges
        self.full_trades: dict[str, list] = {}
        self.run_pnl: dict[str, float] | None = None  # bot -> settled P&L of its newest run (None: all windows)
        self.open_fills: dict[tuple[str, str], list] = defaultdict(list)  # (bot, asset) -> [ts, side, px, sh, fee, liq]
        self.trades: dict[str, list] = defaultdict(list)  # bot -> [ts, pnl, side, price, shares, won]
        self.positions: dict[str, list] = defaultdict(list)  # bot -> settled positions (see _position)
        self.worth: dict[str, list] = defaultdict(list)  # bot -> [(ts, its whole profit, open shares included)], as often as it wrote it
        self.rewards: dict[str, list] = defaultdict(list)  # bot -> [(ts, dollars for orders that rest in the book)]
        self.fixes: dict[str, list] = defaultdict(list)  # bot -> [(ts, dollars, why)] taken back, because what made them could not have happened
        self.full_total: dict[str, list] = {}
        self.about: dict[str, tuple] = {}  # asset -> (its market, Yes or No, the market's end in ms), where a fill says so
        # bot -> for each of marks.AFTER_S: fills, shares, dollars their worth then was above what they cost (fee included)
        self.marks: dict[str, list[list[float]]] = defaultdict(nothing)
        self.past: Tracker | None = None  # the finished runs this one begins with (merged), whose rows come first in every list
        self.told: dict[tuple[str, str], tuple] = {}  # the part of a bot's chart that only depends on them (_tell)
        self.last = 0  # the newest row's time, ms
        self.n = 0  # rows taken in, and how many of each bot: equal numbers mean that nothing changed
        self.changed: dict[str, int] = defaultdict(int)

    def row(self, r: dict) -> None:
        t = r.get("type")
        self.n += 1
        self.last = max(self.last, r.get("ts") or 0)
        self.changed[r.get("bot_id", "")] += 1
        if t == "bot_run":
            self.known.add(r["bot_id"])
            self.runs[r["bot_id"]] = {"strategy": r.get("strategy", ""), "params": r.get("params") or {},
                                      "start": r.get("start")}
            if (r.get("params") or {}).get("bankroll") or r.get("deposit") is not None:
                self.bankroll[r["bot_id"]] = start_of(r)
            if r.get("deposit") is not None:
                self.carries.add(r["bot_id"])
        elif t == "fill":
            bot, asset = r["bot_id"], r["asset"]
            notional = r["price_u"] * r["size_u"] / 1e12
            fee = float(r.get("fee") or 0)
            liq = r.get("liquidity") or "taker"
            buy = r["side"] == "BUY"
            self.cost[(bot, asset)] += (notional if buy else -notional) + fee
            self.fees[bot] += fee
            self.fills[bot] += 1
            self.last_fill[bot] = max(self.last_fill[bot], r.get("ts") or 0)
            if liq == "maker":
                self.maker[bot] += 1
                self.rebate_base[bot] += float(r.get("fee_equivalent") or 0)
            if buy:
                self.capital[bot] += notional + fee
            fills = self.open_fills[(bot, asset)]
            fills.append([r["ts"], r["side"], r["price_u"] / 1e6, r["size_u"] / 1e6, fee, liq])
            if self._slow:
                self.slow.add(bot)
                if asset not in self.about:
                    self.about[asset] = about(r)
                if not buy and held(fills) < 0.01:
                    self._sold_out(bot, asset, r)
        elif t == "settlement":
            bot, asset, market = r["bot_id"], r["asset"], r.get("market", "")
            if (bot, asset) in self.seen_asset:
                return
            self.seen_asset.add((bot, asset))
            fills = self.open_fills.pop((bot, asset), [])
            left = held(fills)
            payout = float(r.get("payout") or 0)
            per_share = payout / left if left > 1e-9 else 0.0
            for ts, sd, px, sh, fee, _ in fills if not self._slow else ():  # each trade's own settled P&L
                sign = 1.0 if sd == "BUY" else -1.0
                self.trades[bot].append([ts, sign * sh * (per_share - px) - fee, sd, px, sh, bool(r.get("winner"))])
            pnl = payout - self.cost.pop((bot, asset), 0.0)
            if self._slow and fills:
                self._finished(bot, fills, "ENDED", payout, pnl, bool(r.get("winner")), r["ts"])
            fees = sum(f[4] for f in fills)
            if fills:
                self.positions[bot].append(self._position(r, fills, payout, pnl, fees, self.about.get(asset)))
            key = (bot, market)
            acc = self.pending.setdefault(key, [0.0, 0.0])
            acc[0] += pnl
            acc[1] += fees
            # a market settles both assets at the same ts: book the window once both are in
            if self._last_market.get(key) == r.get("ts"):
                self._close(bot, key, r["ts"])
            else:
                self._last_market[key] = r.get("ts")

        elif t == "mark":
            add(self.marks[r["bot_id"]], gained(r, r["worth"]))

        elif t == "reward":
            self.rewards[r["bot_id"]].append((r["ts"], r["usd"]))
            self.trades[r["bot_id"]].append([r["ts"], r["usd"], "REWARD", None, 0.0, r["usd"] > 0])

        elif t == "correction":
            self.fixes[r["bot_id"]].append((r["ts"], r["usd"], r.get("why", "")))
            self.trades[r["bot_id"]].append([r["ts"], r["usd"], "FIX", None, 0.0, r["usd"] > 0, r.get("why", "")])

        elif t == "open_value":
            self.worth[r["bot_id"]].append((r["ts"], r["cash"] + r["value"] - self.bankroll.get(r["bot_id"], 0.0)))

    def _sold_out(self, bot: str, asset: str, r: dict) -> None:
        """Book a slow bot's position at its last sale (``r``). What is left of a position that counts as sold is less than a
        cent of a share; when the bot sells that too, it is only money, not a position of its own."""
        fills = self.open_fills.pop((bot, asset))
        pnl, fees = -self.cost.pop((bot, asset)), sum(f[4] for f in fills)
        if any(f[1] == "BUY" for f in fills):
            self._finished(bot, fills, "SOLD", 0.0, pnl, pnl > 0, r["ts"])
            self.positions[bot].append(self._position({**r, "winner": pnl > 0}, fills, 0.0, pnl, fees, self.about.get(asset)))
        self.windows[bot].append((r["ts"], pnl))
        self.wfees[bot] += fees

    def _finished(self, bot: str, fills: list, how: str, payout: float, pnl: float, won: bool, ts: int) -> None:
        """A slow bot's position as one point of its chart: average price in and out, shares, and when it was opened."""
        bought = sum(f[3] for f in fills if f[1] == "BUY")
        if not bought:
            return
        paid = sum(f[2] * f[3] for f in fills if f[1] == "BUY")
        got = sum(f[2] * f[3] for f in fills if f[1] != "BUY") + payout
        self.trades[bot].append([ts, pnl, how, round(paid / bought, 4), bought, won, round(got / bought, 4), fills[0][0]])

    def started(self) -> set[str]:
        """The bots of the newest start, for a run that continues through restarts. Until 27 December 2026 some services noted
        each bot's start by itself, a few milliseconds apart."""
        new = max((x["start"] or 0 for x in self.runs.values()), default=0)
        return {b for b, x in self.runs.items() if (x["start"] or 0) > new - 1000}

    def orphans(self) -> set[tuple[str, str]]:
        """(bot, asset) of the open positions nobody will book any more: of a finished run all of them, in a run that
        continues through restarts those of the bots that were taken out."""
        running = self.started() if self._slow else set()
        return {key for key in self.open_fills if key[0] not in running}

    def settle_late(self, results: dict[str, list]) -> int:
        """Book the ``orphans`` whose market has resolved (``results``: asset -> [market, won, closed ms]). Returns how
        many were booked."""
        n = 0
        for bot, asset in self.orphans():
            if asset in results:
                market, won, ts = results[asset]
                fills = self.open_fills[bot, asset]
                self.row({"type": "settlement", "bot_id": bot, "market": market, "asset": asset, "winner": won,
                          "payout": held(fills) if won else 0.0, "ts": max(ts, fills[-1][0])})
                n += 1
        return n

    @staticmethod
    def _position(r: dict, fills: list, payout: float | None, pnl: float, fees: float, what: tuple | None = None) -> list:
        """[open ts, settle ts, market, won, maker shares, taker shares, bought, avg buy, sold, avg sell,
        exit per share, capital, trading P&L, fees, net, Yes or No]. ``what``: the asset's ``about``. An open position
        (``payout`` None) has None for all that is not known yet."""
        b = [f for f in fills if f[1] == "BUY"]
        s = [f for f in fills if f[1] != "BUY"]
        bought, sold = sum(f[3] for f in b), sum(f[3] for f in s)
        mk = sum(f[3] for f in fills if f[5] == "maker")
        left, over, what = bought - sold, payout is not None, what or ("", "", None)
        return [fills[0][0], r.get("ts"), r.get("slug") or what[0] or r.get("market", ""), bool(r.get("winner")) if over else None,
                round(mk, 2), round(bought + sold - mk, 2),
                round(bought, 2), round(sum(f[2] * f[3] for f in b) / bought, 4) if bought else None,
                round(sold, 2), round(sum(f[2] * f[3] for f in s) / sold, 4) if sold else None,
                round(payout / left, 4) if over and left > 1e-9 else None, round(sum(f[2] * f[3] + f[4] for f in b), 2),
                round(pnl + fees, 2) if over else None, round(fees, 2), round(pnl, 2) if over else None, what[1]]

    def open_positions(self, bot: str) -> list[list]:
        """What a bot holds now, in the form of ``positions``, newest first."""
        out = [self._position({}, fs, None, 0.0, sum(f[4] for f in fs), self.about.get(asset))
               for (b, asset), fs in self.open_fills.items() if b == bot and held(fs) >= 0.01]
        return sorted(out, key=lambda p: -p[0])

    def _close(self, bot: str, key, ts: int) -> None:
        pnl, fees = self.pending.pop(key, [0.0, 0.0])
        self.windows[bot].append((ts, pnl))
        self.wfees[bot] += fees

    def flush_single(self) -> None:
        """Windows where the bot held only one asset (one settlement row)."""
        for key in list(self.pending):
            bot = key[0]
            self._close(bot, key, self._last_market.get(key) or 0)

    def snapshot(self, n: int = 0, frm: int | None = None, to: int | None = None, views: dict | None = None, stamp=None) -> dict:
        """``n`` > 0 thins each bot's chart series to about n points; ``frm``/``to`` (ms) keep only
        that time range of the series (thinned within it). ``views`` keeps every bot's part from one call to the
        next, so that only bots with new rows are put together again (``stamp``: what a part depends on besides)."""
        self.flush_single()
        bots = sorted(set(self.windows) | set(self.fills) | set(self.rewards) | self.known)
        cost: dict[str, float] = defaultdict(float)  # bot -> money in open positions
        for (b, _), v in self.cost.items():
            if v > 0:
                cost[b] += v
        open_: dict[str, list[str]] = defaultdict(list)  # bot -> assets it holds
        pend: dict[str, list] = defaultdict(list)  # bot -> its fills that are not settled
        for (b, asset), fs in self.open_fills.items():
            if held(fs) >= 0.01:
                open_[b].append(asset)
            pend[b] += [[f[0], None, f[1], f[2], f[3], None] for f in fs]
        table, series, total, trades = [], {}, {}, {}
        for b in bots:
            key = (stamp, self.changed.get(b, 0), n, frm, to)
            view = views.get(b) if views is not None else None
            if view is None or view[0] != key:
                view = (key, *self._view(b, n, frm, to, cost[b], open_[b], pend[b]))
                if views is not None:
                    views[b] = view
            _, row, self.full_series[b], series[b], full_total, part, self.full_trades[b], trades[b] = view
            table.append(row)
            if full_total is not None:
                self.full_total[b], total[b] = full_total, part
        return {"bots": table, "series": series, "trades": trades, "total": total}

    def _view(self, b: str, n: int, frm: int | None, to: int | None, open_cost: float, open_: list, pend: list) -> tuple:
        """One bot's part of a snapshot: its table row, then full and cut to size its realized profit, its whole profit
        with the open shares (None: it does not say what they are worth) and its trades."""
        ws = [x for _, x in self.windows.get(b, [])]
        rewards, fixes = self.rewards.get(b, []), self.fixes.get(b, [])

        def settled(at: list, r: tuple) -> tuple:  # at: the total, its peak, the deepest fall from a peak
            at[0] += r[1]
            at[1] = max(at[1], at[0])
            at[2] = max(at[2], at[1] - at[0])
            return r[0], round(at[0], 2)

        def trade(at: list, r: list) -> list:
            ts, pnl, sd, px, sh, won, *more = r
            if pnl is not None:
                at[0] += pnl
            return [ts, round(at[0], 2), None if pnl is None else round(pnl, 2), sd, px, round(sh, 2), won, *more]

        full, (cum, _, dd) = self._tell(b, "windows", [*rewards, *fixes], None, settled)
        cut = lambda pts, k: thin(clip(pts, frm, to), k) if n else clip(pts, frm, to)
        total, whole, worth = cum, None, None
        if looks := self.worth.get(b):
            whole = full[:bisect.bisect_left(full, looks[0][0], key=lambda p: p[0])] + [(ts, round(x, 2)) for ts, x in looks]
            last = looks[-1][0]
            if open_:  # as the bot saw it last, at most ten minutes ago, and the rewards since then
                total = looks[-1][1] + sum(x[1] for x in [*rewards, *fixes] if x[0] > last)
                worth = round(total - cum + sum(self.cost.get((b, a), 0.0) for a in open_), 2)  # what is still in them, and what they made
            if full and full[-1][0] > last:
                whole.append((full[-1][0], round(total, 2)))
        fills, maker, cap = self.fills.get(b, 0), self.maker.get(b, 0), self.capital.get(b, 0.0)
        run_pnl = cum if self.run_pnl is None else self.run_pnl.get(b, 0.0)
        marks = [[k, round(100 * usd / sh, 2)] if k else [0, None] for k, sh, usd in self.marks.get(b, ())]
        bank = self.bankroll.get(b)
        row = {"bot": b, "market": market(self.runs.get(b)), "pnl": round(cum, 2), "total": round(total, 2),
               # what the open positions have made so far; None: the bot does not say (the fast ones, for a few minutes)
               "unrealized": None if open_ and whole is None else round(round(total, 2) - round(cum, 2), 2),
               "trading": round(sum(ws) + self.wfees.get(b, 0.0), 2),
               "windows": len(ws),
               "win_rate": round(sum(1 for x in ws if x > 0) / len(ws), 3) if ws else None,
               "worst": round(min(ws), 2) if ws else None, "max_drawdown": round(dd, 2),
               "fills": fills, "maker": maker, "taker": fills - maker, "last_fill": self.last_fill.get(b),
               "fees": round(self.fees.get(b, 0.0), 2), "rebates": 0.0,
               "rebate_base": round(self.rebate_base.get(b, 0.0), 2), "capital": round(cap, 2),
               "rewards": round(sum(usd for _, usd in rewards), 2) if rewards else None,
               "roi": round(cum / cap, 4) if cap > 0 else None,
               "marks": marks, "later": marks[LATER][1] if marks else None,
               "open_cost": round(open_cost, 2), "open_worth": worth,
               "open_n": len(open_), "open_ends": sorted({end for a in open_ if (end := self.about.get(a, ("", "", None))[2])}),
               "slow": b in self.slow,
               "balance": None if bank is None else round(bank + run_pnl - open_cost, 2), "order": order_usd(self.runs.get(b)),
               "strategy": (self.runs.get(b) or {}).get("strategy", ""),
               "desc": describe(b, self.runs.get(b))}
        trades, _ = self._tell(b, "trades", pend, lambda r: r[0], trade)
        return row, full, cut(full, n), whole, None if whole is None else cut(whole, n), trades, cut(trades, n)

    def _tell(self, b: str, what: str, more: list, key, tell) -> tuple[list, list]:
        """A bot's rows of the list ``what`` and ``more``, in the order of time, as points ``tell(state, row)`` of its
        chart, and the last state. Rows can come out of order, but what the finished runs (``past``) booked before
        anything newer stays as it is: that part is worked out once."""
        rows = getattr(self, what).get(b, [])
        n = len(getattr(self.past, what).get(b, ())) if self.past else 0
        new = [*rows[n:], *more]
        if not n:
            state = [0.0, 0.0, 0.0]
            return [tell(state, r) for r in sorted(new, key=key)], state
        first = min((r[0] for r in new), default=None)
        kept = self.past.told.get((b, what))
        if kept is None or kept[0] != first:
            state = [0.0, 0.0, 0.0]
            old = sorted(rows[:n], key=key)
            k = n if first is None else bisect.bisect_left(old, first, key=lambda r: r[0])
            kept = self.past.told[b, what] = (first, [tell(state, r) for r in old[:k]], state, old[k:])
        _, points, state, late = kept
        state = [*state]
        return points + [tell(state, r) for r in sorted([*late, *new], key=key)], state


def merged(trackers: list[Tracker], steady: list[Tracker] = []) -> Tracker:
    """One view of several runs in run order: each bot id continues its line
    through restarts. Unsettled fills and open cost count from the newest run
    only (a restart drops the old run's open positions; the Follower books
    them with the official result) and from the ``steady`` ones, which keep
    their positions through restarts."""
    m = Tracker()
    for t in [*trackers, *steady]:
        t.flush_single()
        for b, ws in t.windows.items():
            m.windows[b].extend(ws)
        for b, tr in t.trades.items():
            m.trades[b].extend(tr)
        for b, ps in t.positions.items():
            m.positions[b].extend(ps)
        for b, ws in t.worth.items():
            m.worth[b].extend(ws)
        for b, xs in t.rewards.items():
            m.rewards[b].extend(xs)
        for b, xs in t.fixes.items():
            m.fixes[b].extend(xs)
        for b, x in t.marks.items():
            add(m.marks[b], x)
        m.about.update(t.about)
        m.slow |= t.slow
        for src, dst in ((t.fills, m.fills), (t.maker, m.maker)):
            for b, x in src.items():
                dst[b] += x
        for src, dst in ((t.fees, m.fees), (t.wfees, m.wfees), (t.rebate_base, m.rebate_base),
                         (t.capital, m.capital)):
            for b, x in src.items():
                dst[b] += x
        for b, ts in t.last_fill.items():
            m.last_fill[b] = max(m.last_fill[b], ts)
        m.runs.update(t.runs)
        m.bankroll.update(t.bankroll)
        m.known |= t.known
        m.n += t.n
        for b, x in t.changed.items():
            m.changed[b] += x
    if trackers or steady:
        m.run_pnl = {}
    for t in [*trackers[-1:], *steady]:
        m.open_fills.update(t.open_fills)
        m.cost.update(t.cost)
        money = (t.windows, t.rewards, t.fixes)
        m.run_pnl.update({b: sum(x[1] for what in money for x in what.get(b, ())) for b in set().union(*money)})
    return m


def order_usd(run: dict | None) -> float:
    """The dollars of a bot's usual order: with less than that left it does not trade any more. A bot whose orders
    move with its balance (``grow``, ``bet_kelly``) goes on until those are too small for the exchange (5 shares)."""
    p = (run or {}).get("params") or {}
    if p.get("min_order"):  # a small account that sends the smallest order then
        return 2.5
    if p.get("bet_kelly"):  # a quarter of Kelly is 4 to 5% of the balance in the middle
        return min(float(p.get("usd") or 60.0), 60.0)
    usd = float(p.get("usd") or p.get("max_order_usd") or 25.0)
    return 2.5 * p["bankroll"] / usd if p.get("grow") and p.get("bankroll") else usd


def refills(runs: list[tuple[int | None, "Tracker"]], found: dict | None = None) -> tuple[list[dict], list[dict]]:
    """From full (unthinned) settled windows, per bot: a refill at a run's start where it got at least $100 more than
    the run before had left it, and the stretches where a run's balance was under one order of the bot.
    ``runs`` is [(start ms, tracker)] in run order. ``found`` keeps every run's part from one call to the next."""
    out, broke = [], []
    found = {} if found is None else found
    for i, (start, t) in enumerate(runs):
        nxt, after = runs[i + 1] if i + 1 < len(runs) else (None, None)
        t.flush_single()
        key = (start, nxt, t.n, len(after.bankroll) if after else 0)
        if (hit := found.get(i)) is None or hit[0] != key:
            hit = found[i] = (key, *_run_refills(t, start, nxt, after))
        out += hit[1]
        broke += hit[2]
    return out, broke


def _run_refills(t: Tracker, start: int | None, nxt: int | None, after: Tracker | None) -> tuple[list[dict], list[dict]]:
    out, broke = [], []
    open_cost: dict[str, float] = defaultdict(float)
    for (b, _), v in t.cost.items():
        if v > 0:
            open_cost[b] += v
    for bot in t.known | set(t.windows):
        bank, usd, ws = t.bankroll.get(bot, 1000.0), order_usd(t.runs.get(bot)), sorted(t.windows.get(bot, []) + [x[:2] for x in t.fixes.get(bot, [])])
        cum, dry = 0.0, start if bank < usd else None
        for ts, x in ws:
            cum += x
            if dry is None and bank + cum < usd:
                dry = ts
        if dry is not None:
            broke.append({"bot": bot, "from": dry, "to": nxt})
        if after is None or nxt is None or bot not in after.bankroll:  # nothing follows, or the bot was taken out
            continue
        if bot in after.carries:  # shares it held at the stop went over at what they cost, whatever became of them (carry)
            before = max(bank + sum(x for ts, x in ws if ts < nxt), 0.0)
        else:
            before = max(bank + cum - open_cost[bot], 0.0)  # until 26 Dec 2026 they were dropped, and every bot got its deposit again
        if after.bankroll[bot] - before >= 100:
            out.append({"bot": bot, "ts": nxt, "added": round(after.bankroll[bot] - before, 2), "balance_before": round(before, 2)})
    return out, broke


def run_start_ms(name: str) -> int | None:
    try:
        return int(calendar.timegm(time.strptime(name[:15], "%Y%m%d-%H%M%S")) * 1000)
    except ValueError:
        return None


class Kept:
    """The rows of a run that the dashboard reads, copied beside its telemetry on the way through it (a hundredth of the
    size), so that a restart reads only what came since. The first line says how far the telemetry has been read
    (``dash_src_size``), how much of this file counts and which kinds of rows it holds; it is brought up to date every
    minute, once the rows are safe on the disk."""

    NAME, HEAD, EVERY_S = "dashboard-rows.jsonl", 400, 60.0
    LATER = (b'"correction"',)  # nobody wrote such rows before the dashboard knew them: copies that don't name them are complete

    def __init__(self, folder: Path, kinds: tuple) -> None:
        self.path, self.kinds = folder / self.NAME, b"".join(kinds).decode()
        self.same = {self.kinds, b"".join(k for k in kinds if k not in self.LATER).decode()}
        self.fh = None  # open while this process adds rows
        self.size, self.noted = 0, -math.inf

    def load(self, src_size: int, row) -> int:
        """Hands every copied row to ``row``. Returns how far that covers the telemetry (0: no usable copy)."""
        pos = 0
        try:
            self.fh = open(os.open(self.path, os.O_RDWR | os.O_CREAT, 0o644), "r+b")
            try:
                fcntl.flock(self.fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                mine = True
            except OSError:  # another dashboard adds to it
                mine = False
            first = self.fh.readline()
            try:
                head = loads(first)
                # copies from before 23 Dec 2026 were made of finished runs and name only the telemetry's size
                old = "size" not in head
                size = os.fstat(self.fh.fileno()).st_size if old else head["size"]
                good = head["dash_src_size"] == src_size if old else head["dash_src_size"] <= src_size and head["kinds"] in self.same
            except (ValueError, KeyError, TypeError):
                good = old = False
            self.size = self.HEAD
            if good:
                pos, self.size = head["dash_src_size"], len(first)
                for line in self.fh:
                    if self.size + len(line) > size:
                        break
                    self.size += len(line)
                    row(line)
            if not mine or (old and good):
                self.close()
        except OSError:
            self.close()
        return pos

    def add(self, lines: list[bytes], pos: int) -> None:
        """``lines`` are the rows since the last call, up to ``pos`` of the telemetry."""
        if self.fh is None:
            return
        try:
            self.fh.seek(self.size)
            self.fh.truncate()
            self.fh.write(b"".join(x + b"\n" for x in lines))
            self.size = self.fh.tell()
            if time.monotonic() - self.noted >= self.EVERY_S:
                self.note(pos)
        except OSError:  # a full disk: what the first line says still holds, and nothing may be added after a gap
            self.close()

    def note(self, pos: int) -> None:
        if self.fh is None:
            return
        self.fh.flush()
        os.fsync(self.fh.fileno())
        self.fh.seek(0)
        self.fh.write(json.dumps({"dash_src_size": pos, "size": self.size, "kinds": self.kinds}).encode().ljust(self.HEAD - 1) + b"\n")
        self.fh.flush()
        self.noted = time.monotonic()

    def close(self, pos: int | None = None) -> None:
        if self.fh is not None:
            try:
                if pos is not None:
                    self.note(pos)
                self.fh.close()
            except OSError:
                pass
            self.fh = None


class Follower(threading.Thread):
    """Reads every run since ``since`` (finished runs once, the newest as it grows)."""

    CHUNK = 8 << 20
    ROWS = (b'"fill"', b'"settlement"', b'"bot_run"', b'"open_value"', b'"mark"', b'"reward"', b'"correction"')  # the row types a tracker reads

    def __init__(self, paper_dir: Path, run: str | None, since: str = "", results=None, steady=()) -> None:
        super().__init__(daemon=True)
        self.paper_dir, self.run_name, self.since = paper_dir, run, since
        # folders of services that keep one run through restarts (polysim-slow): folder -> tracker
        self.steady: dict[str, Tracker] = {str(p): Tracker(slow=True) for p in steady}
        self.results = results  # looks up asset -> [market, won, closed ms] (official.fetch_results)
        self.late: dict[str, list] | None = None  # results found so far, kept in LATE
        self.late_next, self.late_wait, self.late_miss = 0.0, 60.0, []
        self.before: dict[str, list] = {}  # what the fills of older runs were worth 5 s later (polysim.marks), from BEFORE
        self.before_at = 0.0
        self.lock = threading.Lock()
        self.trackers: dict[str, Tracker] = {}  # run name -> tracker, in run order
        self.pos: dict[str, int] = {}
        self.updated = 0.0
        self.loading = True  # until every run has been read to its end once
        self.kept: dict[str, Kept] = {}
        self.odd = 0  # rows and looks that went wrong (complain)
        self.version = 0  # bumped whenever new rows are read
        self._cache: tuple[int, dict | None, Tracker | None] = (-1, None, None)  # (version, /data without its lines, merged view)
        self._old: tuple[tuple, Tracker] = ((), Tracker())  # the finished runs in one, with their row counts
        self._views: dict[str, tuple] = {}  # each bot's part of /data (Tracker.snapshot)
        self._refills: dict = {}
        self._answers: dict[tuple, bytes] = {}  # (version, from, to) -> /data

    def _runs(self) -> list[str]:
        if self.run_name:
            return [self.run_name]
        return sorted(p.name for p in self.paper_dir.iterdir()
                      if p.name >= self.since and (p / "telemetry.jsonl").exists())

    LATE = "late-results.json"  # official results of markets that were still open when their run ended

    def _settle_late(self) -> None:
        """A restart cuts a run's open positions off before they settle, and nobody books those of a slow bot that was
        taken out: book them with the official result, so the charts lose no trade. Looks up once a minute, less often
        while nothing new comes."""
        if self.results is None:
            return
        with self.lock:
            old = [*(self.trackers[r] for r in list(self.trackers)[:-1]), *self.steady.values()]
            want = {a for t in old for _, a in t.orphans()}
        if not want:
            return
        path = self.paper_dir / self.LATE
        if self.late is None:
            try:
                self.late = json.loads(path.read_text())
            except (OSError, ValueError):
                self.late = {}
        miss = sorted(want - set(self.late))
        if set(miss) - set(self.late_miss):  # a new restart
            self.late_next, self.late_wait = 0.0, 60.0
        self.late_miss = miss
        if miss and time.time() >= self.late_next:
            got = self.results(miss)
            self.late_wait = 60.0 if got else min(2 * self.late_wait, 3600.0)
            self.late_next = time.time() + self.late_wait
            if got:
                self.late.update(got)
                try:
                    tmp = path.with_suffix(".tmp")
                    tmp.write_text(json.dumps(self.late))
                    tmp.replace(path)
                except OSError:
                    pass
        with self.lock:
            self.version += sum(t.settle_late(self.late) for t in old)

    def complain(self, what: str) -> None:
        """Puts the exception that is being handled into the service's journal, but not thousands of times."""
        self.odd += 1
        if self.odd <= 20 or self.odd % 1000 == 0:
            log.exception("%s (number %d)", what, self.odd)

    def _row(self, t: Tracker, line: bytes) -> None:
        """One row. Whatever is odd about it, the next ones must still be read: on 25 December 2026 a single sale stopped
        the reader for eleven hours, while the page went on showing its last numbers."""
        try:
            t.row(loads(line))
        except Exception:
            self.complain(f"left out a row: {line[:300]!r}")

    def _try(self, read, *args) -> bool:
        """One file that can't be read must not keep the others from being read."""
        try:
            read(*args)
            return True
        except OSError:  # it is just being replaced: at the next look
            return False
        except Exception:
            self.complain(f"{read.__name__} {args}")
            return False

    def _read(self, run: str) -> None:
        steady = run in self.steady
        folder = Path(run) if steady else self.paper_dir / run
        path = folder / "telemetry.jsonl"
        if first := run not in self.pos:
            t, kept = Tracker(slow=steady), Kept(folder, self.ROWS)
            pos = kept.load(path.stat().st_size, lambda line: self._row(t, line))
            with self.lock:
                (self.steady if steady else self.trackers)[run] = t
                self.kept[run], self.pos[run] = kept, pos
                self.version += 1
        t = self.steady[run] if steady else self.trackers[run]
        with open(path, "rb") as fh:
            fh.seek(self.pos[run])
            while True:
                chunk = fh.read(self.CHUNK)
                end = chunk.rfind(b"\n") + 1  # whole lines only
                if end == 0:
                    break
                rows = [line for line in chunk[:end].splitlines() if any(k in line for k in self.ROWS)]
                with self.lock:
                    for line in rows:
                        self._row(t, line)
                    self.pos[run] += end
                    self.version += len(rows)
                self.kept[run].add(rows, self.pos[run])
                fh.seek(self.pos[run])
                if len(chunk) < self.CHUNK:
                    break
        if first:  # the long way is done: note it at once, the next restart may come soon
            self.kept[run].note(self.pos[run])

    def run(self) -> None:
        done: set[str] = set()
        gc.disable()  # while the history is read: everything stays
        while True:
            self._try(self._look, done)
            time.sleep(5)

    def _look(self, done: set[str]) -> None:
        """Everything that is new since the last look."""
        runs = self._runs()
        for i, run in enumerate(runs):
            if run not in done and self._try(self._read, run) and i < len(runs) - 1:  # a newer run exists: this one is finished
                self.kept[run].close(self.pos[run])
                done.add(run)
        for path in self.steady:
            if (Path(path) / "telemetry.jsonl").exists():
                self._try(self._read, path)
        with self.lock:
            self.trackers = {r: self.trackers.setdefault(r, Tracker()) for r in runs}
            if self.loading:
                gc.freeze()  # nor need the garbage collector go through it later, again and again
                gc.enable()
                self.loading, self.version = False, self.version + 1
            self.updated = time.time()
        self._try(self._settle_late)
        self._try(self._read_before)

    QUIET_S, GONE_S = 1500.0, 3 * 86400.0  # every service writes what its bots hold at least every ten minutes; after three days it was taken out

    def silent(self) -> list[list]:
        """[folder, time of its newest row in ms] of every service without a new row for so long: it has stopped, or its
        file is not read any more. The page says so instead of showing old numbers as if they were new."""
        with self.lock:
            now, newest = time.time(), list(self.trackers)[-1:]
            on = {self.paper_dir.name: self.trackers[r] for r in newest} | {Path(p).name: t for p, t in self.steady.items() if t.known}
            return [] if self.loading else [[name, t.last] for name, t in on.items() if self.QUIET_S < now - t.last / 1000 < self.GONE_S]

    def _read_before(self) -> None:
        path = self.paper_dir / BEFORE
        if path.exists() and (at := path.stat().st_mtime) != self.before_at:
            before = json.loads(path.read_text())
            with self.lock:
                self.before, self.before_at = before, at
                self.version += 1

    def _merged(self) -> Tracker:
        """The merged view, rebuilt only when new rows came in (callers hold the lock)."""
        v, _, m = self._cache
        if m is None or v != self.version:
            runs = list(self.trackers.values())
            key = tuple(t.n for t in runs[:-1])  # a finished run changes only when a late result is booked
            if key != self._old[0]:
                self._old = (key, merged(runs[:-1]))
            m = merged([self._old[1], *runs[-1:]], list(self.steady.values()))
            m.past = self._old[1]
            for b in self.before.keys() & (m.known | m.fills.keys()):
                add(m.marks[b], self.before[b])
            self._cache, self._answers = (self.version, None, m), {}
        return m

    def data_json(self, frm: int | None = None, to: int | None = None) -> bytes:
        """The page's /data, cached between changes: polling it costs nothing while nothing changes. The lines are those
        of all time, or of [frm, to] (ms) and then as fine as that allows; a few ranges are kept per version."""
        with self.lock:
            m = self._merged()
            if (body := self._answers.get((frm, to))) is not None:
                return body
            if (head := self._cache[1]) is None:
                head = m.snapshot(500, views=self._views, stamp=(list(self.trackers)[-1:], self.before_at)) | self._now() | {"fixes": m.fixes}
                self._cache = (self.version, head, m)
            if frm is not None:
                cut = lambda full: {b: thin(clip(v, frm, to), 500) for b, v in full.items()}
                head = head | {"from": frm, "to": to, "series": cut(m.full_series), "trades": cut(m.full_trades), "total": cut(m.full_total)}
            if len(self._answers) >= 8:
                self._answers.clear()
            body = self._answers[frm, to] = dumps(head)
            return body

    def _now(self) -> dict:
        runs = list(self.trackers)
        fills, broke = refills([(run_start_ms(r), self.trackers[r]) for r in runs], self._refills)
        return {"running": sorted((self.trackers[runs[-1]].known if runs else set()).union(*(t.started() for t in self.steady.values()))),
                "runs": [[r, run_start_ms(r)] for r in runs], "refills": fills, "broke": broke, "run": runs[-1] if runs else None,
                "updated": self.updated, "loading": self.loading}

    def data(self) -> dict:
        return json.loads(self.data_json())

    def positions(self, bot: str, limit: int = 500) -> list:
        """A bot's open positions and then its settled ones, both newest first."""
        with self.lock:
            m = self._merged()
            done = sorted(m.positions.get(bot, []), key=lambda x: x[1] or 0, reverse=True)
            return (m.open_positions(bot) + done)[:limit]


PAGE = (Path(__file__).parent / "dashboard.html").read_text("utf-8")


class HealthLog:
    """The lag catcher's rows (health.jsonl of every run, one row per 10 s). Every open page asks for them every 10 s, so
    each file is read once and after that only its new lines."""

    KEEP = 70_000  # about eight days
    SHARE_MS = 600_000  # the processor time of the bots' handlers is added up per 10 minutes

    def __init__(self, paper_dir: Path, since: str = "") -> None:
        self.paper_dir, self.since = paper_dir, since
        self.lock = threading.Lock()
        self.pos: dict[str, int] = {}
        self.done: set[str] = set()
        self.rows: list[tuple[int, float, bytes]] = []  # (ms, how bad: 1 is a spike, the row without its bots)
        self.spikes: list[tuple[int, int, bytes]] = []  # (start, end, row)
        self.share: dict[int, dict[str, float]] = {}  # 10 minutes -> bot -> seconds

    def _read(self) -> None:
        names = sorted(p.name for p in self.paper_dir.iterdir()
                       if p.name >= self.since and p.name not in self.done and (p / "health.jsonl").exists())
        for name in names:
            with open(self.paper_dir / name / "health.jsonl", "rb") as fh:
                fh.seek(self.pos.get(name, 0))
                data = fh.read()
            end = data.rfind(b"\n") + 1  # whole lines only
            self.pos[name] = self.pos.get(name, 0) + end
            for line in data[:end].splitlines():
                try:
                    self._row(loads(line), line)
                except (ValueError, KeyError, TypeError):
                    continue
        self.done.update(names[:-1])
        if len(self.rows) > self.KEEP:
            del self.rows[:-self.KEEP]
            first = self.rows[0][0]
            self.spikes = [s for s in self.spikes if s[1] >= first]
            self.share = {k: v for k, v in self.share.items() if k >= first // self.SHARE_MS}

    def _row(self, r: dict, line: bytes) -> None:
        if r.get("type") == "spike":
            self.spikes.append((r["start"], r["end"], line))
            return
        share = self.share.setdefault(r["ts"] // self.SHARE_MS, {})
        for bot, x in (r.pop("bots", None) or {}).items():
            share[bot] = share.get(bot, 0.0) + x
        p90 = lambda k: (r.get(k) or (0, 0))[1] or 0
        bad = max(p90("own_ms") / SPIKE_OWN_P90_MS, p90("feed_ms") / SPIKE_FEED_P90_MS, (r.get("stall_ms") or 0) / SPIKE_STALL_MS)
        self.rows.append((r["ts"], bad, dumps(r)))

    def json(self, frm: int, to: int, n: int = 800) -> bytes:
        """The rows and spikes of [frm, to] and one row with the bots' processor time. Of more than ``n`` rows the worst
        of every stretch is left, so that no spike gets lost, and the newest."""
        with self.lock:
            try:
                self._read()
            except OSError:
                pass
            at = lambda x: x[0]
            rows = self.rows[bisect.bisect_left(self.rows, frm, key=at):bisect.bisect_right(self.rows, to, key=at)]
            if len(rows) > n:
                step = (len(rows) - 1) / (n - 1)
                rows = [max(rows[int(i * step):int((i + 1) * step)], key=lambda x: x[1]) for i in range(n - 1)] + rows[-1:]
            share: dict[str, float] = {}
            for k in range(frm // self.SHARE_MS, to // self.SHARE_MS + 1) if rows else ():
                for bot, x in self.share.get(k, {}).items():
                    share[bot] = share.get(bot, 0.0) + x
            out = [x[2] for x in rows] + [x[2] for x in self.spikes if x[1] >= frm and x[0] <= to]
        return b"[" + b",".join([*out, dumps({"type": "bots", "cpu": share})]) + b"]"


def make_handler(follower: Follower, user: str = "", password: str = "", key: str = "", exchange: str = ""):
    """Every route asks for HTTP Basic auth when user and password are set (for sharing via a tunnel). With a ``key``
    the same page also opens without a login at /<key>/: a link that only those who were given it know.
    ``exchange``: the recorder's file that says whether anybody can trade on Polymarket, and when nobody could."""
    want = ("Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()).encode() if user and password else None
    health = HealthLog(follower.paper_dir, follower.since)

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            url, more = urlparse(self.path), {}
            _, first, *rest = url.path.split("/", 2)
            known = bool(key) and hmac.compare_digest(first.encode(), key.encode())
            if known and not rest:  # the page asks for its data next to itself: /<key>/data
                self.send_response(302)
                self.send_header("Location", f"/{key}/")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            path = "/" + rest[0] if known else url.path
            if want and not known and not hmac.compare_digest((self.headers.get("Authorization") or "").encode(), want):
                self.send_response(401)
                self.send_header("WWW-Authenticate", 'Basic realm="polysim", charset="UTF-8"')
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if path == "/data":
                q = parse_qs(url.query)
                try:
                    if "last" in q:  # so many ms up to now, in steps, so that several open pages share an answer
                        span = max(1000, int(q["last"][0]))
                        step = max(1000, span // 1000)
                        to = -(-int(time.time() * 1000) // step) * step
                        frm = to - span
                    else:
                        frm, to = int(q["from"][0]), int(q["to"][0])
                except (KeyError, ValueError):
                    frm = to = None
                body = follower.data_json(frm, to)
                ctype, more = "application/json", {"X-Silent": json.dumps(follower.silent())}  # not in the body, which is kept while nothing new comes
            elif path == "/health":
                q = parse_qs(url.query)
                now = int(time.time() * 1000)
                try:
                    frm, to = int(q["from"][0]), int(q["to"][0])
                except (KeyError, ValueError):
                    frm, to = now - 6 * 3600_000, now
                body = health.json(frm, to)
                ctype = "application/json"
            elif path == "/exchange":
                body = dumps(read_exchange(exchange) or {} if exchange else {})
                ctype = "application/json"
            elif path == "/trades":
                q = parse_qs(url.query)
                try:
                    limit = max(1, min(5000, int((q.get("limit") or ["500"])[0])))
                except ValueError:
                    limit = 500
                body = json.dumps(follower.positions((q.get("bot") or [""])[0], limit)).encode()
                ctype = "application/json"
            else:
                body, ctype = PAGE.encode(), "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Referrer-Policy", "no-referrer")  # the address may hold the key
            self.send_header("X-Robots-Tag", "noindex")
            for name, value in more.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    return H


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Live P&L dashboard of a paper run")
    ap.add_argument("--paper-dir", default="data/paper")
    ap.add_argument("--run", default=None, help="run folder name (default: the newest)")
    ap.add_argument("--since", default=time.strftime("%Y%m%d", time.gmtime()),
                    help="show runs whose folder name sorts at or after this (default: today, UTC)")
    ap.add_argument("--steady", action="append", default=[],
                    help="folder of a service that keeps one run through restarts (polysim-slow); repeatable")
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--exchange", default=EXCHANGE, help="the recorder's file that says whether anybody can trade on Polymarket (empty: not shown)")
    args = ap.parse_args(argv)
    from .official import fetch_results
    f = Follower(Path(args.paper_dir), args.run, args.since, fetch_results, [Path(p) for p in args.steady])
    f.start()
    auth = [os.environ.get(f"POLYSIM_DASH_{x}", "") for x in ("USER", "PASS", "KEY")]
    ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(f, *auth, args.exchange)).serve_forever()


if __name__ == "__main__":
    main()
