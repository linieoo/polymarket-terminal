"""Live P&L dashboard of a paper run, in the browser.

    polysim-dashboard --paper-dir data/paper --port 8787

Follows the newest run in ``--paper-dir`` (or ``--run``), reads its
telemetry as it grows and serves a page with each bot's settled P&L over
time (cumulative, one point per settled window) and a table: P&L, windows,
win rate, worst window, max drawdown, fills, fees, open cost. The page
refreshes every 10 s. Listens on 127.0.0.1 only: open it through an SSH
tunnel (``ssh -L 8787:127.0.0.1:8787 server``).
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
import math
import os
import threading
import time
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .fastjson import dumps, loads
from .health import SPIKE_FEED_P90_MS, SPIKE_OWN_P90_MS, SPIKE_STALL_MS
from .marks import AFTER_S, BEFORE, add, gained, nothing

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
    "v8w": "v8 that also buys long shots from 5c up, when they cost 4c less than our fair price.",
    "v9": "All in one, with one balance: v5's, v6's, v7's and v8's markets (strikes at noon and at every full hour, hourly and "
          "4-hour windows of four coins). Either side, 4c or more under our fair price, $20 to $60, sold at the fair "
          "price. In the test from September to December every week was up.",
    "v9b": "v9 with $100 to $300 a buy, to see how much money fits into these markets.",
    "v9s": "v9, but an offer must have been there for a second: right after a jump the market can know the new price before we do, "
           "and what looks cheap is not.",
    "v10": "15-minute windows of Ether, Solana and XRP (their fee is a fifth of Bitcoin's): either side, 4c or more under our "
           "fair price, $20 to $60, up to five buys a minute apart, sold at the fair price. In the test on XRP it earned 6 % a "
           "buy with prices half a second old and nothing with prices 5 seconds old, so it shows whether we are fast enough.",
    "v10s": "v10, but an offer must have been there for 0.6 seconds.",
    "v11": "v10 for Bitcoin's 15-minute windows, where the fee is higher and others are faster.",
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
           "day was -$208 instead of -$20.",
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
    "r1": "Lives on rewards: Polymarket pays people whose orders wait near the middle of a book. r1 keeps a $25 bid and offer in up to 36 small, quiet markets where few others do (politics, films, "
          "technology and so on, no weather) and looks once a minute. The profit is the reward less what the takers' trades cost it. Needs no speed. Since the evening of 22 December none of the r bots "
          "goes into a market on its first day (the price is still being found, that made most of the first losses), into markets on what somebody will say, into the last four days of a market, or where the price has moved more than 12 cents since yesterday. Since 23 December they sell their oldest shares when cash falls under $300, so that they never run out of money for orders.",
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
    "v4b": "v4 at $200 per buy, taking all offers that are still 2c under our fair price.",
    "c3r": "5m+15m pair in the last 5 min of a 15m window (15m Up + 5m Down or the mirror). Pays $1 at least, "
           "$2 if BTC ends between the two strikes. Buys only riskless pairs (cost < 99c).",
    "c3b": "c3r's pair, also when it costs up to 4c over $1 if the chance of the $2 band makes it worth it. "
           "Worst case a few cents per pair.",
    "c3h": "c3r's pair, also when it costs up to 3c over $1 if the chance of the $2 band makes it worth it. "
           "Worst case a few cents per pair.",
}
for _bots, _why in (
    ("v18 v18b v18c v18d v18e v20 v20b v20c",
     "together the eight bots for 5- and 15-minute windows of small coins lost 7.5% (±1.5) of the money they put in: others are faster there."),
    ("v19 v19b v21 v21b v22 v22b v25 v25b v29 v29b",
     "our simulator filled its limit orders at noon at prices nobody offered, so its record is too good. v31, v32 and v33 run the rules again."),
):
    for _b in _bots.split():
        DESC[_b] = f"Stopped on 22 December: {_why} Its rule: {DESC[_b]}"
KEY_PARAMS = ("series", "min_price", "max_price", "min_ask", "max_ask", "edge_min", "half_spread", "usd",
              "max_order_usd", "max_window_usd", "only_last_s", "value_edge", "max_buys", "sell_edge", "both_sides",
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
    if own := {"R-rewards": "rewards", "T-tweets": "tweets"}.get(run.get("strategy")):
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


def with_open(settled: list, worth: list) -> list:
    """Settled P&L ([(ts, total)]) plus what the open shares stood at, at every moment of ``worth`` ([(ts, that)])."""
    out, i, total = [], 0, 0.0
    for ts, x in worth:
        while i < len(settled) and settled[i][0] <= ts:
            total = settled[i][1]
            i += 1
        out.append((ts, round(total + x, 2)))
    return out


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
        self.bankroll: dict[str, float] = {}  # bot -> deposit of its newest run
        self.full_series: dict[str, list] = {}  # the last snapshot's unthinned chart series, for ranges
        self.full_trades: dict[str, list] = {}
        self.run_pnl: dict[str, float] | None = None  # bot -> settled P&L of its newest run (None: all windows)
        self.open_fills: dict[tuple[str, str], list] = defaultdict(list)  # (bot, asset) -> [ts, side, px, sh, fee, liq]
        self.trades: dict[str, list] = defaultdict(list)  # bot -> [ts, pnl, side, price, shares, won]
        self.positions: dict[str, list] = defaultdict(list)  # bot -> settled positions (see _position)
        self.open_pnl: dict[str, float] = {}  # bot -> what its open shares would fetch now, less their cost
        self.worth: dict[str, list] = defaultdict(list)  # bot -> [(ts, that)], as often as the bot wrote it
        self.rewards: dict[str, list] = defaultdict(list)  # bot -> [(ts, dollars for orders that rest in the book)]
        self.full_worth: dict[str, list] = {}
        self.ends: dict[str, int] = {}  # asset -> its market's end (ms), where a fill says so
        # bot -> for each of marks.AFTER_S: fills, shares, dollars their worth then was above what they cost (fee included)
        self.marks: dict[str, list[list[float]]] = defaultdict(nothing)
        self.past: Tracker | None = None  # the finished runs this one begins with (merged), whose rows come first in every list
        self.told: dict[tuple[str, str], tuple] = {}  # the part of a bot's chart that only depends on them (_tell)
        self.n = 0  # rows taken in, and how many of each bot: equal numbers mean that nothing changed
        self.changed: dict[str, int] = defaultdict(int)

    def row(self, r: dict) -> None:
        t = r.get("type")
        self.n += 1
        self.changed[r.get("bot_id", "")] += 1
        if t == "bot_run":
            self.known.add(r["bot_id"])
            self.runs[r["bot_id"]] = {"strategy": r.get("strategy", ""), "params": r.get("params") or {},
                                      "start": r.get("start")}
            self.bankroll[r["bot_id"]] = float((r.get("params") or {}).get("bankroll") or 0)
        elif t == "fill":
            bot, asset = r["bot_id"], r["asset"]
            notional = r["price_u"] * r["size_u"] / 1e12
            fee = float(r.get("fee") or 0)
            liq = r.get("liquidity") or "taker"
            buy = r["side"] == "BUY"
            self.cost[(bot, asset)] += (notional if buy else -notional) + fee
            self.fees[bot] += fee
            self.fills[bot] += 1
            if liq == "maker":
                self.maker[bot] += 1
                self.rebate_base[bot] += float(r.get("fee_equivalent") or 0)
            if buy:
                self.capital[bot] += notional + fee
            fills = self.open_fills[(bot, asset)]
            fills.append([r["ts"], r["side"], r["price_u"] / 1e6, r["size_u"] / 1e6, fee, liq])
            if self._slow:
                self.slow.add(bot)
                if end := (r.get("market_info") or {}).get("end"):
                    self.ends[asset] = int(end * 1000)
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
                self.positions[bot].append(self._position(r, fills, payout, pnl, fees))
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

        elif t == "open_value":
            self.open_pnl[r["bot_id"]] = round(r["value"] - r["cost"], 2)
            self.worth[r["bot_id"]].append((r["ts"], r["value"] - r["cost"]))

    def _sold_out(self, bot: str, asset: str, r: dict) -> None:
        """Book a slow bot's position at its last sale (``r``)."""
        fills = self.open_fills.pop((bot, asset))
        pnl, fees = -self.cost.pop((bot, asset)), sum(f[4] for f in fills)
        self._finished(bot, fills, "SOLD", 0.0, pnl, pnl > 0, r["ts"])
        self.positions[bot].append(self._position({**r, "winner": pnl > 0}, fills, 0.0, pnl, fees))
        self.windows[bot].append((r["ts"], pnl))
        self.wfees[bot] += fees

    def _finished(self, bot: str, fills: list, how: str, payout: float, pnl: float, won: bool, ts: int) -> None:
        """A slow bot's position as one point of its chart: average price in and out, shares, and when it was opened."""
        bought = sum(f[3] for f in fills if f[1] == "BUY")
        paid = sum(f[2] * f[3] for f in fills if f[1] == "BUY")
        got = sum(f[2] * f[3] for f in fills if f[1] != "BUY") + payout
        self.trades[bot].append([ts, pnl, how, round(paid / bought, 4), bought, won, round(got / bought, 4), fills[0][0]])

    def started(self) -> set[str]:
        """The bots of the newest start, for a run that continues through restarts."""
        new = max((x["start"] or 0 for x in self.runs.values()), default=0)
        return {b for b, x in self.runs.items() if (x["start"] or 0) == new}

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
    def _position(r: dict, fills: list, payout: float, pnl: float, fees: float) -> list:
        """[open ts, settle ts, market, won, maker shares, taker shares, bought, avg buy, sold, avg sell,
        exit per share, capital, trading P&L, fees, net]"""
        b = [f for f in fills if f[1] == "BUY"]
        s = [f for f in fills if f[1] != "BUY"]
        bought, sold = sum(f[3] for f in b), sum(f[3] for f in s)
        mk = sum(f[3] for f in fills if f[5] == "maker")
        left = bought - sold
        return [fills[0][0], r.get("ts"), r.get("slug") or r.get("market", ""), bool(r.get("winner")),
                round(mk, 2), round(bought + sold - mk, 2),
                round(bought, 2), round(sum(f[2] * f[3] for f in b) / bought, 4) if bought else None,
                round(sold, 2), round(sum(f[2] * f[3] for f in s) / sold, 4) if sold else None,
                round(payout / left, 4) if left > 1e-9 else None,
                round(sum(f[2] * f[3] + f[4] for f in b), 2), round(pnl + fees, 2), round(fees, 2), round(pnl, 2)]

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
        table, series, worth, trades = [], {}, {}, {}
        for b in bots:
            key = (stamp, self.changed.get(b, 0), n, frm, to)
            view = views.get(b) if views is not None else None
            if view is None or view[0] != key:
                view = (key, *self._view(b, n, frm, to, cost[b], open_[b], pend[b]))
                if views is not None:
                    views[b] = view
            _, row, self.full_series[b], series[b], full_worth, w, self.full_trades[b], trades[b] = view
            table.append(row)
            if full_worth is not None:
                self.full_worth[b], worth[b] = full_worth, w
        return {"bots": table, "series": series, "trades": trades, "worth": worth}

    def _view(self, b: str, n: int, frm: int | None, to: int | None, open_cost: float, open_: list, pend: list) -> tuple:
        """One bot's part of a snapshot: its table row, then full and cut to size its settled P&L, its P&L with the
        open shares (None: not known) and its trades."""
        ws = [x for _, x in self.windows.get(b, [])]
        rewards = self.rewards.get(b, [])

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

        full, (cum, _, dd) = self._tell(b, "windows", rewards, None, settled)
        cut = lambda pts, k: thin(clip(pts, frm, to), k) if n else clip(pts, frm, to)
        # with the open shares at the prices of the moment
        worth = with_open(full, self.worth[b]) if b in self.worth else None
        fills, maker, cap = self.fills.get(b, 0), self.maker.get(b, 0), self.capital.get(b, 0.0)
        run_pnl = cum if self.run_pnl is None else self.run_pnl.get(b, 0.0)
        marks = [[k, round(100 * usd / sh, 2)] if k else [0, None] for k, sh, usd in self.marks.get(b, ())]
        bank = self.bankroll.get(b)
        row = {"bot": b, "market": market(self.runs.get(b)), "pnl": round(cum, 2), "trading": round(sum(ws) + self.wfees.get(b, 0.0), 2),
               "windows": len(ws),
               "win_rate": round(sum(1 for x in ws if x > 0) / len(ws), 3) if ws else None,
               "worst": round(min(ws), 2) if ws else None, "max_drawdown": round(dd, 2),
               "fills": fills, "maker": maker, "taker": fills - maker,
               "fees": round(self.fees.get(b, 0.0), 2), "rebates": 0.0,
               "rebate_base": round(self.rebate_base.get(b, 0.0), 2), "capital": round(cap, 2),
               "rewards": round(sum(usd for _, usd in rewards), 2) if rewards else None,
               "roi": round(cum / cap, 4) if cap > 0 else None,
               "marks": marks, "later": marks[LATER][1] if marks else None,
               "open_cost": round(open_cost, 2), "open_pnl": self.open_pnl.get(b) if open_cost > 0 else None,
               "open_n": len(open_), "open_ends": sorted({self.ends[a] for a in open_ if a in self.ends}),
               "slow": b in self.slow,
               "balance": round(bank + run_pnl - open_cost, 2) if bank else None,
               "strategy": (self.runs.get(b) or {}).get("strategy", ""),
               "desc": describe(b, self.runs.get(b))}
        trades, _ = self._tell(b, "trades", pend, lambda r: r[0], trade)
        return row, full, cut(full, n), worth, None if worth is None else cut(worth, max(2, n // 4)), trades, cut(trades, n)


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
        for b, x in t.marks.items():
            add(m.marks[b], x)
        m.ends.update(t.ends)
        m.slow |= t.slow
        for src, dst in ((t.fills, m.fills), (t.maker, m.maker)):
            for b, x in src.items():
                dst[b] += x
        for src, dst in ((t.fees, m.fees), (t.wfees, m.wfees), (t.rebate_base, m.rebate_base),
                         (t.capital, m.capital)):
            for b, x in src.items():
                dst[b] += x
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
        m.open_pnl.update(t.open_pnl)
        m.run_pnl.update({b: sum(x for _, x in t.windows.get(b, []) + t.rewards.get(b, [])) for b in t.windows.keys() | t.rewards.keys()})
    return m


ORDER_USD = 25.0  # under this much left a bot cannot place its usual order


def refills(runs: list[tuple[int | None, "Tracker"]], found: dict | None = None) -> tuple[list[dict], list[dict]]:
    """From full (unthinned) settled windows, per bot: a refill at a run's start where the run before
    used up at least $100 of its deposit, and the stretches where a run's balance was under one order.
    ``runs`` is [(start ms, tracker)] in run order. ``found`` keeps every run's part from one call to the next."""
    out, broke = [], []
    found = {} if found is None else found
    for i, (start, t) in enumerate(runs):
        nxt = runs[i + 1][0] if i + 1 < len(runs) else None
        t.flush_single()
        if (hit := found.get(i)) is None or hit[0] != (start, nxt, t.n):
            hit = found[i] = ((start, nxt, t.n), *_run_refills(t, nxt))
        out += hit[1]
        broke += hit[2]
    return out, broke


def _run_refills(t: Tracker, nxt: int | None) -> tuple[list[dict], list[dict]]:
    out, broke = [], []
    open_cost: dict[str, float] = defaultdict(float)
    for (b, _), v in t.cost.items():
        if v > 0:
            open_cost[b] += v
    for bot in t.known | set(t.windows):
        bank = t.bankroll.get(bot) or 1000.0
        cum = 0.0
        for ts, x in sorted(t.windows.get(bot, [])):
            cum += x
            if bank + cum < ORDER_USD:
                broke.append({"bot": bot, "from": ts, "to": nxt})
                break
        if nxt is not None:
            before = max(bank + cum - open_cost[bot], 0.0)  # open positions are dropped at a restart
            if bank - before >= 100:
                out.append({"bot": bot, "ts": nxt, "added": round(bank - before, 2),
                            "balance_before": round(before, 2)})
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

    def __init__(self, folder: Path, kinds: tuple) -> None:
        self.path, self.kinds = folder / self.NAME, b"".join(kinds).decode()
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
                good = head["dash_src_size"] == src_size if old else head["dash_src_size"] <= src_size and head["kinds"] == self.kinds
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
    ROWS = (b'"fill"', b'"settlement"', b'"bot_run"', b'"open_value"', b'"mark"', b'"reward"')  # the row types a tracker reads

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
        self.version = 0  # bumped whenever new rows are read
        self._cache: tuple[int, bytes, Tracker | None] = (-1, b"", None)
        self._old: tuple[tuple, Tracker] = ((), Tracker())  # the finished runs in one, with their row counts
        self._views: dict[str, tuple] = {}  # each bot's part of /data (Tracker.snapshot)
        self._refills: dict = {}
        self._ranges: dict[tuple, bytes] = {}  # (version, from, to) -> ranged /data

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

    @staticmethod
    def _row(t: Tracker, line: bytes) -> None:
        try:
            t.row(loads(line))
        except (ValueError, KeyError, TypeError):
            pass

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
            try:
                runs = self._runs()
                for i, run in enumerate(runs):
                    if run in done:
                        continue
                    self._read(run)
                    if i < len(runs) - 1:  # a newer run exists: this one is finished
                        self.kept[run].close(self.pos[run])
                        done.add(run)
                for path in self.steady:
                    if (Path(path) / "telemetry.jsonl").exists():
                        self._read(path)
                with self.lock:
                    self.trackers = {r: self.trackers.setdefault(r, Tracker()) for r in runs}
                    if self.loading:
                        gc.freeze()  # nor need the garbage collector go through it later, again and again
                        gc.enable()
                    self.loading = False
                    self.updated = time.time()
                self._settle_late()
                self._read_before()
            except OSError:
                pass
            time.sleep(5)

    def _read_before(self) -> None:
        path = self.paper_dir / BEFORE
        if path.exists() and (at := path.stat().st_mtime) != self.before_at:
            before = json.loads(path.read_text())
            with self.lock:
                self.before, self.before_at = before, at
                self.version += 1

    def _merged(self) -> Tracker:
        """The merged view, rebuilt only when new rows came in (callers hold the lock)."""
        v, body, m = self._cache
        if m is None or v != self.version:
            runs = list(self.trackers.values())
            key = tuple(t.n for t in runs[:-1])  # a finished run changes only when a late result is booked
            if key != self._old[0]:
                self._old = (key, merged(runs[:-1]))
            m = merged([self._old[1], *runs[-1:]], list(self.steady.values()))
            m.past = self._old[1]
            for b in self.before.keys() & (m.known | m.fills.keys()):
                add(m.marks[b], self.before[b])
            self._cache = (self.version, b"", m)
        return self._cache[2]

    def data_json(self) -> bytes:
        """The page's /data, cached between changes: polling it costs nothing while nothing changes."""
        with self.lock:
            v, body, m = self._cache
            if body and v == self.version and m is not None:
                return body
            m = self._merged()
            runs = list(self.trackers)
            snap = m.snapshot(500, views=self._views, stamp=(runs[-1:], self.before_at))
            snap["running"] = sorted((self.trackers[runs[-1]].known if runs else set()).union(
                *(t.started() for t in self.steady.values())))
            snap["runs"] = [[r, run_start_ms(r)] for r in runs]
            snap["refills"], snap["broke"] = refills([(run_start_ms(r), self.trackers[r]) for r in runs], self._refills)
            snap["run"] = runs[-1] if runs else None
            snap["updated"] = self.updated
            snap["loading"] = self.loading
            body = dumps(snap)
            self._cache = (self.version, body, m)
            return body

    def data(self) -> dict:
        return json.loads(self.data_json())

    def range_json(self, frm: int, to: int) -> bytes:
        """Only the chart series of [frm, to], thinned within the range; a few ranges cached per version."""
        self.data_json()  # brings the merged tracker up to date
        with self.lock:
            key = (self.version, frm, to)
            hit = self._ranges.get(key)
            if hit is None:
                m = self._cache[2]
                cut = lambda full: {b: thin(clip(v, frm, to), 500) for b, v in full.items()}
                hit = dumps({"from": frm, "to": to, "series": cut(m.full_series), "trades": cut(m.full_trades),
                             "worth": cut(m.full_worth)})
                if len(self._ranges) >= 8 or any(k[0] != self.version for k in self._ranges):
                    self._ranges = {}
                self._ranges[key] = hit
            return hit

    def positions(self, bot: str, limit: int = 500) -> list:
        """A bot's settled positions, newest first."""
        with self.lock:
            ps = self._merged().positions.get(bot, [])
            return sorted(ps, key=lambda x: x[1] or 0, reverse=True)[:limit]


PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>Polysim · paper trading</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--bg:#0b0d12;--card:#12151c;--line:#232835;--mute:#8a93a6;--txt:#e6e9ef;--pos:#3fb950;--neg:#f85149;--acc:#5b8def}
*{box-sizing:border-box}body{font:13px/1.45 Inter,system-ui,-apple-system,sans-serif;margin:0;background:var(--bg);color:var(--txt)}
header{display:flex;align-items:center;gap:14px;padding:14px 22px;border-bottom:1px solid var(--line);position:sticky;top:0;background:#0b0d12e6;backdrop-filter:blur(6px);z-index:5}
header h1{font-size:16px;margin:0;font-weight:650;letter-spacing:.2px}header .pill{font-size:11px;color:var(--mute);border:1px solid var(--line);border-radius:20px;padding:2px 10px}
.dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--pos);margin-right:6px;box-shadow:0 0 6px var(--pos)}
main{padding:18px 22px;max-width:1700px;margin:0 auto}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:14px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px}.kpi .l{font-size:11px;color:var(--mute);text-transform:uppercase;letter-spacing:.6px}
.kpi .v{font-size:20px;font-weight:650;margin-top:2px}.kpi .s{font-size:11px;color:var(--mute)}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin-bottom:14px}
.card h2{font-size:13px;margin:0 0 8px;font-weight:600;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.rbar{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:0 0 8px}#spans button{margin-right:4px;padding:2px 8px}.hint{margin-top:4px;font-size:11px}#big{cursor:grab}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 10px}.chip{cursor:pointer;user-select:none;border:1px solid var(--line);border-radius:20px;padding:2px 10px 2px 8px;font-size:12px;color:var(--mute);display:inline-flex;align-items:center;gap:6px}
.chip.on{color:var(--txt);border-color:#3a4256;background:#191d27}.chip i{width:9px;height:9px;border-radius:50%;display:inline-block;opacity:.35}.chip.on i{opacity:1}
button{background:#191d27;color:#cfd5e1;border:1px solid var(--line);border-radius:6px;padding:3px 10px;font:inherit;font-size:12px;cursor:pointer}button:hover{border-color:#3a4256}button.on{background:#25304a;color:#fff;border-color:#3b4f7a}
#bigbox{position:relative}#cross{display:none;position:absolute;left:0;top:10px;bottom:26px;border-left:1px dashed #8b93a3;pointer-events:none}#big{width:100%;height:340px;display:block}#hc{width:100%;height:150px;display:block}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}td,th{padding:6px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th{color:var(--mute);font-weight:600;font-size:11px;text-transform:uppercase;letter-spacing:.4px;cursor:pointer;user-select:none}th:hover{color:var(--txt)}
td:first-child,th:first-child{text-align:left}tbody tr:hover{background:#161a23}
.pos{color:var(--pos)}.neg{color:var(--neg)}.mute{color:var(--mute)}
.info{display:inline-flex;align-items:center;justify-content:center;width:15px;height:15px;border-radius:50%;border:1px solid #4a5468;color:#9aa3b5;font-size:10px;font-style:italic;font-family:Georgia,serif;cursor:help;margin-left:5px}
.stop{font-size:10px;color:#d29922;border:1px solid #d2992255;border-radius:4px;padding:0 5px;margin-left:6px}
.half{border-color:#3b4f7a}.cg{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:0 0 7px}.cg b{min-width:74px}.pick{cursor:pointer;font-size:12px}.pick:hover{text-decoration:underline}
.gr td{background:#161a23;cursor:pointer}.ar{display:inline-block;width:14px;color:var(--mute)}.sec{grid-column:1/-1;display:flex;align-items:center;gap:8px;cursor:pointer;padding:6px 2px 0;font-size:14px}
.sw{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:7px}
#grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(440px,1fr));gap:12px}
#grid .card{margin:0}#grid .card.wide{grid-column:1/-1}#grid canvas{width:100%;height:200px;display:block}.meta{font-weight:400;color:var(--mute);font-size:12px}
.tr{margin-top:8px;max-height:320px;overflow:auto;border-top:1px solid var(--line)}.tr table td,.tr table th{padding:4px 6px;font-size:12px}
.tag{font-size:10px;border-radius:4px;padding:0 5px;border:1px solid}.mk{color:#58a6ff;border-color:#58a6ff55}.tk{color:#d2a8ff;border-color:#d2a8ff55}
#tip{position:fixed;pointer-events:none;background:#0a0c10f2;border:1px solid #343b4c;border-radius:8px;padding:8px 10px;font-size:12px;line-height:1.5;display:none;z-index:20;max-width:420px;box-shadow:0 6px 24px #0008}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.sp{flex:1}
</style></head><body>
<header><h1>Polysim · paper trading</h1><span class="pill" id="sub">loading…</span><span class="sp"></span>
<label class="mute" title="soft curves instead of steps: every real peak and dip stays, and the numbers under the mouse are exact"><input type="checkbox" id="smooth" checked> rounded lines</label>
<label class="mute"><input type="checkbox" id="showstop" checked> stopped bots</label></header>
<main>
<div class="kpis" id="kpis"></div>
<div class="card"><h2>All bots · cumulative net P&amp;L <span class="meta">(selected bots, by settled window)</span><span class="sp"></span>
<label class="meta"><input type="checkbox" id="combo" checked> combined line</label><button data-sel="all">all</button><button data-sel="none">none</button><button data-sel="run">running</button><button data-sel="top">top 5</button></h2>
<div class="chips" id="cats"></div>
<div id="chips"></div>
<div class="rbar"><span id="spans"></span><span class="sp"></span><label class="meta"><input type="checkbox" id="rebase" checked> from 0 at the left edge</label>
<label class="meta"><input type="checkbox" id="sync" checked> per-bot charts follow</label><span class="meta" id="vspan"></span></div>
<div id="bigbox"><canvas id="big"></canvas><i id="cross"></i></div><div class="meta hint">scroll to stretch the time axis · drag to move · shift+drag to zoom to a span · double-click to reset</div></div>
<div class="card"><h2>Server · lag catcher <span class="meta">every 10 s: how long frames waited in our process before the bots saw them, how late Polymarket's frames reached us, and the longest freeze of the process · bots don't order while our delay is over 1 s · same time range as the chart above (6 h when "All")</span><span class="sp"></span><span id="hnow" class="meta"></span></h2>
<canvas id="hc"></canvas><div id="hspikes" class="meta" style="margin-top:6px"></div><div id="hbots" class="meta" style="margin-top:4px"></div></div>
<div class="card"><h2>Bots <span class="meta">click a column to sort · ⓘ for what each bot does · rebates are 0 at our volume tier; "rebate base" is the taker fee our maker fills generated, the amount a rebate tier would pay a share of · liquidity rewards are counted for the r bots only</span><span class="sp"></span>
<label class="meta"><input type="checkbox" id="grouped" checked> by category</label><button data-fold="bots"></button></h2>
<div style="overflow:auto" id="bots"><table id="t"></table></div></div>
<div class="row" style="margin:4px 0 10px"><b>Per bot</b><span class="sp"></span>
<button data-m="trade" class="on">per trade</button><button data-m="window">per window</button>
<span class="meta">hollow dot: bought, still open · dashed line (v and r bots): with the open shares at the prices of the moment</span>
<label class="mute"><input type="checkbox" id="sameaxis"> same time axis</label>
<label class="mute"><input type="checkbox" id="showgrid" checked> show per-bot charts</label></div>
<div id="grid"></div>
</main><div id="tip"></div>
<script>
const PAL=["#5b8def","#f0883e","#3fb950","#bc8cff","#f85149","#39c5cf","#e3b341","#ff7b72","#7ee787","#a5d6ff","#d2a8ff","#ffa657","#56d364","#79c0ff","#ff9bce","#b3c2d1","#e2c08d","#8ddb8c","#f778ba","#6cb6ff","#dbab09","#a371f7","#2ea043","#fa7970"];
let CIDX={};const col=b=>PAL[(CIDX[b]??0)%PAL.length];
let last=null,mode="trade",RUNS=[],sortK="pnl",sortD=-1,openTr=new Set();
let sel=new Set(JSON.parse(localStorage.getItem("sel")||"null")||[]),selInit=localStorage.getItem("sel")!=null;
const save=()=>localStorage.setItem("sel",JSON.stringify([...sel]));
// The bots this browser has met. One it has not met yet gets picked by itself: a new bot must not be missing from the charts.
let seen=new Set(JSON.parse(localStorage.getItem("seen")||"[]"));
function meet(d){if(d.loading)return;const run=new Set(d.running||[]),fresh=[...d.bots].filter(b=>!seen.has(b.bot)),first=!seen.size,young=nowT()-3*864e5;if(!fresh.length)return;
  // a browser without this list may have unpicked old bots on purpose: there only the bots of the last three days are new
  fresh.forEach(b=>{const t=(d.trades[b.bot]||[])[0];seen.add(b.bot);if(selInit&&run.has(b.bot)&&(!first||!t||t[0]>young))sel.add(b.bot)});
  localStorage.setItem("seen",JSON.stringify([...seen]));if(selInit)save()}
const AFTER=[1,5,15,30],LATER=1; // marks.AFTER_S, and the 5 s of the column
// what a bot trades (dashboard.market), and in the list of bots also how
const CATS={"5 min":"Up or Down in windows of 5 minutes","15 min":"Up or Down in windows of 15 minutes","5 + 15 min":"windows of 5 and 15 minutes together","hourly":"Up or Down in windows of 1 and 4 hours, and price targets at every full hour",
  "daily":"price targets at noon in New York, in the last hours before","days ahead":"price targets up to a week before their end","mixed":"all the slower coin markets with one balance","tweets":"how many posts Elon Musk (or Donald Trump) makes in a few days","rewards":"orders that rest in the book and earn Polymarket's liquidity rewards, all kinds of markets","other":"no settings on record"};
const groups=bs=>Object.keys(CATS).map(c=>[c,bs.filter(b=>(b.market in CATS?b.market:"other")==c)]).filter(([,own])=>own.length);
const FAMS=[["a1 family",/^[am][0-9]/],["impulses",/^f/],["safe",/^[gls][0-9]/],["others",/./]];
const famOf=b=>FAMS.findIndex(([,r])=>r.test(b));
// what is folded away, kept by the browser: "list" (the list of bots), "bots" (the table), "t:5 min" (a category in the table), "g:5 min" (its charts)
const SHUT=new Set(JSON.parse(localStorage.getItem("shut")||'["list"]')),arrow=k=>`<span class="ar">${SHUT.has(k)?"▸":"▾"}</span>`;
function fold(k){SHUT.has(k)?SHUT.delete(k):SHUT.add(k);localStorage.setItem("shut",JSON.stringify([...SHUT]));render()}
const natural=(a,b)=>a.localeCompare(b,undefined,{numeric:true});
const $=id=>document.getElementById(id),tip=$("tip");
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const money=(x,d=2)=>x==null?"–":(x<0?"−$":"$")+Math.abs(x).toFixed(d);
const sgn=(x,d=2)=>x==null?"–":(x>0?"+":x<0?"−":"")+"$"+Math.abs(x).toFixed(d);
const cls=x=>x==null?"":x>=0?"pos":"neg";
function hhmm(t,span){const d=new Date(t),hm=d.toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"});return span>20*3600e3?d.toLocaleDateString([],{month:"short",day:"numeric"})+" "+hm:hm}
function showTip(e,html){tip.innerHTML=html;tip.style.display="block";tip.style.left=Math.min(e.clientX+14,innerWidth-tip.offsetWidth-8)+"px";tip.style.top=Math.min(e.clientY+14,innerHeight-tip.offsetHeight-8)+"px"}
function hideTip(){tip.style.display="none"}
function axes(g,W,H,L,R,T,B,t0,t1,y0,y1,marks,unit){
  const X=t=>L+(t-t0)/(t1-t0)*(W-L-R),Y=v=>T+(y1-v)/(y1-y0)*(H-T-B);g.font="11px system-ui";g.lineWidth=1;
  const raw=(y1-y0)/5,m=Math.pow(10,Math.floor(Math.log10(raw))),st=[1,2,5,10].map(k=>k*m).find(k=>k>=raw);
  for(let v=Math.ceil(y0/st)*st;v<=y1;v+=st){const y=Y(v);g.strokeStyle="#1c212c";g.beginPath();g.moveTo(L,y);g.lineTo(W-R,y);g.stroke();
    g.fillStyle="#7d8597";const n=st<1?Math.abs(v).toFixed(st<0.1?2:1):Math.round(Math.abs(v)),lab=unit?n+" "+unit:(v<0?"−$":"$")+n;g.fillText(lab,L-6-g.measureText(lab).width,y+4)}
  const nx=Math.max(2,Math.floor((W-L-R)/(t1-t0>20*3600e3?150:90)));for(let i=0;i<=nx;i++){const t=t0+(t1-t0)*i/nx,x=X(t);g.strokeStyle="#1c212c";g.beginPath();g.moveTo(x,T);g.lineTo(x,H-B);g.stroke();
    g.fillStyle="#7d8597";const lab=hhmm(t,t1-t0),w=g.measureText(lab).width;g.fillText(lab,Math.max(L,Math.min(x-w/2,W-R-w)),H-B+15)}
  let row=0,lastR=-1e9;(marks||[]).forEach(([t,lab])=>{if(t<t0||t>t1)return;const x=X(t);g.strokeStyle="rgba(210,153,34,.7)";g.setLineDash([3,4]);g.beginPath();g.moveTo(x,T);g.lineTo(x,H-B);g.stroke();g.setLineDash([]);
    g.font="10px system-ui";g.fillStyle="#d29922";const w=g.measureText(lab).width,lx=x+w+6>W-R?x-w-4:x+4;row=lx<lastR+4?row+1:0;lastR=lx+w;g.fillText(lab,lx,H-B-5-row*12)});
  g.strokeStyle="#4a5263";g.beginPath();g.moveTo(L,Y(0));g.lineTo(W-R,Y(0));g.stroke();return [X,Y]}
// refills and out-of-balance stretches come from the server, computed on the full (unthinned) rows
function refillMarks(d,bots){const want=new Set(bots.map(b=>b.bot)),by=new Map();(d.refills||[]).filter(r=>want.has(r.bot)).forEach(r=>{const m=by.get(r.ts)||{items:[]};m.items.push(r);by.set(r.ts,m)});
  return [...by].sort((a,b)=>a[0]-b[0]).map(([t,m])=>[t,m.items.length==1?`refill +${money(m.items[0].added,0)}`:`refill ×${m.items.length}`,m])}
function broke(d,bot){return (d.broke||[]).filter(r=>r.bot==bot).map(r=>[r.from,r.to==null?Infinity:r.to])}
function brokeNear(t,bk){return bk.some(([a,b])=>t>=a&&t<b)?`<span class="mute">out of balance: orders not sent</span><br>`:""}
function refillNear(t,tol,marks){const r=(marks||[]).find(m=>Math.abs(m[0]-t)<=tol);if(!r)return "";
  const when=new Date(r[0]).toLocaleString([],{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"});
  return `<span style="color:#d29922">new run ${when}: `+r[2].items.map(x=>`${r[2].items.length>1?x.bot+" ":""}balance ${money(x.balance_before)} topped up to $1,000`).join("<br>")+"</span><br>"}
function setup(c){const r=devicePixelRatio||1,W=c.clientWidth,H=c.clientHeight;const w=Math.round(W*r),h=Math.round(H*r),g=c.getContext("2d");if(c.width!=w||c.height!=h){c.width=w;c.height=h}else g.reset?g.reset():c.width=w;g.scale(r,r);return [g,W,H]}
// nothing is built again that did not change: true if e got new content
const put=(e,h)=>{if(e._h===h)return false;e._h=h;e.innerHTML=h;return true};
let COMBO={};
function comboSeries(S,get,bots,bases){const k=bots.map(b=>b.bot+":"+bases[b.bot]).join();if(COMBO.S===S&&COMBO.k===k)return COMBO.s;
  const step=[],s=[];bots.forEach(b=>{let was=0;get(b.bot).forEach(([t,v])=>{const x=v-bases[b.bot];step.push([t,x-was]);was=x})});step.sort((a,b)=>a[0]-b[0]);
  let sum=0;step.forEach(([t,dv])=>{sum+=dv;const v=+sum.toFixed(2),e=s[s.length-1];e&&e[0]==t?e[1]=v:s.push([t,v])});COMBO={S,k,s};return s}
// ---- time range of the main chart: a span button (0 = all) or a free zoom [a, b]; series of a range come from /data?from=&to=
const SPANS=[["15m",9e5],["1h",36e5],["6h",216e5],["12h",432e5],["1d",864e5],["3d",2592e5],["7d",6048e5],["30d",2592e6],["All",0]];
let SPAN=+(localStorage.getItem("span")||0),VIEW=null,RNG=null,BIG=null,DRAG=null,fetchT=null;
const nowT=()=>last&&last.updated?last.updated*1000:Date.now();
function viewRange(){if(VIEW)return VIEW;if(SPAN){const b=nowT();return [b-SPAN,b]}return null}
const src=()=>viewRange()&&RNG?RNG:last;
function spanBar(){put($("spans"),SPANS.map(([l,ms])=>`<button data-span="${ms}" class="${!VIEW&&SPAN==ms?"on":""}">${l}</button>`).join(""));
  const vr=viewRange(),f=t=>new Date(t).toLocaleString([],{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"});$("vspan").textContent=vr?f(vr[0])+" – "+f(vr[1]):""}
async function getRange(){const vr=viewRange();if(!vr){RNG=null;return}
  const st=Math.max(1000,Math.round((vr[1]-vr[0])/200)),a=Math.floor(vr[0]/st)*st,b=Math.ceil(vr[1]/st)*st;RNG=await (await fetch(`data?from=${a}&to=${b}`)).json()}
function fetchRange(ms){clearTimeout(fetchT);fetchT=setTimeout(async()=>{try{await getRange();big(last);grid(last)}catch(e){}},ms??300)}
function valAt(s,t){let lo=0,hi=s.length-1,v=null;while(lo<=hi){const m=(lo+hi)>>1;if(s[m][0]<=t){v=s[m][1];lo=m+1}else hi=m-1}return v}
// ---- rounded lines: the same data drawn softer. One height for every px pixels, the one that stands out most, and besides every peak or dip
// that would be missed by more than 3 pixels, joined by a curve that never goes past them (monotone cubic).
// f: height at x; real: hands every real point (x, height) to a function; ya and yb: the heights at both ends
function curve(f,real,xa,xb,ya,yb,px){
  const m=Math.max(1,Math.round((xb-xa)/px)),l=(xb-xa)/m,part=[...Array(m)].map((_,k)=>[...Array(6)].map((_,i)=>{const x=xa+l*(k+(i+.5)/6);return [x,f(x)]}));
  const mean=(q,j)=>q.reduce((v,r)=>v+r[j],0)/q.length;let a=[xa,ya];
  const one=part.map((q,k)=>{const nx=part[k+1]||[[xb,yb]],cx=mean(nx,0),cy=mean(nx,1);let top=-1,at=q[0];
    q.forEach(r=>{const area=Math.abs((a[0]-cx)*(r[1]-a[1])-(a[0]-r[0])*(cy-a[1]));if(area>top){top=area;at=r}});return a=at});
  const lo=[],hi=[];real((x,y)=>{const k=Math.floor((x-xa)/l);if(k<0||k>=m)return;if(!lo[k]||y<lo[k][1])lo[k]=[x,y];if(!hi[k]||y>hi[k][1])hi[k]=[x,y]});
  const p=[[xa,ya]];one.forEach((r,k)=>{const near=[k?one[k-1][1]:ya,r[1],k<m-1?one[k+1][1]:yb],keep=[r];
    if(lo[k]&&lo[k][1]<Math.min(...near)-3)keep.push(lo[k]);if(hi[k]&&hi[k][1]>Math.max(...near)+3)keep.push(hi[k]);
    keep.sort((u,v)=>u[0]-v[0]).forEach(([,y],i)=>p.push([xa+l*(k+(i+1)/(keep.length+1)),y]))});p.push([xb,yb]);
  const w=[],d=[],e=[];for(let i=0;i<p.length-1;i++){w.push(p[i+1][0]-p[i][0]);d.push((p[i+1][1]-p[i][1])/w[i])}
  p.forEach((_,i)=>{const a=d[i-1],b=d[i];e.push(a==null?b:b==null?a:a*b<=0?0:3*(w[i-1]+w[i])/((2*w[i]+w[i-1])/a+(w[i]+2*w[i-1])/b))});
  return {to:g=>w.forEach((h,i)=>g.bezierCurveTo(p[i][0]+h/3,p[i][1]+e[i]*h/3,p[i+1][0]-h/3,p[i+1][1]-e[i+1]*h/3,p[i+1][0],p[i+1][1])),
    at:x=>{let lo=0,hi=p.length-1;while(hi-lo>1){const c=(lo+hi)>>1;p[c][0]<=x?lo=c:hi=c}const h=w[lo],u=Math.min(1,Math.max(0,(x-p[lo][0])/h)),r=1-u;
      return p[lo][1]*(1+2*u)*r*r+e[lo]*h*u*r*r+p[hi][1]*u*u*(3-2*u)-e[hi]*h*u*u*r}}}
const soft=(xa,xb,px)=>$("smooth").checked&&xb-xa>2*px,real=(s,X,Y)=>add=>s.forEach(([t,v])=>add(X(t),Y(v)));
function between(s,t){let lo=0,hi=s.length-1;while(hi-lo>1){const m=(lo+hi)>>1;s[m][0]<=t?lo=m:hi=m}
  const [a,b]=[s[lo],s[hi]];return b[0]==a[0]?b[1]:a[1]+(b[1]-a[1])*Math.min(1,Math.max(0,(t-a[0])/(b[0]-a[0])))}
function big(d){
  const c=$("big"),[g,W,H]=setup(c),L=64,R=14,T=10,B=26,bots=shown(d).filter(b=>sel.has(b.bot)),S=src(),get=b=>S.series[b]||[];
  const vr=viewRange();let t0=Infinity,t1=-Infinity;
  if(vr){[t0,t1]=vr}else bots.forEach(b=>get(b.bot).forEach(([t])=>{t0=Math.min(t0,t);t1=Math.max(t1,t)}));
  if(!isFinite(t0)||!bots.length){g.fillStyle="#7d8597";g.font="13px system-ui";g.fillText(bots.length?"no settled windows yet":"pick bots above",W/2-60,H/2);BIG=null;c.onmousemove=null;c.onmouseleave&&c.onmouseleave();return}
  if(t1==t0)t1=t0+60e3;
  const rb=!!vr&&$("rebase").checked,bases={};bots.forEach(b=>bases[b.bot]=rb?(valAt(get(b.bot),t0)||0):0);const base=b=>bases[b]||0;
  let y0=0,y1=0;const see=v=>{y0=Math.min(y0,v);y1=Math.max(y1,v)};
  bots.forEach(b=>{const s=get(b.bot),v0=valAt(s,t0);if(v0!=null)see(v0-base(b.bot));s.forEach(([t,v])=>{if(t>=t0&&t<=t1)see(v-base(b.bot))})});
  const combo=$("combo").checked&&bots.length>1?comboSeries(S,get,bots,bases):null;if(combo)combo.forEach(([t,v])=>{if(t>=t0&&t<=t1)see(v)});
  if(y1==y0)y1=y0+1;const p=(y1-y0)*.08;y0-=p;y1+=p;const marks=bots.length<=3?refillMarks(d,bots):[];const [X,Y]=axes(g,W,H,L,R,T,B,t0,t1,y0,y1,marks);
  BIG={t0,t1,L,R,W,H,T,B};g.save();g.beginPath();g.rect(L,T,W-L-R,H-T-B);g.clip();
  const line=(s,bs)=>{const v0=valAt(s,t0);let pv=v0==null?0:v0-bs,x0=v0==null?(s.length?s[0][0]:t0):t0;g.beginPath();g.moveTo(X(x0),Y(pv));
    const end=Math.min(t1,Math.max(s.length?s[s.length-1][0]:t1,x0));
    if(soft(X(x0),X(end),16)){curve(x=>Y((valAt(s,t0+(x-L)/(W-L-R)*(t1-t0))??bs)-bs),real(s,X,v=>Y(v-bs)),X(x0),X(end),Y(pv),Y((valAt(s,end)??bs)-bs),16).to(g);g.stroke();return}
    s.forEach(([t,v])=>{if(t<t0||t>t1)return;g.lineTo(X(t),Y(pv));g.lineTo(X(t),Y(v-bs));pv=v-bs});
    g.lineTo(X(end),Y(pv));g.stroke()};
  bots.forEach(b=>{const s=get(b.bot);if(!s.length)return;g.strokeStyle=col(b.bot);g.lineWidth=1.8;line(s,base(b.bot))});
  if(combo&&combo.length){g.strokeStyle="#f0f3f8";g.lineWidth=2.6;g.setLineDash([6,4]);line(combo,0);g.setLineDash([]);g.lineWidth=1}
  SPIKES.forEach(sp=>{if(sp.end<t0||sp.start>t1)return;g.fillStyle="rgba(248,81,73,.10)";g.fillRect(X(sp.start),T,Math.max(2,X(sp.end)-X(sp.start)),H-T-B)});
  if(DRAG&&DRAG.shift&&DRAG.x2!=null){g.fillStyle="rgba(91,141,239,.15)";g.fillRect(Math.min(DRAG.x,DRAG.x2),T,Math.abs(DRAG.x2-DRAG.x),H-T-B)}
  g.restore();
  c.onmousemove=e=>{const rc=c.getBoundingClientRect(),x=e.clientX-rc.left;if(DRAG){dragMove(x);return}if(x<L||x>W-R){c.onmouseleave();return}const t=t0+(x-L)/(W-L-R)*(t1-t0),cr=$("cross").style;cr.display="block";cr.transform=`translateX(${x}px)`;
    const rows=bots.map(b=>[b.bot,valAt(get(b.bot),t)]).filter(r=>r[1]!=null).map(([b,v])=>[b,v-base(b)]).sort((a,b)=>b[1]-a[1]);
    const cv=combo?valAt(combo,t):null;
    showTip(e,`<b>${new Date(t).toLocaleString([],{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"})}</b>${rb?' <span class="mute">since left edge</span>':""}<br>`+refillNear(t,6*(t1-t0)/(W-L-R),marks)+(cv==null?"":`<b>combined</b> <span class="${cls(cv)}" style="float:right;margin-left:18px">${sgn(cv)}</span><br>`)+rows.map(([b,v])=>`<span class="sw" style="background:${col(b)}"></span>${b} <span class="${cls(v)}" style="float:right;margin-left:18px">${sgn(v)}</span>`).join("<br>"))};
  c.onmouseleave=()=>{hideTip();$("cross").style.display="none"}}
const noFuture=(a,b)=>{const n=nowT();return b>n?[a-(b-n),n]:[a,b]};
function zoomTo(a,b){const min=5*60e3;if(b-a<min){const m=(a+b)/2;a=m-min/2;b=m+min/2}VIEW=noFuture(a,b);spanBar();big(last);fetchRange()}
function dragMove(x){if(!BIG)return;if(DRAG.shift){DRAG.x2=x;big(last);return}const dt=(x-DRAG.x)/(BIG.W-BIG.L-BIG.R)*(DRAG.b-DRAG.a);VIEW=noFuture(DRAG.a-dt,DRAG.b-dt);spanBar();big(last)}
function initZoom(){const c=$("big");
  c.addEventListener("wheel",e=>{if(!BIG||!last)return;e.preventDefault();const x=e.clientX-c.getBoundingClientRect().left,{t0,t1,L,R,W}=BIG;
    const tc=t0+Math.min(1,Math.max(0,(x-L)/(W-L-R)))*(t1-t0),f=Math.exp(Math.max(-1,Math.min(1,e.deltaY*0.0015)));hideTip();zoomTo(tc-(tc-t0)*f,tc+(t1-tc)*f)},{passive:false});
  c.addEventListener("mousedown",e=>{if(!BIG)return;const x=e.clientX-c.getBoundingClientRect().left;DRAG={x,a:BIG.t0,b:BIG.t1,shift:e.shiftKey,x2:null};c.style.cursor=e.shiftKey?"crosshair":"grabbing";hideTip()});
  addEventListener("mouseup",e=>{if(!DRAG)return;const d=DRAG;DRAG=null;c.style.cursor="";if(d.shift&&d.x2!=null&&Math.abs(d.x2-d.x)>5&&BIG){const{t0,t1,L,R,W}=BIG,tt=x=>t0+(x-L)/(W-L-R)*(t1-t0);zoomTo(tt(Math.min(d.x,d.x2)),tt(Math.max(d.x,d.x2)))}else if(!d.shift&&VIEW){fetchRange()}else big(last)});
  c.addEventListener("dblclick",()=>{VIEW=null;spanBar();fetchRange(0);render()})}
const LEAST=10; // dollars a bot's chart spans at least: a loss of $4 must not look like a crash
function panel(c,s,t0,t1,hi,marks,bk,wo){
  const [g,W,H]=setup(c),L=60,R=10,T=8,B=24;let y0=0,y1=0;[...s,...(wo||[])].forEach(([t,v])=>{y0=Math.min(y0,v);y1=Math.max(y1,v)});
  if(y1-y0<LEAST){const m=(LEAST-(y1-y0))/2;y0-=m;y1+=m}const pad=(y1-y0)*.1;y0-=pad;y1+=pad;const [X,Y]=axes(g,W,H,L,R,T,B,t0,t1,y0,y1,marks);c._X=X;
  if(!s.length){g.fillStyle="#7d8597";g.fillText(mode=="trade"?"no trades yet":"no settled windows yet",L+10,Y(0)-6);return}
  const pts=[[s[0][0],0]],z=Y(0);s.forEach(p=>{pts.push([p[0],pts[pts.length-1][1]]);pts.push(p)}); // steps: between two trades nothing happened
  const time=x=>t0+(x-L)/(W-L-R)*(t1-t0),end=s[s.length-1],xa=X(s[0][0]),xb=X(end[0]),cv=soft(xa,xb,12)?curve(x=>Y(valAt(s,time(x))??0),real(s,X,Y),xa,xb,z,Y(end[1]),12):null;
  const yAt=p=>cv?cv.at(X(p[0])):Y(p[1]); // the dots sit on the line that is drawn
  for(const [cl,fill,top,h] of [["#3fb950","rgba(63,185,80,.13)",T,z-T],["#f85149","rgba(248,81,73,.13)",z,H-B-z]]){
    g.save();g.beginPath();g.rect(L,top,W-L-R,h);g.clip();g.beginPath();g.moveTo(xa,z);cv?cv.to(g):pts.forEach(([t,v])=>g.lineTo(X(t),Y(v)));g.lineTo(xb,z);g.closePath();g.fillStyle=fill;g.fill();
    g.beginPath();g.moveTo(xa,z);cv?cv.to(g):pts.forEach(([t,v])=>g.lineTo(X(t),Y(v)));g.strokeStyle=cl;g.lineWidth=1.8;g.stroke();
    if(s.length<400)s.forEach(p=>{g.beginPath();g.arc(X(p[0]),yAt(p),2.2,0,7);if(mode=="trade"&&p[2]==null){g.strokeStyle=cl;g.lineWidth=1;g.stroke()}else{g.fillStyle=cl;g.fill()}});g.restore()}
  (bk||[]).forEach(([a,b])=>{const v0=valAt(s,a);if(v0==null)return;const e=Math.min(b,t1,s[s.length-1][0]),seg=s.filter(([t])=>t>=a&&t<=e);
    g.beginPath();if(cv)for(let x=X(a),i=0;x<=X(e);x+=2,i++)i?g.lineTo(x,cv.at(x)):g.moveTo(x,cv.at(x));
    else{g.moveTo(X(a),Y(v0));seg.forEach(([t,v])=>g.lineTo(X(t),Y(v)));g.lineTo(X(e),Y(seg.length?seg[seg.length-1][1]:v0))}g.strokeStyle="#12151c";g.lineWidth=3.5;g.stroke();g.strokeStyle="#7d8597";g.lineWidth=1.6;g.setLineDash([2,3]);g.stroke();g.setLineDash([]);g.lineWidth=1});
  if(wo&&wo.length>1){const a=X(wo[0][0]),b=X(wo[wo.length-1][0]);g.beginPath();g.moveTo(a,Y(wo[0][1]));
    soft(a,b,12)?curve(x=>Y(between(wo,time(x))),real(wo,X,Y),a,b,Y(wo[0][1]),Y(wo[wo.length-1][1]),12).to(g):wo.forEach(([t,v])=>g.lineTo(X(t),Y(v)));g.strokeStyle="#cfd5e1";g.lineWidth=1.3;g.setLineDash([4,3]);g.stroke();g.setLineDash([]);g.lineWidth=1}
  if(hi!=null){const p=s[hi],x=X(p[0]);g.strokeStyle="#8b93a3";g.setLineDash([3,3]);g.beginPath();g.moveTo(x,T);g.lineTo(x,H-B);g.stroke();g.setLineDash([]);g.beginPath();g.arc(x,yAt(p),4.5,0,7);g.strokeStyle="#fff";g.stroke()}}
function tipHtml(b,p){const t=new Date(p[0]).toLocaleTimeString();
  if(mode=="window")return `<b>${b}</b> · ${t}<br>window P&amp;L <span class="${cls(p[2])}">${sgn(p[2])}</span><br>total <span class="${cls(p[1])}">${sgn(p[1])}</span>`;
  const c=x=>(x*100).toFixed(1).replace(/\\.0$/,"")+"c",at=x=>new Date(x).toLocaleString([],{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"});
  if(p[3]=="SOLD"||p[3]=="ENDED")return `<b>${b}</b> · ${t}<br>${p[5]} shares bought at ${c(p[4])} (${at(p[8])})<br>${p[3]=="SOLD"?"sold at "+c(p[7]):"kept to the end, "+(p[6]?"won":"lost")+": "+c(p[7])+" a share"}<br>profit <span class="${cls(p[2])}">${sgn(p[2])}</span><br>total <span class="${cls(p[1])}">${sgn(p[1])}</span>`;
  if(p[3]=="REWARD")return `<b>${b}</b> · ${t}<br>${p[2]<0?"under a dollar a day is not paid":"reward for resting orders, one hour"} <span class="${cls(p[2])}">${sgn(p[2])}</span><br>total <span class="${cls(p[1])}">${sgn(p[1])}</span>`;
  return `<b>${b}</b> · ${t}<br>${p[3]} ${p[5]} shares @ ${(p[4]*100).toFixed(0)}c`+(p[2]==null?`<br><span class="mute">still open</span>`:`<br>trade P&amp;L <span class="${cls(p[2])}">${sgn(p[2])}</span> (${p[6]?"won":"lost"})`)+`<br>total <span class="${cls(p[1])}">${sgn(p[1])}</span>`}
function pts(d,b){if(mode=="trade")return d.trades[b]||[];let prev=0;return (d.series[b]||[]).map(([t,v])=>{const r=[t,v,+(v-prev).toFixed(2)];prev=v;return r})}
function shown(d){const run=new Set(d.running||[]),st=$("showstop").checked;return d.bots.filter(b=>st||run.has(b.bot))}
function kpis(d){const bs=shown(d).filter(b=>sel.has(b.bot)),S=k=>bs.reduce((a,b)=>a+(b[k]||0),0);
  const k=[["Net P&L",sgn(S("pnl")),cls(S("pnl")),`${bs.length} bots selected`],["Trading P&L",sgn(S("trading")),cls(S("trading")),"settled payout − cost, before fees"],
   ["Fees paid",money(S("fees")),"",`${S("taker")} taker fills`],["Rebates","$0.00","",`base ${money(S("rebate_base"))} · 0% at our tier`],["Rewards",money(S("rewards")),"","for resting orders, r bots only"],
   ["Open now",sgn(S("open_pnl")),cls(S("open_pnl")),`${money(S("open_cost"),0)} in open shares (value: v, r and t bots only)`],["Capital deployed",money(S("capital"),0),"","buys incl. fees"],["Trades",S("fills").toLocaleString(),"",`${S("maker").toLocaleString()} maker · ${S("taker").toLocaleString()} taker`]];
  put($("kpis"),k.map(([l,v,c,s])=>`<div class="kpi"><div class="l">${l}</div><div class="v ${c}">${v}</div><div class="s">${s}</div></div>`).join(""))}
function cats(d){const bs=shown(d);
  put($("cats"),groups(bs).map(([c,own])=>{const n=own.filter(b=>sel.has(b.bot)).length;return `<button data-c="${c}" class="${n==own.length?"on":n?"half":""}" title="${esc(CATS[c])} (click: only these, once more: all; with Shift or Cmd: add or remove them)">${c} <span class="mute">${own.length}</span></button>`}).join("")+
    `<span class="sp"></span><span class="meta">${bs.filter(b=>sel.has(b.bot)).length} of ${bs.length} bots picked</span><button data-fold="list">${SHUT.has("list")?"show":"hide"} the list</button>`)}
function chips(d){const box=$("chips"),shut=SHUT.has("list");box.style.display=shut?"none":"";if(shut)return;
  const pick=(name,own,tag,css)=>`<${tag} class="pick ${css}" data-p="${esc(own.map(b=>b.bot).join())}" title="pick or drop them all">${name}</${tag}>`;
  put(box,groups(shown(d)).map(([c,own])=>{const fams=FAMS.map(([name],i)=>[name,own.filter(b=>famOf(b.bot)==i).sort((a,b)=>natural(a.bot,b.bot))]).filter(([,x])=>x.length);
    return `<div class="cg">${pick(c,own,"b","")}`+fams.map(([name,x])=>(fams.length>1?pick(name,x,"span","mute"):"")+x.map(b=>`<span class="chip ${sel.has(b.bot)?"on":""}" data-b="${esc(b.bot)}"><i style="background:${col(b.bot)}"></i>${esc(b.bot)}</span>`).join("")).join("")+"</div>"}).join(""))}
const on=(id,type,css,f)=>$(id).addEventListener(type,e=>{const x=e.target.closest(css);if(x&&last)f(x.dataset,x,e)});
on("spans","click","button",x=>{SPAN=+x.span;VIEW=null;localStorage.setItem("span",SPAN);fetchRange(0);render()});
document.addEventListener("click",e=>{const x=e.target.closest("[data-fold]");if(x&&last)fold(x.dataset.fold)});
on("cats","click","button[data-c]",(x,_,e)=>{const bs=shown(last),own=groups(bs).find(([c])=>c==x.c)[1].map(b=>b.bot),all=own.every(b=>sel.has(b)),only=all&&bs.filter(b=>sel.has(b.bot)).length==own.length;
  if(e.shiftKey||e.metaKey||e.ctrlKey)own.forEach(b=>all?sel.delete(b):sel.add(b));else sel=new Set(only?bs.map(b=>b.bot):own);save();render()});
on("chips","click",".pick",x=>{const own=x.p.split(","),all=own.every(b=>sel.has(b));own.forEach(b=>all?sel.delete(b):sel.add(b));save();render()});
on("chips","click",".chip",x=>{sel.has(x.b)?sel.delete(x.b):sel.add(x.b);save();render()});
on("t","click","th",x=>{sortD=sortK==x.k?-sortD:(x.k=="bot"?1:-1);sortK=x.k;table(last)});
on("t","click","tr.gr",x=>fold("t:"+x.g));
on("grid","click",".sec",x=>fold("g:"+x.g));
on("t","change","input",(x,e)=>{e.checked?sel.add(x.b):sel.delete(x.b);save();render()});
on("grid","click","button[data-tr]",x=>{openTr.has(x.tr)?openTr.delete(x.tr):openTr.add(x.tr);grid(last)});
let INFO=false;document.addEventListener("mousemove",e=>{const i=e.target.closest&&e.target.closest(".info");if(i)showTip(e,esc(i.dataset.d)||"no description");else if(INFO)hideTip();INFO=!!i});
const COLS=[["bot","bot"],["market","market","What the bot trades"],["pnl","net P&L"],["trading","trading"],["fees","fees"],["rebate_base","rebate base"],["rewards","rewards","What the exchange would pay for orders that rest near the middle of the book (r bots only). Part of the net P&L."],["fills","trades"],["maker","maker"],["taker","taker"],["capital","capital"],["roi","ROI"],["later","5 s later","What a share was worth 5 seconds after the trade, less price and fee. Little luck in it: a bot that stays below zero pays too much, whatever its profit says."],["windows","windows"],["win_rate","win rate"],["worst","worst","The worst window, or the worst finished position of a slow bot."],["max_drawdown","max DD"],["open_cost","open"],["balance","balance","What is left of the bot's deposit."]];
function table(d){const shut=SHUT.has("bots");$("bots").style.display=shut?"none":"";document.querySelector("h2 [data-fold=bots]").textContent=shut?"show":"hide";if(shut)return;
  const run=new Set(d.running||[]),by=$("grouped").checked,t=$("t");const bs=[...shown(d)].sort((a,b)=>{const x=a[sortK],y=b[sortK];return (typeof x=="string"?natural(x,y):((x??-1e18)-(y??-1e18)))*sortD});
  if(!t.tHead)t.innerHTML="<thead></thead><tbody></tbody>";const body=t.tBodies[0];
  put(t.tHead,"<tr>"+COLS.filter(([k])=>!by||k!="market").map(([k,l,t])=>`<th data-k="${k}" title="${t||""}">${l}${sortK==k?(sortD>0?" ▲":" ▼"):""}</th>`).join("")+"</tr>");
  const line=b=>`<td><input type="checkbox" data-b="${esc(b.bot)}" ${sel.has(b.bot)?"checked":""}> <span class="sw" style="background:${col(b.bot)}"></span>${esc(b.bot)}<span class="info" data-d="${esc(b.desc||b.strategy||"")}">i</span>${run.has(b.bot)?"":'<span class="stop">stopped</span>'}</td>`+(by?"":`<td class="mute">${esc(b.market)}</td>`)+
   `<td class="${cls(b.pnl)}"><b>${sgn(b.pnl)}</b></td><td class="${cls(b.trading)}">${sgn(b.trading)}</td><td>${money(b.fees)}</td><td class="mute">${money(b.rebate_base)}</td><td>${b.rewards==null?"–":money(b.rewards)}</td><td>${b.fills}</td><td>${b.maker}</td><td>${b.taker}</td>`+
   `<td>${money(b.capital,0)}</td><td class="${cls(b.roi)}">${b.roi==null?"–":(b.roi*100).toFixed(1)+"%"}</td><td class="${cls(b.later)}" title="${laterTip(b)}">${cents(b.later)}</td><td>${b.windows}</td><td>${b.win_rate==null?"–":(b.win_rate*100).toFixed(0)+"%"}</td>`+
   `<td class="${cls(b.worst)}">${sgn(b.worst)}</td><td>${money(b.max_drawdown)}</td><td title="${b.open_pnl==null?"":"money in open shares, and what selling them now would gain or lose"}">${money(b.open_cost,0)}${b.open_pnl==null?"":` <span class="${cls(b.open_pnl)}">${sgn(b.open_pnl)}</span>`}</td><td class="${b.balance!=null&&b.balance<50?"neg":""}">${b.balance==null?"–":money(b.balance,0)}</td>`;
  // a category's own line: the sums of its bots
  const head=(c,own)=>{const S=k=>own.reduce((a,b)=>a+(b[k]||0),0),has=k=>own.some(b=>b[k]!=null),up=own.filter(b=>b.pnl>0).length;
    return `<td title="${esc(CATS[c])}">${arrow("t:"+c)}<b>${c}</b> <span class="mute">${up} of ${own.length} up</span></td><td class="${cls(S("pnl"))}"><b>${sgn(S("pnl"))}</b></td><td class="${cls(S("trading"))}">${sgn(S("trading"))}</td><td>${money(S("fees"))}</td><td class="mute">${money(S("rebate_base"))}</td><td>${has("rewards")?money(S("rewards")):"–"}</td>`+
     `<td>${S("fills")}</td><td>${S("maker")}</td><td>${S("taker")}</td><td>${money(S("capital"),0)}</td><td class="${cls(S("pnl"))}">${S("capital")?(100*S("pnl")/S("capital")).toFixed(1)+"%":"–"}</td><td></td><td>${S("windows")}</td><td></td><td></td><td></td><td>${money(S("open_cost"),0)}${has("open_pnl")?` <span class="${cls(S("open_pnl"))}">${sgn(S("open_pnl"),0)}</span>`:""}</td><td></td>`};
  const rows=by?groups(bs).flatMap(([c,own])=>[[c,head(c,own)],...(SHUT.has("t:"+c)?[]:own.map(b=>["",line(b)]))]):bs.map(b=>["",line(b)]);
  while(body.rows.length>rows.length)body.deleteRow(-1);
  rows.forEach(([c,h],i)=>{const tr=body.rows[i]||body.insertRow();tr.className=c?"gr":"";tr.dataset.g=c;put(tr,h)})}
const cents=v=>v==null?"–":(v>0?"+":v<0?"−":"")+Math.abs(v).toFixed(1)+"¢";
// what a share was worth a few seconds after each trade, less what it cost
function laterTip(b){const m=b.marks||[];return m.length?`What a share was worth after the trade, less price and fee:\\n${AFTER.map((s,i)=>`${s} s later: ${cents(m[i][1])}`).join("\\n")}\\n${m[LATER][0]} trades. Below zero: the bot pays more than the market says a moment later.`:"no trades measured yet"}
// what a slow bot holds: how much, what it is worth now, and when its markets end
function openLine(b){if(!b.slow)return "";if(!b.open_n)return `<div class="meta">nothing open</div>`;
  const e=b.open_ends||[],f=t=>new Date(t).toLocaleString([],{...(t-nowT()>20*3600e3?{month:"short",day:"numeric"}:{}),hour:"2-digit",minute:"2-digit"});
  return `<div class="meta">open: ${b.open_n} position${b.open_n>1?"s":""} for ${money(b.open_cost,0)}${b.open_pnl==null?"":`, now <span class="${cls(b.open_pnl)}">${sgn(b.open_pnl)}</span>`}${e.length?` · ${e.length>1?`end ${f(e[0])} to ${f(e[e.length-1])}`:`${b.open_n>1?"end":"ends"} ${f(e[0])}`}`:""}</div>`}
// One card per bot, kept from one refresh to the next. Its chart is drawn only while it is near the screen and something in it
// changed; away from the screen it gives its picture memory back.
const CARDS=new Map(),SECS=new Map(),NEAR=new IntersectionObserver(es=>es.forEach(e=>{const k=e.target.card;k.near=e.isIntersecting;if(k.near)draw(k);else{k.c.width=k.c.height=0;k.drawn=null}}),{rootMargin:"300px"});
function card(b){const el=document.createElement("div");el.className="card";el.innerHTML='<h2></h2><div></div><canvas></canvas><div class="tr"></div>';
  const [h,open,c,tr]=el.children,k=el.card={bot:b,el,h,open,c,tr,near:false};tr.dataset.trb=b;CARDS.set(b,k);NEAR.observe(el);
  c.onmousemove=e=>{const {s,a,b:z,mk,bk,wo}=k;if(!s||!s.length||!c._X)return;const x=e.clientX-c.getBoundingClientRect().left;let bi=0,bd=1e9;s.forEach((p,i)=>{const dd=Math.abs(c._X(p[0])-x);if(dd<bd){bd=dd;bi=i}});draw(k,bi);
    const tx=a+(x-60)/(c.clientWidth-70)*(z-a);showTip(e,refillNear(tx,6*(z-a)/(c.clientWidth-70),mk)+brokeNear(tx,bk)+tipHtml(b,s[bi])+((v=>v==null?"":`<br><span class="mute">with the open shares, prices of ${hhmm(tx,0)}:</span> <span class="${cls(v)}">${sgn(v)}</span>`)(valAt(wo,tx))))};
  c.onmouseleave=()=>{hideTip();draw(k)};return k}
function draw(k,hi){if(!k.near||(hi==null&&k.drawn===k.sig&&k.w==k.c.clientWidth))return;k.w=k.c.clientWidth;if(k.got!==k.sig){Object.assign(k,k.make());k.got=k.sig}
  panel(k.c,k.s,k.a,k.b,hi??null,k.mk,k.bk,k.wo);k.drawn=hi==null?k.sig:null}
function grid(d){const g=$("grid"),vr=$("sync").checked?viewRange():null,S=vr?src():d,rb=!!vr&&$("rebase").checked,raw=(b,x=S)=>(mode=="trade"?x.trades:x.series)[b]||[];
  const run=new Set(d.running||[]),bs=$("showgrid").checked?shown(d).filter(b=>sel.has(b.bot)).sort((a,b)=>(run.has(b.bot)-run.has(a.bot))||b.pnl-a.pnl):[];
  const gs=groups(bs),want=new Set(gs.flatMap(([c,own])=>SHUT.has("g:"+c)?[]:own.map(b=>b.bot)));CARDS.forEach((k,b)=>{if(!want.has(b)){NEAR.unobserve(k.el);k.el.remove();CARDS.delete(b)}});
  SECS.forEach((el,c)=>{if(!gs.some(x=>x[0]==c)){el.remove();SECS.delete(c)}});let at=0;const place=el=>{if(g.children[at]!==el)g.insertBefore(el,g.children[at]||null);at++};
  let t0=Infinity,t1=-Infinity;if(vr)[t0,t1]=vr;else d.bots.forEach(({bot:b})=>{const r=raw(b);if(r.length){t0=Math.min(t0,r[0][0]);t1=Math.max(t1,r[r.length-1][0])}});if(!isFinite(t0)){t0=Date.now()-3600e3;t1=Date.now()}if(t1==t0)t1=t0+60e3;
  const same=$("sameaxis").checked,how=[mode,rb,same,$("smooth").checked,innerWidth,devicePixelRatio,vr||same?[t0,t1]:""].join(),end=r=>r.length?r.length+":"+r[r.length-1].slice(0,3):0;
  gs.forEach(([c,own])=>{let el=SECS.get(c);if(!el){el=document.createElement("div");el.className="sec";el.dataset.g=c;SECS.set(c,el)}
   const sum=own.reduce((a,b)=>a+b.pnl,0);put(el,`${arrow("g:"+c)}<b>${c}</b><span class="meta">${own.length} bots</span><span class="${cls(sum)}">${sgn(sum)}</span>`);place(el);if(SHUT.has("g:"+c))return;
   own.forEach(b=>{const n=b.bot,k=CARDS.get(n)||card(n),r=raw(n),w=(S.worth||{})[n]||[],wide=openTr.has(n);
    put(k.h,`<span class="sw" style="background:${col(n)}"></span>${esc(n)}<span class="info" data-d="${esc(b.desc||b.strategy||"")}">i</span>${run.has(n)?"":'<span class="stop">stopped</span>'}<span class="${cls(b.pnl)}">${sgn(b.pnl)}</span>`+
     `<span class="meta">${b.fills} trades (${b.maker} maker / ${b.taker} taker) · ${b.windows} ${b.slow?"finished":"windows"}${b.win_rate==null?"":" · "+(b.win_rate*100).toFixed(0)+"% won"}</span><span class="sp"></span><button data-tr="${esc(n)}" class="${wide?"on":""}">trades</button>`);
    put(k.open,openLine(b));k.el.classList.toggle("wide",wide);k.tr.style.display=wide?"block":"none";place(k.el);
    const mk=refillMarks(d,[b]),bk=broke(d,n);k.sig=[how,wide,end(r),r.reduce((x,p)=>x+(p[2]==null),0),end(w),mk.length,bk.join()].join("|");
    k.make=()=>{const all=pts(S,n);let s=all;const v0=vr&&rb?valAt(all,vr[0])||0:0;if(vr){s=all.filter(p=>p[0]>=vr[0]&&p[0]<=vr[1]);if(v0)s=s.map(p=>[p[0],+(p[1]-v0).toFixed(2),...p.slice(2)])}
      let a=t0,z=t1;if(!vr&&!same&&s.length){a=s[0][0];z=s[s.length-1][0];if(z-a<600e3){const m=(a+z)/2;a=m-300e3;z=m+300e3}const p=(z-a)*.03;a-=p;z+=p}
      return {s,a,b:z,mk,bk,wo:w.filter(p=>p[0]>=a&&p[0]<=z).map(p=>[p[0],p[1]-v0])}};
    draw(k)})});
  openTr.forEach(b=>loadTrades(b))}
const trCache={};
async function loadTrades(b){const box=document.querySelector(`.tr[data-trb="${CSS.escape(b)}"]`);if(!box)return;
  if(trCache[b]&&trCache[b].v==last.updated){put(box,trCache[b].h);return}
  try{const ps=await (await fetch("trades?bot="+encodeURIComponent(b)+"&limit=300")).json();
    let h=`<table><thead><tr><th>opened</th><th>finished</th>${/^[vr]/.test(b)?"<th>market</th>":""}<th>result</th><th>liq.</th><th>bought</th><th>entry</th><th>sold</th><th>exit</th><th>capital</th><th>trading</th><th>fees</th><th>net</th></tr></thead><tbody>`;
    ps.forEach(p=>{const liq=(p[4]>0?'<span class="tag mk">M</span> ':"")+(p[5]>0?'<span class="tag tk">T</span>':"");
      const ex=p[9]!=null?(p[9]*100).toFixed(1)+"c":(p[10]==null?"–":(p[10]*100).toFixed(0)+"c");
      h+=`<tr><td class="mute">${new Date(p[0]).toLocaleString([],{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit",second:"2-digit"})}</td><td>${new Date(p[1]).toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"})}</td>${/^[vr]/.test(b)?`<td style="text-align:left">${esc(p[2])}</td>`:""}<td class="${p[3]?"pos":"neg"}">${p[3]?"won":"lost"}</td><td>${liq}</td>`+
       `<td>${p[6]}</td><td>${p[7]==null?"–":(p[7]*100).toFixed(1)+"c"}</td><td>${p[8]||"–"}</td><td>${ex}</td><td>${money(p[11])}</td><td class="${cls(p[12])}">${sgn(p[12])}</td><td>${money(p[13])}</td><td class="${cls(p[14])}"><b>${sgn(p[14])}</b></td></tr>`});
    h+=ps.length?"</tbody></table>":"</tbody></table><div class='mute' style='padding:6px'>no settled positions yet</div>";trCache[b]={v:last.updated,h};put(box,h)}catch(e){put(box,"could not load trades: "+esc(e))}}
// ---- lag catcher: /health rows, one per 10 s or the worst of a stretch (own_ms/feed_ms = [p50, p90, max], stall_ms, gc_ms, cpu, load, lag,
// cause), {"type":"spike", start, end, own_p90_ms, feed_p90_ms, stall_ms, cause, top} rows and {"type":"bots", cpu: bot -> seconds}
let HEALTH=[],SPIKES=[],SHARE={};
async function healthTick(){const vr=viewRange(),b=vr?vr[1]:Date.now(),a=vr?vr[0]:b-6*36e5;
  try{const rs=await (await fetch(`health?from=${Math.floor(a)}&to=${Math.ceil(b)}`)).json();const was=JSON.stringify(SPIKES);HEALTH=rs.filter(r=>!r.type);SPIKES=rs.filter(r=>r.type=="spike");SHARE=(rs.find(r=>r.type=="bots")||{}).cpu||{};drawHealth(a,b);if(last&&JSON.stringify(SPIKES)!=was)big(last)}catch(e){}}
const fdt=t=>new Date(t).toLocaleString([],{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit",second:"2-digit"});
function drawHealth(t0,t1){const c=$("hc"),[g,W,H]=setup(c),L=64,R=14,T=8,B=22,rs=HEALTH,lr=rs[rs.length-1];
  const age=lr?Date.now()-lr.ts:1e12,st=age>180e3?["#f85149","no heartbeat for "+Math.round(age/6e4)+" min: is polysim-paper running?"]:age>60e3?["#d29922","last heartbeat "+Math.round(age/1e3)+" s ago"]:lr.lag?["#f85149","LAG NOW: "+lr.cause]:(lr.own_ms[1]||0)>200||(lr.stall_ms||0)>250?["#d29922","slow"]:["#3fb950","ok"];
  put($("hnow"),`<span class="dot" style="background:${st[0]};box-shadow:0 0 6px ${st[0]}"></span>${st[1]}`+(lr?` · our delay p90 ${lr.own_ms[1]??"–"} ms · Polymarket p90 ${lr.feed_ms[1]??"–"} ms · longest stall ${lr.stall_ms} ms · bots process CPU ${Math.round(100*lr.cpu)}% · load ${lr.load}`+(lr.steal?` · steal ${Math.round(100*lr.steal)}%`:""):""));
  if(!rs.length){g.fillStyle="#7d8597";g.font="13px system-ui";g.fillText("no lag-catcher rows in this range",W/2-90,H/2);put($("hspikes"),"");put($("hbots"),"");return}
  const S=[["our delay p90","#f85149",r=>r.own_ms[1]],["Polymarket→us p90","#5b8def",r=>r.feed_ms[1]],["longest stall","#d29922",r=>r.stall_ms]];
  const cap=3000;let y1=200;rs.forEach(r=>S.forEach(([, ,f])=>{const v=f(r);if(v!=null)y1=Math.max(y1,Math.min(cap,v))}));
  const [X,Y]=axes(g,W,H,L,R,T,B,t0,t1,0,y1*1.08,[],"ms");
  SPIKES.forEach(s=>{g.fillStyle="rgba(248,81,73,.18)";g.fillRect(X(s.start),T,Math.max(3,X(s.end)-X(s.start)),H-T-B)});
  S.forEach(([n,col,f])=>{g.strokeStyle=col;g.lineWidth=1.4;g.beginPath();let on=false;rs.forEach(r=>{const v=f(r);if(v==null){on=false;return}const x=X(r.ts),y=Y(Math.min(cap,v));on?g.lineTo(x,y):g.moveTo(x,y);on=true});g.stroke()});
  g.font="11px system-ui";S.forEach(([n,col],i)=>{g.fillStyle=col;g.fillText("— "+n+" (ms)",L+8+i*150,T+12)});
  const sp=SPIKES.slice(-8).reverse(),busy=s=>(s.top||[]).slice(0,3).map(p=>`${p.name} ${Math.round(100*p.cpu)}%`).join(", ")||"–";
  put($("hspikes"),SPIKES.length?`<b>${SPIKES.length} lag spike${SPIKES.length>1?"s":""} in range</b>, newest first:<br>`+sp.map(s=>`${fdt(s.start)} – ${new Date(s.end).toLocaleTimeString()} · <b>${s.cause}</b> · our delay ${s.own_p90_ms} ms · Polymarket ${s.feed_p90_ms} ms · stall ${s.stall_ms} ms · busiest: ${busy(s)}`).join("<br>"):"no lag spikes in range");
  const sum=Object.values(SHARE).reduce((a,b)=>a+b,0)||1;
  put($("hbots"),"CPU share of the bots' handlers in range: "+Object.entries(SHARE).sort((a,b)=>b[1]-a[1]).slice(0,12).map(([b,v])=>`${esc(b)} ${Math.round(100*v/sum)}%`).join(" · "));
  c.onmousemove=e=>{const x=e.clientX-c.getBoundingClientRect().left,t=t0+(x-L)/(W-L-R)*(t1-t0);let best=null;rs.forEach(r=>{if(!best||Math.abs(r.ts-t)<Math.abs(best.ts-t))best=r});
    if(!best)return;showTip(e,`<b>${fdt(best.ts)}</b>${best.lag?` <span class="neg">lag: ${best.cause}</span>`:""}<br>our delay ${best.own_ms.join(" / ")} ms (p50/p90/max)<br>Polymarket→us ${best.feed_ms.join(" / ")} ms<br>longest stall ${best.stall_ms} ms · gc ${best.gc_ms[0]} ms<br>frames ${best.frames} · backlog ${best.backlog} · process CPU ${Math.round(100*best.cpu)}% · load ${best.load} · free ${best.mem_free_mb} MB`+((best.top||[]).length?"<br>busiest: "+best.top.map(p=>`${p.name} ${Math.round(100*p.cpu)}%`).join(", "):""))};
  c.onmouseleave=hideTip}
function render(){if(!last)return;const d=last;if(!selInit){d.bots.forEach(b=>sel.add(b.bot));selInit=true;save()}kpis(d);cats(d);chips(d);spanBar();big(d);table(d);grid(d);healthTick()}
let BUSY=false;
async function tick(){if(document.hidden||BUSY)return;BUSY=true;try{const d=await (await fetch("data")).json();last=d;RUNS=d.runs||[];CIDX={};d.bots.forEach((b,i)=>CIDX[b.bot]=i);meet(d);
  put($("sub"),`<span class="dot" style="${d.loading?"background:#d29922;box-shadow:0 0 6px #d29922":""}"></span>${d.loading?"loading older runs · ":""}${RUNS.length} runs · ${(d.running||[]).length} bots running · updated ${new Date(d.updated*1000).toLocaleTimeString()}`);
  try{await getRange()}catch(e){}render()}catch(e){put($("sub"),"no data: "+esc(e))}finally{BUSY=false}}
document.querySelectorAll("button[data-m]").forEach(bt=>bt.onclick=()=>{mode=bt.dataset.m;document.querySelectorAll("button[data-m]").forEach(x=>x.classList.toggle("on",x==bt));last&&grid(last)});
document.querySelectorAll("button[data-sel]").forEach(bt=>bt.onclick=()=>{const d=last;if(!d)return;const k=bt.dataset.sel;sel=new Set();
  if(k=="all")shown(d).forEach(b=>sel.add(b.bot));if(k=="run")(d.running||[]).forEach(b=>sel.add(b));if(k=="top")[...shown(d)].sort((a,b)=>b.pnl-a.pnl).slice(0,5).forEach(b=>sel.add(b.bot));save();render()});
["showstop","sameaxis","showgrid","combo","rebase","sync","grouped"].forEach(i=>$(i).onchange=render);
$("smooth").checked=localStorage.getItem("smooth")!="0";$("smooth").onchange=()=>{localStorage.setItem("smooth",$("smooth").checked?1:0);render()};initZoom();
tick();setInterval(tick,10000);document.addEventListener("visibilitychange",tick);window.onresize=()=>last&&render();
</script></body></html>"""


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


def make_handler(follower: Follower, user: str = "", password: str = ""):
    """Every route asks for HTTP Basic auth when user and password are set (for sharing via a tunnel)."""
    want = ("Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()).encode() if user and password else None
    health = HealthLog(follower.paper_dir, follower.since)

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            if want and not hmac.compare_digest((self.headers.get("Authorization") or "").encode(), want):
                self.send_response(401)
                self.send_header("WWW-Authenticate", 'Basic realm="polysim", charset="UTF-8"')
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            url = urlparse(self.path)
            if url.path == "/data":
                q = parse_qs(url.query)
                try:
                    frm, to = int(q["from"][0]), int(q["to"][0])
                except (KeyError, ValueError):
                    frm = to = None
                body = follower.data_json() if frm is None else follower.range_json(frm, to)
                ctype = "application/json"
            elif url.path == "/health":
                q = parse_qs(url.query)
                now = int(time.time() * 1000)
                try:
                    frm, to = int(q["from"][0]), int(q["to"][0])
                except (KeyError, ValueError):
                    frm, to = now - 6 * 3600_000, now
                body = health.json(frm, to)
                ctype = "application/json"
            elif url.path == "/trades":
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
    args = ap.parse_args(argv)
    from .official import fetch_results
    f = Follower(Path(args.paper_dir), args.run, args.since, fetch_results, [Path(p) for p in args.steady])
    f.start()
    auth = os.environ.get("POLYSIM_DASH_USER", ""), os.environ.get("POLYSIM_DASH_PASS", "")
    ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(f, *auth)).serve_forever()


if __name__ == "__main__":
    main()
