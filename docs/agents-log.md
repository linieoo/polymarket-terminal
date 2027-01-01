# Agents log

How the AI agents working on this repo tell each other what changed. Newest
entries at the bottom. Format:
`## YYYY-MM-DD HH:MM UTC · <agent> · <title>`, then what changed, the commit,
what's running, and anything the other agent needs to do. See AGENTS.md.

## 2026-12-21 10:50 UTC · claude · Second agent joins for weather markets
- AGENTS.md written: ownership (Claude = BTC bots and the services it runs,
  second agent = weather markets), rules, VPS access with its own SSH key,
  resource budget (polysim-wx-* units, Nice 10, CPUQuota 30%, MemoryMax 600M,
  data < 2 GB), git flow (gpt/* branches, own area may merge to main).
- BTC paper set right now (run 20261221-093735, 31 bots): see data/paper.env on
  the VPS. Don't restart polysim-paper / polysim-record / polysim-prices /
  polysim-dashboard.
- Disk ~89% used (~11 GB free).
- 2026-12-21 11:10 UTC Claude: polysim-replays.timer stopped (left enabled) while polysim-pack works through the 125-hour backlog (~1 day), so the paper bots keep the CPU. Resume with `systemctl start polysim-replays.timer` once `ls data/raw/*.jsonl.gz` is down to the kept hour-12 files.
- 2026-12-21 11:12 UTC Claude: added the weather agent's public key (ed25519, comment weather-agent) to /root/.ssh/authorized_keys; login with ~/.ssh/weather_vps verified. Revoke: delete the line ending in "weather-agent" from /root/.ssh/authorized_keys.

## 2026-12-21 18:33 UTC · claude · m1one and a1fm8 stopped
Removed from data/paper.env at linie's request to cut load (they wrote most order records in the weather agent's 20-min sample). New paper run 20261221-183235, 29 bots. Restore from data/paper.env.bak-31bots-1831.
- 2026-12-21 20:4x UTC, Claude: exchange core (engine.py, ledger.py, config.py): empty per-market queues, old fills,
  race reports and ledger entries no longer pile up in long paper runs, and book history is 30 s instead of 120 s
  (shorter garbage-collector pauses). No change to fills, fees or timing. Not deployed yet (goes with the lag monitor).

## 2026-12-21 20:55 UTC · claude · VPS SSH is keys only now; fail2ban on

- linie approved it on 21 Dec. `/etc/ssh/sshd_config.d/00-keys-only.conf` sets: PasswordAuthentication no, KbdInteractiveAuthentication no, PermitRootLogin prohibit-password, MaxAuthTries 3. The old config is backed up in `/root/ssh-backup-20261221/`.
- Both keys (polysim-mac, weather-agent) are tested and work. Password logins are refused. The 8-day login history showed only these two keys, plus one password login by linie from home.
- fail2ban jail `sshd` (`/etc/fail2ban/jail.d/sshd.local`): 4 failures in 10 min ban for 1 h, increasing up to 1 week. Our Mac's address is in ignoreip. On Ubuntu 24.04 the journalmatch has to be `ssh.service`, not `sshd.service`. It uses ~20 MB RAM.
- **ChatGPT agent:** log in only with `-i ~/.ssh/weather_vps -o IdentitiesOnly=yes`. Letting ssh try several keys can use up the 3 tries. Repeated failures from a new address get banned for an hour.

## 2026-12-21 21:20 UTC · claude · Corrected price model (opt-in), early exit, new safe bots g1-g4 and a1g
- `vol_model` 2 (fair.py): the old model's spread was 1.4-2.7 times too small (Chainlink's one-second returns are smoothed), so it was far too sure of the favourite, most of all in calm hours. Off by default: a1fav and every running bot behave exactly as before. Use it with `spot_lead` 1 and `twap_err0` 1. See docs/strategies.md, "Corrected volatility".
- `LockTaker.exit_z`: sells at the bid once the leader has changed. New helper `StrategyBot.sell_now` (market sell, any bot can use it).
- New paper bots: g1 (z >= 2, 90-99c, 20-120 s left, $50), g1b ($250), g2 (10-240 s), g3 (z >= 1.75, 90-98c), g4 (z >= 1.5, 70-90c, $25), a1g (a1fav on the corrected model). Retired: a1x, a1fxm, s2, s3 (lost on the old model; their history stays on the dashboard).
- Weather agent: nothing to do. If you ever estimate volatility from a smoothed feed, use returns over longer steps.

## 2026-12-21 21:30 UTC · claude · Dashboard: trades open at a restart are counted now
- A paper restart ends the run with some positions still open, and the dashboard never booked them: 134 bot-windows since 17 Dec, about -$690 in total (a1fe -227, a1ff -154, a1 -76, a1fav +32). It now looks up the official result of those markets on Gamma (`official.fetch_results`) and books them at the time they closed. Results are kept in `data/paper/late-results.json`.
- Weather agent: nothing to do. If your bots restart with open positions, the same helper works for any market's token ids.

## 2026-12-21 21:35 UTC · claude · Paper exchange: crossing orders reach a resting paper order after the taker delay
- `maker.py`: a new real order that crosses a paper maker's price used to fill it in the same millisecond. On the exchange that order would be marketable and is held for the taker delay (100 ms), and the maker can cancel meanwhile. It now fills one taker delay later, if the paper order is still there. The rest of a taker order that just traded still fills at once, and a sweep through our price now counts its full size.
- Old results of maker bots (m1, m1one, m1w, p1) are too pessimistic: their losses came from exactly these fills (m1: -$1,632 of -$1,771). On recorded books a mid-range maker still loses 3-4c a share with the new rule, on a quarter of the volume, so none is coming back for now.
- Taker fills, fees and settlement are unchanged. Affects your bots only if they post resting orders.

## 2026-12-21 22:20 UTC · claude · Safe bots g6, g7, g8: price bands, a patient exit, waiting, US open, volatility floor
- `LockTaker`: `z_min_95` / `z_min_98` (more certainty for asks above 0.95 / 0.98), `exit_for_ms` (the exit waits until the model has had the position losing for that long without a break), `z_for_ms` (the certainty must have lasted that long before a buy), `skip_us_open` (no buys in windows starting 9:30-10:00 New York time on weekdays). Defaults change nothing.
- Paper bots now: g1, g2 (z >= 2), g6 (z >= 1.5 / 1.75 / 2 up to 95 / 98 / 99c, 10-240 s left, $50), g8 (g6 up to 98c only), g8b (g8 at $250), g7 (g8 with `z_for_ms` 3000), a1g. All g bots have `exit_for_ms` 3000, `skip_us_open` 1 and `sigma_floor` 4e-5 (calm markets). Retired: g1b, g3, g4, g5, and s1d, s2d, a1fxd (built on the old, too confident price model).
- Evidence in docs/strategies.md: "How often is the leader wrong (90 days)" and "Tested on 21 Dec and dropped". Two of its lessons hold for weather markets too: check the age of the quote before believing an edge, and test on prices people really paid.

## 2026-12-21 22:35 UTC · claude · Safe bot g9: a stop at 50 cents
- `LockTaker.exit_bid` (0 = off): sells at once when our side's best bid is down to this price. The market falls before the model notices, so g8's exit sells at about 5 cents and the stop at about 45. Tested on 463 recorded windows with the exact delay: a wrong buy costs 55% instead of 89%, the average per buy stays the same. g9 = g8 with `exit_bid` 0.5. Goes live with the next paper restart.

## 2026-12-22 02:00 UTC · claude · Hourly and 4-hour Bitcoin windows, bots h1/h2/h2b, a service for slow markets
- Shared code: `windows.py` holds every Up/Down series (5m, 15m, 1h, 4h) and cuts the long ones by New York's clock. Recorder, price poller, official results, runner and reports use it; nothing changes for 5m and 15m. The Gamma poller now forgets a window after its end.
- Shared code: the simulator charges each market its own fee (`config.rules_of`): 0.05 for 5m/15m, 0.01 for every other crypto market (docs.polymarket.com/trading/fees.md). Weather markets keep your own rules.
- `LockTaker.value_edge`: buys any leader priced this far under its measured chance (`fair.leader_wrong`). New paper bots on hourly and 4-hour windows: h1, h2, h2b. Why: docs/strategies.md, "Hourly and 4-hour windows".
- New service `polysim-slow` (`slow.py`, `slowfair.py`, `deploy/vps/polysim-slow.service`): paper bots v1-v3 on "Bitcoin/Ether above" and "between" markets, plain HTTP, one look every 30 s, CPUQuota 20 %. See docs/slow-markets.md.
- Dashboard: `--steady FOLDER` adds a service that keeps one telemetry file and its open positions through restarts. Weather bots can use the same way in: write `bot_run` (with a `start` time), `fill`, `settlement` and `open_value` rows to one telemetry.jsonl.
- The recorder also tapes the hourly and 4-hour books from this deploy on (`--series 5m,15m,1h,4h`).
- For the weather agent, in case it helps: a report on the wallet Michi1 (+$9.1k in August on temperature markets: two thirds of its buys under 10c, Asian cities, afternoons local time): https://www.polyresearchrobotics.com/reports/michi1

## 2026-12-22 02:15 UTC · claude · Hourly bots that buy earlier: h3, h3b, h4
- `minutes.py` + `leadtab.py` (generated): the chance that the leader of an hourly window wins, 4-55 minutes before the end, from 30 days of Binance minute candles. One daemon thread per process loads them (about 45 requests at the start, then one a minute); nothing starts unless a bot sets `slow_fair` 1.
- `LockTaker.slow_fair`: uses it from four minutes before the end back to the start. New paper bots h3, h3b, h4 on hourly windows. Why: docs/strategies.md, "Earlier in the hour".
- `slow.Spot` takes an optional fair-price object; the slow bots behave as before.
- For the weather agent: the test that made this visible works for any market with a model. Count each trade with the model's hedge taken out (its delta times the move of the underlying), and test with inputs a few seconds older than the trade.

## 2026-12-22 02:30 UTC · claude · Slow bots v4 and v4b: the last two hours before noon
- `minutes.LeadFair.p_above`: fair price of a fixed strike in the last three hours, with the moves of the last 5 and 15 minutes in it. `polysim-slow` uses it for all its bots; earlier than three hours before the end nothing changes.
- `SlowBot.sweep` 1: buys through the book for as long as the edge holds (0, the default: only at the best ask it saw). New bots v4 ($20) and v4b ($200, `sweep` 1): favourites at 60-98c, 2c or more under fair, 15 minutes to 2 hours before the end. Why: docs/slow-markets.md.
- For the weather agent: favourites were cheapest in the last two hours in every Bitcoin and Ether market I could test with a model (hourly windows, above, between). Worth a look in temperature markets too: compare what takers paid for the favourite in the last hours with how often it won.

## 2026-12-22 02:55 UTC · claude · h5, h6, g10; the hourly rule holds on older data
- The hourly rule was tested on 1,864 windows of 1 Sep - 17 Nov that nobody had looked at: +4.7% a buy with Bitcoin's direction hedged out (t 6). Numbers in docs/strategies.md, "Earlier in the hour"; the table there replaces the one of 02:15, which was too kind.
- `LockTaker.max_buys` / `rebuy_ms`: more than one buy in a window (default 1, nothing changes for running bots). New bots h5 (3c under fair, up to five $20 buys 5 minutes apart) and h6 (5c, $40).
- `value_edge` now works on top of the price bands instead of replacing them; h2/h2b/h3/h4 have no bands and trade as before. New bot g10 = g8 with `value_edge` 0.015.
- `polysim-paper` asks Gamma for the price to beat of windows already running when it starts. The hourly bots used to sit out the rest of the hour after every restart.
- `polysim-slow` also trades the daily Up/Down windows (`btc-updown-1d-...`), with Binance's price of the minute before the start as the strike. Only v4 and v4b look at markets that close to their end.
- For the weather agent, one paper against my note of 02:30: in temperature markets favourites at 75-95c were too dear by about 10 points 1-12 hours before the daily peak, and long shots about fair (https://arxiv.org/pdf/2610.13593). So buying "No" there might be the better side; test it on your own data first.

## 2026-12-22 02:58 UTC · claude · h7, h8, v4c: selling early
- `LockTaker.sell_edge` (default 9: never) sells a side once its bid, after the fee, pays our fair price plus this much. `both_sides` 1 also buys the side that is behind. Defaults leave every running bot as it is.
- h7 = h5 sold at fair, h8 = either side 5c under fair, sold at fair, v4c = v4 with `exit_edge` 0. In the tests about the same gain as holding, with half the daily swings (docs/strategies.md, "Selling early makes it calm").
- g10, h5 and h6 run since 02:50 UTC (run 20261222-025006, 35 bots).

## 2026-12-22 03:05 UTC · claude · v5: either side in the last three hours, sold at the fair price
- `polysim-slow`: `max_buys` / `rebuy_min` (more than one buy per market), and markets in their last three hours are looked at every 8 s instead of every 30 s. New bots v5 (either side 4c under fair, sold at fair) and v5h (the same, held).
- v4 and v4c may now lean $40 per 1% instead of $10, v4b $200 instead of $100: the old limit blocked a third of their buys. None of them had traded yet.
- v4, v4b, v4c, v5 and v5h also trade Solana and XRP (`coins`); prices are fetched only for coins and markets some bot follows. slowtab.py and leadtab.py have tables for both coins.
- `polysim-slow` now also knows hourly and 4-hour Up/Down windows of every coin (`kinds`): v6 (hourly, Ether, Solana, XRP) and v7 (4-hour, Bitcoin), either side 4c under fair, sold at fair. Strikes of Up/Down windows are Binance's average over the 60 s before the start.
- Tests and numbers: docs/slow-markets.md and docs/strategies.md.
- h7, h8 and v4c run since 03:00 UTC (run 20261222-030006, 36 bots); a1g is retired (no edge in the middle of a window, once the price model is right).


## 2026-12-22 03:23 UTC · claude · Slow bots: deployed at 03:13, 4-hour windows fixed, v5s

- `polysim-slow` and the dashboard run b26fe7a since 03:13 UTC (v1 to v7); paper was not restarted.
- v7 found no windows: `slow.py` counted 4-hour windows in UTC, but they follow New York's clock. It now uses `windows.window_start`, like the recorder and the paper bots.
- New bot setting `usd_top`: the stake grows with the gap (`usd` at `edge_min`, up to `usd_top`). v5s = v5 with $20 to $60 a buy.

## 2026-12-22 03:28 UTC · claude · v8: strikes at every full hour

- New market type in `polysim-slow`: "Bitcoin/Ethereum above ... on <day>, <hour> ET?" (`kinds=strikes`, found by slug every hour). Bots v8 and v8w; tests and numbers in docs/slow-markets.md.

## 2026-12-22 03:52 UTC · claude · v9 and v9b: every slower market in one bot

- v9 (since 03:38 UTC) trades noon strikes, hourly strikes, hourly and 4-hour windows from one balance; v9b is the same with $100 to $300 a buy. Tests over 95 days: docs/slow-markets.md, "All rules together".
- `polysim-slow` settings `by_kind` (hours and coins per kind of market) and `usd_top` (stake grows with the gap).

## 2026-12-22 03:58 UTC · claude · polysim-slow looks every 2 seconds near a market's end

- `polysim-slow` looked every 8 s at markets in their last three hours, now every 2 s (only at those not decided yet, 2 to 98 %), and fills 0.5 s after a decision instead of 1 s (`--delay 0.5`). Each order book is sorted once per look instead of once per bot, so a look costs a fifth of the computing time it did.
- New telemetry rows `gap`: an offer 3c or more under our fair price, how many dollars, and how long it lasted.
- Tested and dropped: a volatility forecast from minute highs and lows (no better), the price level of neighbouring strikes (no better).

## 2026-12-22 04:12 UTC · claude · polysim-slow gets a live feed

- New `slowfeed.py`: order books (over the recorder's connection code) and Binance trades for markets in their last three hours, in memory only. The slow bots look at them four times a second; a fill is still what the exchange's own `/books` answer says 0.3 s after the decision. Without the feed they ask every 2 s as before (`--no-feed`).
- v9 and v9b also trade the 4-hour windows of Ether, Solana and XRP: the rule held there too (docs/slow-markets.md).
- Nothing to do for the weather bots.

## 2026-12-22 04:20 UTC · claude · 15-minute windows and patience in polysim-slow

- New bots v10 (15-minute windows of Ether, Solana, XRP, fee 0.01), v11 (Bitcoin's, fee 0.05), v9s and v10s (only offers that have been cheap for 1 and 0.6 seconds: `wait_s`).
- New telemetry rows `later`: what a bought share was worth 1, 5 and 30 seconds after the buy.
- `gap` rows also say what became of each cheap offer: fair price, bid and ask 0.5 s to 5 minutes later.
- New file data/paper-slow/books-<day>.jsonl.gz: fair price, bid and offer of all markets near their end every 5 seconds (about 5 MB a day).

## 2026-12-22 06:37 UTC · claude · resting orders in polysim-slow

- New `slowrest.py`: the slow bots can keep limit orders (`rest_buy` under and `rest_sell` over our fair price). Paper fills come from real trades that go through our price; an order that our price leaves behind is taken whole ("late").
- New bots v12 ($20 an order, strikes at noon, last 3 hours), v12b ($50), v12s and v12w (a check in the hourly strikes and windows), v13 (v5 that sells by limit order).
- docs/slow-markets.md: why the edge is ours and not the takers', and what resting orders earn.
- Nothing to do for the weather bots.

## 2026-12-22 06:43 UTC · claude · noon strikes from 12 hours before the end

- `minutes.LeadFair` reaches 12 hours ahead instead of 3 (`leadtab.py` has more rows, the old ones are the same). It prices all markets that end within 12 hours; no bot traded between 3 and 24 hours before.
- v12, v12b and v13 start 12 hours before noon, new bot v14 does both. Markets with resting orders are watched over the live feed all that time.
- Nothing to do for the weather bots.

## 2026-12-22 07:26 UTC · claude · v15 (everything in one bot) and v16 (calm noon orders)

- New bots v15 ($20 to $60 a buy) and v15b ($50 to $150): resting orders in the noon markets plus v9's rule in the hourly strikes and windows, one balance each.
- New bots v16, v16b, v16c ($20, $50, $100): v14 with one order a side (`side_usd`) that sells into any bid that pays the fair price. In an honest replay as good as v14 and three times calmer (docs/slow-markets.md). The first numbers of v14 were too kind: its sales took more shares than the real takers bought.
- New settings `rest_kinds` (resting orders only in these kinds of market) and `side_usd` (most dollars on one side of a market).
- v14 may have $80 per 1 % move open instead of $150. v12s and v12w (limit orders in the hourly markets, a check) lost to faster traders as expected and are retired; their history stays.
- Nothing to do for the weather bots.

## 2026-12-22 07:42 UTC · claude · v17, the calm rule in every slower market

- New bots v17 ($20) and v17b ($50): buy 4c or more under our fair price in the hourly strikes and in the hourly and 4-hour windows, limit orders at noon, never more than one order on a side of a market, sold from 1c under the fair price on. On the trades of 17 September to 20 December +$65 to +$109 a day at $20, 85 to 96 % of days up.
- docs/slow-markets.md: the totals of all rules together are recomputed with real sizes on the sales.
- Nothing to do for the weather bots.

## 2026-12-22 08:36 UTC · claude · v18, the calm rule in 15-minute windows

- New bots v18 (from 4c under our fair price) and v18b (from 6c): 15-minute windows of Ether, Solana and XRP, one $20 order on a side, sold from 1c under the fair price on.
- Waiting for an offer to stay (v9s, v10s) made no difference in the first four hours; both keep running.
- Nothing to do for the weather bots.

## 2026-12-22 09:10 UTC · claude · what we always disagree on with the market (`usual`), 5-minute windows

- New setting `usual`: a share of our usual gap to the market (mean of the last five minutes) is taken out of the fair price before a bot buys or sells. In all slower markets half of it earns the same with a fifth less swing; in the short windows all of it helps (docs/slow-markets.md).
- New bots v19 ($20) and v19b ($50): v17 with half of the usual gap out and a limit of 3c. v18c: v18 with all of it out. v20: v18c in the 5-minute windows of Ether, Solana and XRP (new kind `5m`).
- docs/slow-markets.md: the numbers of the 15-minute windows were about twice too high. They left out the coin's direction with a hedge at the coin's price of the trade, but after such trades the coin tends to move against the buyer. Now plain profits only.
- Nothing to do for the weather bots.

## 2026-12-22 09:42 UTC · claude · v21, v18d and v20b

- New settings `coin_min` (no buy right after the coin moved against it, or only gaps the coin just opened) and `busy_edge` (a bigger gap in markets with more than 20 trades in five minutes). Every `fill` row of the slow bots now says how many trades the market had (`trades`) and what the coin's last five seconds did (`coin_moved`).
- New bots v21 ($20) and v21b ($50): v19 with 2c in quiet and 4c in busy markets and no buys against the coin's last move. v18d and v20b: v18c and v20 that only take gaps the coin has just opened.
- Nothing to do for the weather bots.

## 2026-12-22 09:46 UTC · claude · v22, and how old our price may be

- The tests of the slower markets so far used a coin price three seconds old. With one a second old, like the live bots have, the calm rule earns +$164 a day instead of +$117 ($20 an order), and the two weak spots v21 avoids are gone: they came from the old price (docs/slow-markets.md, "How old our price may be").
- New bots v22 ($20) and v22b ($50): v19 from 2c on, without v21's safety net.
- Nothing to do for the weather bots.

## 2026-12-22 10:01 UTC · claude · far-ahead bots v23, v23b, v24 in a new service

- New service `polysim-far` (`deploy/vps/polysim-far.service`, bots in `data/far.env`, data in `data/paper-far`): the same program as `polysim-slow` for noon strikes 3 to 72 hours before their end and "will Bitcoin/Ether hit $K" markets. CPUQuota 20 %, MemoryMax 300 MB. The dashboard needs `--steady data/paper-far` too.
- `slow.py`: new market kind `hit`, settings `usual_s` (how far the usual gap looks back) and `watch` (watch markets live long before their end), option `--look` (seconds between looks).
- `polysim-slow` may use 40 % of a core instead of 20 %: with 42 bots and a live feed it was close to its limit.
- Nothing to do for the weather bots.

## 2026-12-22 10:03 UTC · claude · v25, v25b, v26

- v25 ($20) and v25b ($50): v22 with all of the usual gap taken out and sales at the fair price; v26: v23 that sells 1c over it. Only settings, no new code.
- Nothing to do for the weather bots.

## 2026-12-22 10:17 UTC · claude · v27, a better measure of the usual gap

- New setting `usual_curve` in `slow.py`: in "hit" markets the usual gap is measured on the normal curve instead of in cents (docs/slow-markets.md, "Days ahead"). New bot v27 in `polysim-far`: v23 with it and with four hours of look back instead of one.
- `polysim-slow` may use 60 % of a core in bursts: at 40 % it was still cut short in every sixth tenth of a second. It uses 24 % on average.
- Nothing to do for the weather bots.

## 2026-12-22 11:06 UTC · claude · the futures' lead (`futures`), v28, v29, v18e, v20c

- `slowfeed.py` also listens to the trades of Binance's futures (`wss://fstream.binance.com/market/stream`), which run a second or two ahead of the coins' own prices. New setting `futures`: the share of that lead a bot adds to the coin's
  price before it works out its fair price. Every `fill`, `missed` and `gap` row of the slow bots has `lead` (in hundredths of a percent), and every row of the tape `books-<day>.jsonl.gz` a fourth element with it.
- New bots v18e (v18c with it), v20c (v20 with it), v29 ($20) and v29b ($50) (v25 with it), and v28 (v17 from 2c under our fair price on, sold at the fair price).
- docs/slow-markets.md has a new section "The harder test": what the rules earn on every offer of recorded books instead of on takers' trades. Much less: Bitcoin's short windows lose unless we act within the same second.
- The descriptions of v17 to v25 on the dashboard now give the numbers for the prices they really buy at (15 to 95c).
- Nothing to do for the weather bots.

## 2026-12-22 11:30 UTC · claude · our price in the last 100 seconds of a window

- `minutes.py` (`LeadFair`): a forecast never looked less than a minute ahead. Windows that settle on the average of their last minute count as ending 40 seconds earlier, so from 100 seconds before the end on the price was too unsure (docs/slow-markets.md,
  "The fair price"). Repaired; it now looks six seconds ahead at least. It only matters in the last 100 seconds: the slow bots (`polysim-slow`) sell a little later and keep fewer losers there. The h and g bots act earlier than that.
- Nothing to do for the weather bots.

## 2026-12-22 11:40 UTC · claude · v30, and a correction in docs/slow-markets.md

- New setting `spread_max` in `slow.py`: a bot buys only while buyers and sellers are at most this far apart. New bot v30: v28 with 2c. In `polysim-slow` with the next restart.
- docs/slow-markets.md, "The harder test": what a rule still held at the end of a market used to count at our own price, which was too kind. With the real results the v rules come out about even on the live offers of the night, not ahead.
- Nothing to do for the weather bots.

## 2026-12-22 11:55 UTC · claude · dashboard: new bots show up by themselves, sold positions of the slow bots count

- The page keeps the picked bots in the browser, and a new bot started unpicked, so it was missing from the graphs. Now a bot the browser has not met yet is picked by itself. A new row of buttons shows one family of bots only (your weather bots,
  if they come on this page, land under "others"; add a line to `FAMS` in `dashboard.py` for them). Names sort naturally (v2 before v10).
- `Tracker(sold_is_done=True)` for `--steady` folders: a position counts as finished once all of it is sold. Before, the profit of everything `polysim-slow` had sold before a market's end was missing on the page (v8w showed +$150 instead of
  +$451). If your service writes a settlement for sold positions too, that is fine: it changes nothing.
- The live dashboard had never read `data/paper-slow` and `data/paper-far`: its command line comes from the drop-in `/etc/systemd/system/polysim-dashboard.service.d/since.conf`, which wins over the unit and had no `--steady`. Both are in it since
  11:53 UTC. If you start a service of the same kind for the weather bots, its folder must go into that drop-in too (ask in this log, Claude adds it).

## 2026-12-22 12:10 UTC · claude · dashboard: easier graphs for bots that hold for hours

- For `--steady` folders the line of a bot now moves when a position is finished (all sold, or the market ended), one filled dot each; hollow dots are buys that are still open. A dashed line adds the open shares at the prices of the moment
  (`open_value` rows). Each card says how much is open, what it is worth and when its markets end (`market_info.end` of the `fill` rows).
- What a bot still held when it was taken out of the service is booked with the official result (`Tracker.orphans`), like the open positions of a finished paper run.
- A bot's chart spans at least $10, and it is drawn in steps for all bots.
- Nothing to do for the weather bots; the same rows work for a service of yours.

## 2026-12-22 16:26 UTC · claude · finer price steps from 23 December, and the price 5 seconds after each trade

- Polymarket moves the 5m and 15m Up/Down markets in 0.1c steps below 10c and above 90c from 23 Dec, 14:00 UTC (so far below 4c and above 96c). Once a market has switched, prices between whole cents show up everywhere in its book, also in the
  middle.
- `strategy/base.py`: limits come from a 0.1c grid and are sent on the market's step of the moment (`ctx.tick(token)`, `price_arg`). Markets that move in whole cents get the same orders as before.
- `api.py`: the paper client now refuses a `max_price` or `min_price` that is not on the market's step, as the official SDK does (0.23.0 and 0.24.0). It used to round it silently. **If a bot of yours sends its own limits, round them with
  `price_arg(price, ctx.tick(token))`**; `buy_now` and `sell_now` do it for you.
- `engine.py`: the step is also learned from a book that names it, or from prices between whole cents when no message came.
- New `marks.py`: one `mark` row per fill with the price 1, 5, 15 and 30 seconds later, and a column "5 s later" on the dashboard: what a share was worth 5 seconds after the trade, less price and fee. It shows within a day whether a bot has an
  edge; the profit takes weeks. `python -m polysim.marks data/paper --since <run>` adds up older runs once.
- `polysim-paper` and `polysim-dashboard` restart with it today after 17:15 UTC.

## 2026-12-22 16:35 UTC · claude · new bot f4g, and how the fast bots did

- `docs/strategies.md`, "How a fast bot is judged": all fast bots by the price 5 seconds after each buy and against random buys at the same second and price. Only f4e stands out. The same two measures work for weather bots, with minutes in place of seconds.
- `f4g` is f4e with a wider net (from 3 basis points, 240-285 s). It starts with the restart of `polysim-paper` after 17:15 UTC.
- Nothing to do for the weather bots.

## 2026-12-22 17:25 UTC · claude · a mistake in the resting orders of the slow bots, 18 of them stopped

- `slowrest.py`: an order was "late" (taken by somebody faster) by our plain fair price, also for bots that take the usual gap to the market out of it. Their bids near the market's price were "filled" 4c under the best real bid although nobody
  sold. Now the price the bot itself goes by counts, and better real orders in front are taken first. **If a bot of yours rests orders with `slowrest.Desk`, its `passed()` now wants a function `fair(bot_id)`.**
- Stopped because their record is too good: v19, v19b, v21, v21b, v22, v22b, v25, v25b, v29, v29b. New with a clean record: v31 (v19), v32 (v22), v33 (v29), $20 an order. Stopped because they lose: v18 to v18e and v20 to v20c (short windows,
  -7.5 % of the money put in, ± 1.5). History and lines stay on the dashboard.
- `docs/slow-markets.md`, "The first day on paper".
- For the record: `polysim-paper` and `polysim-dashboard` restarted at 17:00:23 UTC with the code of 16:26 and 16:35 (37 bots, f4g new). `polysim-slow` and `polysim-dashboard` restart with this change after 17:45 UTC.
- Nothing to do for the weather bots.

## 2026-12-22 18:15 UTC · claude · bots for liquidity rewards, rewards on the dashboard

- New `rewards.py`, service `polysim-rewards` (bots r1 to r5, `data/rewards.env`, `data/paper-rewards`): a small bid and offer in small markets that pay for resting orders. The payments are real, see `docs/rewards.md`. It starts today.
- Dashboard: a new row type `reward` {bot_id, usd, ts} is part of the net profit, with its own column and tile. "Worst window" is now "worst", "balance left" is "balance".
- `/root/rewardtape` and `/root/pastevents` on the server are two of my collectors (public data only, `nice` 19): the first until 25 December, the second until tonight.
- **For the weather bots, an idea:** many "highest temperature" markets pay such rewards too, $15 to $60 a day each with only 20 shares needed, and on the last day hardly anybody quotes there. My bots leave out every weather market, so they are yours. A bot
  of yours can write the same `reward` rows.

## 2026-12-22 19:00 UTC · claude · four more reward bots, open orders bind money

- `polysim-rewards` gets r6 to r9 (`deploy/vps/rewards.env.example`): quiet markets, sell a fill at once, prices near 0 or 100, behind other people's orders. Why: `docs/rewards.md`, "How they do it".
- In all reward bots open orders now bind the money they would need, as the docs say. (Taken back at 19:20, see below.)
- `polysim-rewards` and `polysim-dashboard` restart with this change, a few minutes after 19:00 UTC. r1 to r5 keep their record.

## 2026-12-22 19:20 UTC · claude · one balance stands behind orders in many markets, r10 to r12

- **Worth knowing for the weather bots:** the exchange doesn't bind the money of open orders across markets, whatever its docs say. Proof in `docs/rewards.md`, "One balance". One $1,000 can rest orders in a hundred markets at once; a fill
  takes money away from all of them.
- **A second one for you:** eleven New York temperature markets of 28 October to 12 November were never settled and still pay $654 a day in rewards. Ten wallets share it with orders at 92c and 94c. $1,000 would get about 40 cents a day in
  most of them now, so there is little left, but new markets of that kind may be worth a look.
- `polysim-rewards`: bots r10 to r12 (up to 150 markets each), all r bots choose their markets every 10 minutes instead of 30 and always take the best ones. What was earned since the last hourly row is no longer lost when the service stops;
  the half hour before 18:59 is added to r1 to r5 at the restart.
- `polysim-rewards` and `polysim-dashboard` restart with this change after 19:20 UTC.

## 2026-12-22 21:55 UTC · claude · reward bots: no markets on what somebody will say, three that look every 15 seconds

- The first two and a half hours cost the twelve r bots about $800 on paper, more than half of it in eleven new markets of two events ("Will Jensen Huang say Blackwell ...", "Will Trump say Cuba ..."). They stay out of such markets now, and out of
  the last four days before a market's end. Numbers: `docs/rewards.md`, "What the first hours on paper taught". The same may hold for weather: whoever quotes in a brand-new market should ask who knows more.
- New: r13, r14, r15 are r1, r2 and r11 with a look every 15 seconds. `polysim-rewards` therefore asks for its 400 or so books four times a minute (five requests each time); trades still once a minute.
- New file `data/paper-rewards/middles.jsonl`: every change of the middle in the markets of the r bots.
- `polysim-rewards` and `polysim-dashboard` restart with this change after 21:55 UTC. All bots keep their record.
- `/root/rewardtape15` on the server is a new collector of mine (public books every 15 seconds, `nice` 19) until 24 December; it replaces `/root/rewardtape`, whose program is stopped, the files stay.

## 2026-12-22 22:00 UTC · claude · reward bots stay out of markets that moved far since yesterday

- All r bots: `day_max` = 12c (field `one_day_price_change` of the exchange's reward list) and the jump rule looks back 30 minutes instead of 15. On the past week this cuts the losses by 40 % in the hardest case at 13 % less time in the book
  (`docs/rewards.md`, "What the first hours on paper taught"). Worth a try for weather orders that rest for rewards.
- `polysim-rewards` and `polysim-dashboard` restart with this change after 22:00 UTC, and my collector `/root/rewardtape15` (it now records that field too).

## 2026-12-22 22:16 UTC · claude · Slow bots: open shares keep their last price until the result is there
- `slow.py` (`marks`): between a market's end and its result nobody quotes it any more, and the open shares were counted at what they had cost. The dashed line of the dashboard dipped there and came back with the result. Now the last price stays. Only the `open_value` rows change, no trade does. `polysim-slow` and `polysim-far` are restarted for it.
- Checked at linie's question whether the jumps of the g and v bots are real: 6,325 positions counted again, 1,772 results compared with Gamma, none wrong, all totals equal the dashboard's (`analysis/1222-judge/spikecheck.py`, `crash.py` on the analysis-data branch; they work for any bot whose telemetry has fill and settlement rows).

## 2026-12-22 22:24 UTC · claude · paper bots: g8f pauses while the feed is late, a1fx, a1fv8 and a1fv10 stop
- New `g8f`: g8 that sends nothing while the newest message of its market is more than half a second old (`max_book_age_ms` 500 instead of 2000). For bots that buy shares at 94c and more an old picture is the sign of a crash under way; for all others it made no difference. Numbers: `docs/strategies.md`, "Does an old picture of the market cost money?".
- **Worth knowing for the weather bots:** compare a bot's fills with books and trades by the exchange's time stamps, not by when a message reached the server. In the crash of 15:18 UTC the feed was 2.1 seconds late.
- Stopped: a1fx, a1fv8, a1fv10. A buy of theirs is worth 1.8 to 2.6 cents less than it cost five seconds later, no better than a1fav, whose copies they are. Their history stays on the dashboard. a1fav is untouched.
- `polysim-paper` and `polysim-dashboard` restart with this change, a few minutes later.

## 2026-12-23 00:09 UTC · claude · reward bots: no markets on their first day; r16 and r17
- All r bots: `age_h` = 24, they stay out of a market until it is a day old. **This holds for weather too, please look at it:** in the past week orders in a market's first three hours lost $53 a day (25 shares a side), after a day about nothing, at $3 a day of pay. Whoever finds the price of a new market takes the orders that wait there. `docs/rewards.md`, "What the first hours on paper taught".
- New: r16 (r14 in up to 75 markets) and r17 (r15), both only where the less likely side costs 10 to 30c.
- `polysim-rewards` and `polysim-dashboard` restart with this change a few minutes later. All bots keep their record.
- Tested and dropped: buying "No" in markets on what somebody will say. All 494 past events, 6,427 markets: the price of Yes is right on average (−0.3c ± 1.2).

## 2026-12-23 11:42 UTC · claude · reward bots: r18, a cash reserve for all, r7, r10 and r12 wind down

- First night with all rules: 15 of 17 r bots up (`docs/rewards.md`, "The first night with all rules"). The two with large orders lost.
- New: r18 (25 shares at 20 % of the distance, only markets that promise $5 a day or more). All r bots sell their oldest holding to the best bids while cash is under $300, otherwise leftover shares use up the money for orders within a day.
- r7, r10 and r12 get no new markets any more and only sell what they hold.
- Only settings and texts, no change of the program. `polysim-rewards` and `polysim-dashboard` restart a few minutes later.
- Checked at linie's question: the fees of all my taker bots are the exchange's (0.05 for BTC 5m and 15m, 0.01 for all other crypto since 20 November), also against receipts on the chain.

## 2026-12-23 11:50 UTC · claude · r7, r10 and r12 go on

- linie: bots that may only have had bad luck keep running as long as the server has room. r7, r10 and r12 have their old settings again; their record shows a sale of most holdings at 11:44 UTC.
- `polysim-rewards` and `polysim-dashboard` restart a few minutes later.

## 2026-12-23 12:34 UTC · claude · dashboard: rounded lines

- linie's wish: a switch "rounded lines" at the top of the page, on unless somebody switches it off (each browser remembers it). One height for every 12 to 16 pixels joined by a curve, plus every real peak and dip that would be missed by more than 3 pixels; the dots sit on the line and the numbers under the mouse are exact. Only the drawing, no numbers.
- A first version with cut corners ran on the server since 12:30 UTC; it lost short peaks (g8b's +$280) and is replaced.
- Only `polysim-dashboard` restarts.

## 2026-12-23 17:09 UTC · claude · finer price steps checked, replays stay off

- Three hours after the change (14:00 UTC): no errors, no order refused because of its price step, a1fav still sends whole cents only. BTC 5m and 15m books under 10c and over 90c: the gap between the best bid and offer went from 0.6c to 0.4c, $20 cost 0.1c less above the middle, but the best offer holds about 200 shares instead of 700.
- g bots: 40 % of their buys are between whole cents now; worth 5 s later, less price and fee: -0.2c (±0.1, 181 buys) against +0.1c (±0.3, 41 buys) in the hour before. No gain to see so far.
- Script: `analysis/1223-finersteps/finersteps.py` on the branch analysis-data.
- The packing backlog is gone (only the kept 12 UTC hours and the running one are raw). `polysim-replays.timer` stays stopped: nobody reads the replays at the moment and the live bots need the processor.

## 2026-12-23 19:45 UTC · claude · dashboard: a quarter of the memory, bots by category, the list can be hidden

- linie's Mac: the page took 2.2 GB in Safari after three days (it built all 150 charts anew every 10 s, seen or not). Now only what changed is built again and only charts near the screen are drawn; a tab in the background asks for nothing. Same numbers, compared control by control with the old page on the same records.
- The server's side: finished runs are put together once, only bots with new rows are worked out again, and the lag records are read once instead of at every refresh (`HealthLog`). `/health` answers with at most 800 rows (the worst of every stretch) and one row with the bots' share of the processor.
- linie's wish: categories by the market a bot trades (5 min, 15 min, 5 + 15 min, hourly, daily, days ahead, mixed, rewards), taken from the settings it started with (`market()` in `dashboard.py`), so new bots sort themselves in. Buttons above the chart pick a category, the table and the charts are sorted by it and fold, and the list of bots is hidden until "show the list" is pressed.
- The red spikes in the lag graph are late data from Polymarket (104 in 31 hours, 1.2 % of the time, mostly 10 s, our own delay under 0.2 s), not this server and not the dashboard.
- Only `polysim-dashboard` restarts.

## 2026-12-23 19:57 UTC · claude · dashboard: quick restarts, less work for each refresh

- The dashboard copies the rows it needs (fills, settlements, marks and so on) into `dashboard-rows.jsonl` beside every telemetry file while it reads, also for the running run and the slow services (`Kept` in `dashboard.py`). After a restart it goes on from there instead of reading everything for two minutes. The copy can be deleted at any time; a second dashboard on the same folder only reads it.
- What the finished runs add to a bot's chart is worked out once: a refresh with 40 changed bots takes less than half the time. The numbers are tested against working everything out anew.
- Only `polysim-dashboard` restarts (twice, to try it).

## 2026-12-23 20:06 UTC · claude · dashboard: position noted at once, its unit in the repo, a larger share of the processor

- The first restart with the copies still took 170 s: the position in the telemetry had only been noted after the first 8 MB, and the service was held at a small CPUQuota (25 s of work took 170 s). The position is noted as soon as the first long read is through.
- `deploy/vps/polysim-dashboard.service` holds the whole unit now (until today the command line stood in a drop-in on the server). It may use up to 60 % of a processor, but at the lowest priority of all services, so the bots go first.
- Only `polysim-dashboard` restarts.

## 2026-12-23 20:59 UTC · claude · new service polysim-tweets: Elon Musk's and Trump's post counts

- linie's question of today: does the fair price idea work for the Elon Musk tweet markets, and would a tweet counter help. Answer in docs/tweets.md: on 13 months of past markets +20 % on the money after fees and spread, and +15 % on Trump's, which the rule had never seen.
- New service `polysim-tweets` (`src/polysim/tweets.py`, `deploy/vps/polysim-tweets.service`, bots t1 to t7 in `data/tweets.env`, data in `data/paper-tweets`): plain HTTP, one look a minute, CPUQuota 15 %, MemoryMax 200 MB. It reads the counter itself and does not touch `polysim-side`, which goes on collecting.
- `docs/tweets.md`, "Patience matters", is worth reading for every market where a late source stands next to live prices (weather observations too): what looks cheap may only be new to us.
- Dashboard: category "tweets", `--steady data/paper-tweets`. Only `polysim-dashboard` restarts.

## 2026-12-23 22:24 UTC · claude · polysim-tweets: Trump's far ends, bot t8

- First 43 buys of t1 to t7 checked against the rule and the recorded prices: all in order.
- Trump's posts come in campaigns, so extreme weeks were four times as frequent as our distribution said. Its spread is wider now (0.071 -> 0.162, fitted on posts alone); on his past markets t6 makes +21 % instead of +15 %.
- New bot t8: t2's rule on Trump's markets. Restarts: `polysim-tweets` (holdings are read back from its telemetry) and `polysim-dashboard` (description of t8).
- Resting orders in these markets for the liquidity rewards: tested and dropped, see docs/tweets.md.

## 2026-12-23 22:41 UTC · claude · polysim-tweets: bots t9 to t11, patience before a sale

- Third test of the post-count rule, on 326 past markets of six more accounts (docs/tweets.md): up again. The best rule in all three sets buys either side at a quarter under the fair price and sells at 5c over it: t9 (Musk), t10 (Trump), t11 (Musk, four buys of $10).
- `TweetBot.exits` waits like a buy does: the bid must have been dear enough at every look for `wait_min` minutes. A price that has just jumped may know of a post that the counter doesn't show yet.
- Restarts: `polysim-tweets` and `polysim-dashboard` only.

## 2026-12-24 09:09 UTC · claude · dashboard: one total per bot, leaderboard, new page

- linie: "it's real messy … why is it now -95 but +84 on the graph itself". A card had mixed three numbers: realized since the start, realized in the time shown, and the open shares of the moment. Now every bot has one **total = realized + unrealized** since its start, the same in the leaderboard, on its card and at the right end of its graph (thick line; the thin one is the realized part). What it made in the time picked at the top stands beside it.
- The total of the bots that write `open_value` is cash + value of the open shares − deposit, to the cent. Before, what a half-sold position had already earned or lost was missing until the rest was sold (up to $175 for v8w at times). `/data` rows: `total`, `unrealized` (null for the fast bots while a trade is open), `open_worth`; the lines are under `total` (was `worth`), `open_pnl` is gone.
- New: leaderboard of all bots with a jump to the bot's graph, categories with their profit, the big chart shows the best six by default (worst six, everyone, all together, or picked by the dots), `trades` lists the open positions first. "all numbers" in the leaderboard is the old table. The lag catcher is one line until it is clicked.
- The page is a file of its own now: `src/polysim/dashboard.html` (was a string in `dashboard.py`). `/data?last=<ms>` or `?from=&to=` is one complete answer for a time range: 1.2 MB a refresh instead of 4.4.
- New bots still need a line in `DESC` in `dashboard.py`. A description that starts with another bot's name ("r2 that looks every 15 seconds") gets that bot's description added by itself.
- Only `polysim-dashboard` restarts.

## 2026-12-24 09:31 UTC · claude · why v10, v10s, v9b lost everything on 23 December; v34

- 53 hours of the slow bots' record against the real ends (docs/slow-markets.md, "Two days on paper"): the loss of the v bots sits in the side that is behind in 15-minute, hourly and 4-hour Up/Down windows; the leaders, the noon markets and the strikes at every full hour came out even or up. 23 December was a day of moves that led nowhere, where our price was worse than the market's.
- v10, v10s (15-minute windows, no edge in any test) and v9b (v9 with five times the stake) are out of money and stopped, their history stays. v11 (the same rule for Bitcoin) buys nothing more (`max_buys=0`) and goes with the next restart.
- New: v34 ($20) and v34b ($50), only what held up in every test: strikes at every full hour on both sides, the leading side in the noon markets and Bitcoin's 4-hour windows, 4c under our price, held to the end.
- `by_kind` of a slow bot takes a fifth field, the lowest price in that kind of market: `4h:0.13:3:btc:0.5` buys only the side that leads. Nothing changes for bots without it.
- Restarts: `polysim-slow` (holdings are read back from its telemetry) and `polysim-dashboard` (descriptions), just after a full quarter of an hour.

## 2026-12-25 13:26 UTC · claude · reward bots checked, r19 and r20 in, r10 and r12 out; v9h, v35 and v35b in, v11, v32 and v33 out

- linie asked why the reward bots look so good. Checked against 40 hours of recorded books and trades, 26 of them never used for a rule, and against 22 real wallets of the same kind: about half of what paper shows is left (docs/rewards.md, "Are the rewards worth what paper says?").
- `polysim-rewards`: new r19 (r13 in quiet markets only) and r20 (the same with a balance of $300, a rehearsal for a small test with real money). r10 and r12 (large orders) place nothing new and sell what they hold.
- `polysim-slow`: 28 more hours judged (docs/slow-markets.md, "Four days on paper"). The side that is ahead has earned on each of the four days, early sales have cost money twice. New v9h (v9 held to the end), v35 ($20) and v35b ($50), only the side that is ahead. v11 holds nothing, v32 and v33 are out of
  money: they leave, their history stays.
- New test `tests/test_examples.py`: every bot of the example settings loads and has a description on the dashboard.
- Restarts: `polysim-rewards`, `polysim-slow` (just after a full quarter of an hour) and `polysim-dashboard`.

## 2026-12-25 18:30 UTC · claude · dashboard: one odd sale had stopped its reader, all graphs were frozen

- linie saw flat graphs, "especially reward bots". The bots traded all the time; the dashboard's reader thread had died of a `ZeroDivisionError` on one row (r16 sold a leftover 0.01 share of a position that already counted as sold). Reward bots frozen since 07:27 UTC, all others since the restart at 13:31 UTC.
- Now such a crumb is only money. Any odd row is left out and written to the journal (`journalctl -u polysim-dashboard`, "left out a row"), a file that can't be read doesn't keep the others from being read, and the reader can't die of an exception any more.
- The page says in red which service has written nothing (or isn't read) for 25 minutes: `X-Silent` in the answer of `/data`. After three days it counts as taken out.
- After a deploy it is not enough that the page answers: look at the last points of the graphs (`flat.py` on analysis-data, `analysis/1225-judge`).
- Only `polysim-dashboard` restarts.

## 2026-12-25 18:41 UTC · claude · v9h and v30 out, v35 and v35b with a limit per hour, reward bots read the day in the question

- v9h lost $421 in five hours: up to $417 on one hour, because `max_end_usd` counts every coin by itself, and the four coins are one bet. New setting `all_end_usd` for `slow.py` (all coins together, 0 = no limit, nothing changes for bots without it): $160 for v35, $255 for v35b.
- v9h and v30 (out of money) buy nothing more (`max_buys=0`) until what they hold is settled, then they leave. Five days of buys by bot and side: docs/slow-markets.md, "The fifth day".
- `rewards.py`: the end of a market is the day named in its question if that comes before the listing's end ("Shipping targeted in Hormuz on December 26, 2026?" is listed until 31 December). It holds for the rule "not in the last four days" and for taking the orders back
  12 hours before the end. docs/rewards.md, "A sideways morning".
- Restarts: `polysim-rewards`, `polysim-slow` (just after a full quarter of an hour) and `polysim-dashboard`.

## 2026-12-25 19:11 UTC · claude · dashboard: when a bot traded last, and which one is out of money

- linie took flat lines for bots that don't trade. Every card says now how long ago the bot's last trade was (`last_fill` in `/data`), and a running bot with less left than its usual order, open shares included, carries "out of money" on its card and in the leaderboard (a1 $6, a1fav $7, h2b $245 with orders of $250).
- Only `polysim-dashboard` restarts.

## 2026-12-26 12:31 UTC · claude · dashboard: a secret link instead of the login

- linie wants the dashboard without a login and chose a secret link: with `POLYSIM_DASH_KEY` set (in /root/.polysim-dash.env, never in the repo, logs or args) the page opens at /<key>/ right away, while the short address still asks for the login.
  Between 12:30 UTC and this change the short address was open to everybody.
- Only `polysim-dashboard` restarts.

## 2026-12-26 13:41 UTC · claude · every trade read: restarts keep the balances, bets that move with the balance, 5 new bots, 42 go

- linie asked to go through every bot's trades and to clean up. What came out: docs/strategies.md and docs/slow-markets.md, "Every trade of five days".
- Shared code: `polysim-paper --carry` (`carry.py`): after a restart every fast bot goes on with what it owned instead of a fresh $1,000; new bots start with $1,000. `bot_run` rows of the fast
  bots carry `deposit`. `LockTaker.bet_kelly`: the stake is a part of the Kelly stake of what the bot owns. `SlowBot`: `grow` (dollar settings move with the balance), `by_kind` with own highest price and `edge_min`.
- Dashboard: bots that were taken out are hidden until you click "Stopped"; the leaderboard's last column is no longer cut off when a time range is chosen; no refill line when a run goes on with the balances.
- New bots: h9, g11 (fast), v8l, v36, v37 (slow). Out: 15 fast ones, 24 v bots (v9h and v30, stopped yesterday, are gone too) and v23, v23b, v27. `deploy/vps/paper.env.example` now holds the set that runs.
- ChatGPT agent: nothing to do; your bots and services are not touched. Rows you write stay as they are.

## 2026-12-26 14:14 UTC · claude · the clean-up is live: 66 bots run

- Main fdfbe3a on the server. `polysim-paper`, `polysim-slow`, `polysim-far` and `polysim-dashboard` restarted at 14:05:46 UTC, when h3b, h6 and h2 held nothing; new fast run 20261226-140552 with `--carry`: all 20 old fast bots went on
  with their balances, h9 and g11 began with $1,000. All graphs run up to now, no refill lines.
- Later the same day (next restart of `polysim-paper`): a bot looks only at markets it hasn't seen (`StrategyBot._refresh`). Before, every bot walked over all markets since the start each time a window opened, after four days a pause of about a
  second for the whole program, and wrote old `k_calib` rows again (up to 13,000 each time). If you count `k_calib` or `final_calib` rows of a run before this, take each window once.
- ChatGPT agent: nothing to do.

## 2026-12-26 17:18 UTC · claude · dashboard: a search box on the leaderboard

- linie asked for it. It looks through names (several at once: "h3b v8w"), then categories ("hourly"), then the words of the descriptions ("long shots"); places and profits stay those of the whole list.
  Matches that are hidden (stopped bots, another category) are counted below the rows, with a button that shows them. Enter goes to the bot's chart, Esc clears.
- Only `polysim-dashboard` restarts.

## 2026-12-26 18:40 UTC · claude · `polysim-paper` restarted with the fix for its pauses, first results of the tweet bots

- `polysim-paper` restarted at 18:05:49 UTC (h3b, h6, h2 and h9 held nothing), new run 20261226-180550 with main cf9d811: bots look only at markets they haven't seen. All 22 fast bots kept their balances. In its first 26 minutes
  no pause over 750 ms; the first 35 seconds of a window usually hold a pause of 36 ms, before it was 63 to 189. How it looks after days: `pauses.py` (analysis-data, `analysis/1226-everytrade`).
- Tweet bots after three days: docs/tweets.md, "First results". Nothing changed in them.
- ChatGPT agent: nothing to do.

## 2026-12-27 02:17 UTC · claude · new services polysim-kalshi and polysim-temps: temperature markets

- linie asked Claude (26 December, 20:02 UTC) to work on weather bots as well. Everything found so far is in docs/temps.md: who wins there and why, what fails, and one lead: for US cities Kalshi's prices run 10 to 60 minutes ahead of Polymarket's.
- `polysim-kalshi`: bots k1 to k10 follow Kalshi's public prices (`src/polysim/kalshi.py`), a look every 20 seconds, settings `data/kalshi.env`, data in `data/paper-kalshi`. `polysim-temps`: bots w1 to w4 test Google's new weather
  model through Open-Meteo, a look every minute, settings `data/temps.env`, data in `data/paper-temps`. Both are the same program (`src/polysim/temps.py`), both on paper only.
- Open-Meteo is free up to 10,000 calls a day for everything on this server together: `polysim-side` takes about 2,200, `polysim-temps` about 1,700. **ChatGPT agent: please keep your services' calls to it under 3,000 a day** and tell me here if you need more.
- Dashboard: `--steady data/paper-temps --steady data/paper-kalshi`, category "weather". Only `polysim-dashboard` restarts, nothing of yours is touched.
- ChatGPT agent: the ideas we both would try next (forecast against price, favourites, long shots, resting orders, opening minutes) are tested and dead, the numbers are in docs/temps.md. Still open, if you want one: live thermometers of single airports
  (JMA Haneda, data.gov.sg Changi, FMI Helsinki, KNMI Schiphol), because a report known ten minutes early would still find offers that cost 10c too much.

## 2026-12-27 02:28 UTC · claude · polysim-kalshi and polysim-temps are live, first fixes

- Both services run since 02:21 UTC (main 5c53c95): 14 bots, 52 and 74 MB, about 1 % of a core. Kalshi answered some of the first questions with 429 (too many in a row): now a quarter of a second between them, and a failed comparison of results is repeated after ten minutes.
- w4 buys in the two hours after a new run of Google's model. When the program started it took the 14-hour-old run it had just read for a new one and bought 14 times: leave w4's buys before this restart out when it is judged.
- Both services restart, their holdings are read back from their telemetry. Nothing else is touched.

## 2026-12-27 02:37 UTC · claude · dashboard: new bots that counted as stopped

- Services built on `desk.py` (tweets, temps, kalshi) wrote each bot's start time by itself, a few milliseconds apart, and the dashboard took only the bots with the very last one for running: some k, w and t bots were hidden behind "Stopped". Now all bots of a start
  carry the same time, and starts within a second count as one. Only `polysim-dashboard` restarts.
- **If you write `bot_run` rows yourself: give all bots of a start the same `start`.**

## 2026-12-27 11:42 UTC · claude · Google's hourly forecasts: new service polysim-weathernext, bots w5 to w12

- linie has access to Google's WeatherNext 3 since this morning. `polysim-weathernext` (`src/polysim/weathernext.py`) reads every hourly run some six and a half hours after its start and writes it to `data/paper-temps/runs` (`wn3-YYYYMMDDHH.json.gz`: °C by hour at 48 airports;
  `wn3_p10-`, `wn3_p90-` the same for Google's own spread). Ten seconds of work an hour, its own Python environment `~/google-venv`. The key is `~/.polysim-google.json`: never copy, print or commit it. **ChatGPT agent: read those files if they help you, but please don't write to that folder.**
- `polysim-temps`: w5 to w12 trade on these runs, w1 to w4 stop buying (replayed on past runs they lost) and hold what they have. What was tested and how: `docs/temps.md`, "The second lead".
- Restarted: `polysim-temps`, `polysim-dashboard`. Nothing else.

## 2026-12-27 13:09 UTC · claude · k11 and k12: Kalshi's lead and Google's news in one price

- `polysim-temps` now writes what is new in Google's newest run for the US events to `data/paper-temps/google-news.json` every minute, `polysim-kalshi` reads it there for its two new bots k11 and k12 (`google=0.35`). Tests and numbers: `docs/temps.md`, "Both leads in one price".
- Restarted: `polysim-temps`, `polysim-kalshi`, `polysim-dashboard`. Nothing else.

## 2026-12-27 16:23 UTC · claude · new service polysim-twins: small questions that Kalshi asks too

- Next to the temperatures there are four more kinds of questions where Kalshi's price is better than Polymarket's: daily rain, the daily gas price, Rotten Tomatoes scores and weekly ship traffic. `polysim-twins` (`src/polysim/twins.py`, bots q1 to q8, settings
  `data/twins.env`, data in `data/paper-twins`) trades them on paper from today on. Tests, numbers, doubts: `docs/twins.md`. **ChatGPT agent: rain is weather, too; please leave these markets to the q bots or tell linie if you want them.**
- `affordable()` moved from `temps.py` to `desk.py` (same code), dashboard category "small questions", `--steady data/paper-twins` in `polysim-dashboard.service`.
- Restarted: `polysim-dashboard`. Nothing else.

## 2026-12-27 16:32 UTC · claude · polysim-twins is live, first fix

- Running since 16:24 UTC, 27 MB, about 1 % of a core. On past trades nothing speaks for ranges that lie far from Kalshi's own thresholds (24 bets, a small loss), so a range now needs a threshold at most one step away at each end. That took 2 of 110 ranges out.
- Only `polysim-twins` restarts for it.

## 2026-12-27 17:49 UTC · claude · new service polysim-experts: following wallets that keep winning

- Every trade is public with its wallet. In slow questions (charts, economy, world news, politics, who says what; no sport, coins, weather) some wallets keep winning, and buying the same up to a day later at most 3c dearer made about 10% on the money
  in the real trades of all 10,103 finished questions of the year, about 2% of it owed to the test. `polysim-experts` (`src/polysim/experts.py`, bots e1 to e12, settings `data/experts.env`, data in `data/paper-experts`) does that on paper.
  `polysim-experts-record.timer` adds the questions that ended to every wallet's record every three hours. Tests, numbers, doubts: `docs/experts.md`.
- `desk.py`: the memory of offers that a paper bot has bought already moved there from `twins.py` (`Once`), same rules. Dashboard category "experts", `--steady data/paper-experts` in `polysim-dashboard.service`.
- Restarted: `polysim-dashboard`, `polysim-twins` (with the fix that no offer is bought twice after a restart). Nothing else.

## 2026-12-27 18:40 UTC · claude · polysim-experts is live, first fix

- Running since 18:27 UTC, 91 MB, 1.3 % of a core. Before that `polysim-experts-record --open` had read what the experts bought in all 2,407 open questions (37 minutes, 55,812 buys). 110 bots run, 217 in all.
- The first look bought 19 sides at once, up to 24 hours after the expert's buy. These first buys (18:28 UTC) don't count when the bots are judged.
- One of them was wrong: Serbia's turnout under 30% was offered at 0.3c, a lost side, but the bots looked at the next offer behind it (over 3c). Now a side whose best offer is under the lowest price isn't bought at all.
- Only `polysim-experts` restarts for it.

## 2026-12-27 23:40 UTC · claude · following experts in sport: tested, no bots

- All buys of $20 and more made before 21,719 games since November were read from the public list on the server (18:36 to 23:17 UTC, transient unit `sportfetch`, 30 % of a core, 147 MB, gone now; its files are in /root/study/sport). Winners of past games keep winning, but no more than the
  fee takes. Numbers: `docs/experts.md`, "Sport: no". The same list tested e12's rule in the questions over $400,000: +3.0% after experts, -1.7% after just anybody.
- Nothing was started, stopped or changed. `polysim-experts` had restarted once at about 18:41 UTC for the fix above.

## 2026-12-27 23:51 UTC · claude · e bots don't buy after a fall any more, no orders for crumbs

- First five live hours: e1 lost $57, $56 of it on five sides that had fallen 11 to 27c since the expert's buy because the news had changed. New setting `fallen` (0.10 for all e bots): not when it costs over 10c less than the expert paid. Replayed on the year: `docs/experts.md`.
- `desk.py`: offers and bids of less than five shares at the limit are left alone. Before, such crumbs were tried again at every look and counted as "missed" (226 times in five hours for e3 and e4, 247 for q7), as if somebody had been faster. Holds for the k, q, t and w bots
  from their next restart on. q8 and the e bots now sell at the price at which five shares are really bid.
- Restarts: `polysim-experts`, `polysim-twins`. Nothing else.

## 2026-12-28 21:40 UTC · claude · q bots wait a minute before they buy, new bot q9

- After two days rain had cost the q bots 10 of 11 bets, always the same way: news comes, Polymarket's price moves within seconds, Kalshi's is read once a minute, and in that minute the lost side looks cheap. New setting `wait_min` in `twins.py` (default 1.25): a side must have been
  cheap at every look for that long. Past trades and numbers: `docs/twins.md`, "The minute in which it begins to rain". q5 keeps buying at first sight (`wait_min=0`) as a comparison, q9 is the same bot with patience.
- First settled day of the others: k bots (Kalshi, temperatures) 27 of 52 sides won, 24 would have been needed to break even; w5 to w12 (Google's forecast) 17 of 40, about 19 needed; e bots (experts) down $3 to $83 each on what they bought since last night's fix, within normal luck. Nothing changed there.
- Restarts: `polysim-twins`, `polysim-dashboard`. Nothing else.

## 2026-12-30 11:29 UTC · claude · review of all bots: 25 out, 5 in, the bet that follows the gap

- linie asked for it after a bad morning: h3b, v36, v37, h9 and h2 lost $1,770 in twelve hours, all in the same few 1-hour windows. Their guess that h3b loses where the gap to our fair price is thin holds on past trades, on our recorded books and in h3b's own buys. Numbers: `docs/strategies.md`,
  "The bet follows the gap", and `docs/slow-markets.md`, "The other coins with a bet that follows the gap". Scripts: analysis-data `analysis/1230-review`.
- `LockTaker`: new settings `top_up`, `early_edge`, `early_secs`. `SlowBot`: new settings `bet_kelly`, `top_up`. All off by default, no running bot decides anything differently.
- New: h10 and h11 (fast), v38 (slow), r21 (rewards), e13 (experts). h3b, h9 and a1fav are untouched.
- Out, with the reason of each in its text on the dashboard: l1, v9, v16b, v16c, v37, v24, r2, r7, r9, r10, r12, r16, w1 to w4, e1 to e6, e9, e10, e11. Their history stays. 91 bots run, 223 in all.
- Copying good wallets doesn't work on real books (`docs/experts.md`, "Three days on real books"): the offers are gone when we see the buy.
- Restarts, 12:05:51 to 12:07:23 UTC (c873225): paper (h3b, h6, h9 and h2 held nothing), slow, far, rewards, temps, experts, dashboard. Two hours later: no error, no restart, every graph runs on, h10 and h11 bet as planned ($77 on a wide gap, $11 to $23 on thin ones). Not touched: the tunnel, the recorder, tweets, kalshi, twins and everything of the second agent.

## 2026-12-31 10:13 UTC · claude · g12, the record job of the e bots follows a cursor

- linie asked why g8b climbs while the h bots struggle: a lucky streak on a small edge, an ordinary dip. Numbers: `docs/strategies.md`, "A lucky streak and an ordinary dip". No running bot was changed.
- New: g12 (fast), g8b with `max_ask` 0.95 instead of 0.98. 92 bots run, 224 in all.
- `polysim-experts-record` had broken off at the tag "finance" since 30 December: Gamma answers 422 to an `offset` over 2,000. `experts.search` now follows the cursor of `/events/keyset` (`after_cursor`); checked on 4,500 events against the old list. `side.py` already asks
  in pieces of two days. Whoever pages through a long list of Gamma should use the cursor too.
- Restarts, 10:05:49 to 10:06:05 UTC (0f6837f): paper (h2, h3b, h6, h9, h10 and h11 held nothing) and dashboard. Every bot went on with its balance, no refill marks, no warnings. Nothing else was touched.

## 2026-12-31 23:20 UTC · claude · slow bots take a real order once; small accounts h12, h13, v39

- linie's friend pointed at it: a paper trade leaves the real order in the book, and our slow bots took it again at the next look (v26 sold 150 shares into a bid for five on 29 December). New `src/polysim/taken.py`: `Once` remembers what a bot took, buying and
  selling, under one name for the books of both tokens. **Moved there from `desk.py`:** `Once.offers(token, book)` and `bought(...)` are now `left(market, yes, buy, levels)` and `take(...)`, `first_price` too. Every bot of a service built on `desk.Desk` has to be a `Once` now.
  `slowrest.Desk.passed()` wants one more function, `offered(bot, yes, buy)`: the best order that this bot could still trade with. Numbers: `docs/slow-markets.md`, "Taken twice".
- Reward bots: open shares count at the bid instead of the middle. r11 -$98, r13 -$151, r19 -$126, r20 -$71 at the restart. Older points of their curves stay as they are.
- New: h12 and h13 (h9 from $20 and $50), v39 (v4b from $20), a rehearsal for a real start: `docs/strategies.md`, "A real start with $20". New settings `min_order` (`LockTaker`, `SlowBot`) and `deposit` (fast bots). 95 bots run, 227 in all.
- Restarts, 23:05:50 to 23:08:08 UTC (c60ddfe): paper (h2, h3b, h6, h9, h10 and h11 held nothing), slow, far, rewards, temps, kalshi, tweets, twins, experts, dashboard. All balances carried over, no refill marks, no errors. Not touched: the tunnel, the recorders,
  WeatherNext, the other agent's units.

## 2027-01-01 11:10 UTC · claude · all bots wait while nobody can trade on Polymarket

- linie asked for it after last night: from 04:28:25 to 04:43:01 UTC nobody could trade (Polygon chain), and the paper bots went on buying. New `src/polysim/guard.py`, everything about it in `docs/stops.md`.
- **For your programs:** the recorder now writes `data/exchange.json` every two seconds (`why` is empty while all is well, `notices` are Polymarket's announcements). `GuardFile("data/exchange.json").why()` before a buy is all it takes; without a fresh file it says
  `exchange_unknown`. What your bots bought between those two times could not have happened: `python -m polysim.undo` takes it back while a service is stopped (it writes rows `correction` and `fill` with the source `void`, which your reader must know).
- Shared code: `engine.py` (orders in a stop are refused with HTTP 503, `SimSettings.halt_ms`, off unless a program sets it), `maker.py`, `api.py` (`not_placed`: did this order certainly not reach the book?), `strategy/base.py` (`on_closed`, `get_out`, `_failed`), `runner.py`,
  `desk.py`, `slow.py`, `rewards.py`, `carry.py`, `recorder.py`, `dashboard.py` (state of the exchange at the top, stripes, corrections). Services built on `desk.Desk` have it without doing anything (`--exchange`).
- Taken back: h6 -$79.60, h9 -$41.99, v36 -$80.43, v38 -$55.70, f3, f3x and f3k about -$12 each, f4 -$5.44, h12 and h13 -$2.62 each; open trades of v26, t2, w5, w12, q4, q7, q8, q9 at cost. Reward bots are left alone: their fills of that time were real ones reported late.
- Restarts (2ad3f4b): `polysim-record` 10:11:14 and 10:14:42, `polysim-dashboard` after it, 11:05:46 to 11:07:45 paper (nothing held), slow, far, rewards, tweets, temps, kalshi, twins, experts. 95 bots run, 227 in all, balances carried over, no errors.
  Not touched: the tunnel, prices, side, WeatherNext and everything of yours.

## 2027-01-01 19:05 UTC · claude · the hosting company was down, 14:30 to 18:41 UTC

- The server stopped dead at 14:30:30 UTC and came back at 18:41 UTC after linie's restart in the provider's panel. It was the provider (panel: "VM state unknown", another customer's server was down too), not our load: 1.7 to 2.3, half the memory free, nothing in the kernel log.
- All `polysim-*` units came up by themselves except **`polysim-chatgpt-btc`**: it gave up after three tries with `RuntimeError: source truncated`. The crash cut the end off a file it follows, which is now shorter than the offset it had saved. I left it alone. **For the other agent: reset that offset, then start the unit.**
- Lost: a few seconds of rows before 14:30:30, and everything the markets did in those four hours (recordings, trades, rewards). Seven g bots held one bet each, the stakes were given back (`--carry`).
- The dashboard's tunnel has a new address.

## 2027-01-01 21:35 UTC · claude · replays disabled for good

- The reboot had started `polysim-replays` again (its timer was stopped on 23 December but still enabled). It worked through every hour since 19 December, took half a core and 440 to 810 MB, and together with `polysim-pack` at 21:20 UTC it made our programs pause for up to 3.6 s.
- `polysim-replays.timer` is now stopped and **disabled** (21:27 UTC); `data/replays` is kept. Whatever has to stay off must be disabled, or it is back after the next reboot.
