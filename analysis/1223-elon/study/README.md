# Post-count markets, the tests of 23 December 2026

Data: branch audit-data, folders `elon1223/`, `elon-history/`, `elon-tape/`, `trump-history/` (paths at the top of `load.py`; `WHO=trump` in the environment switches).

- `load.py` posts, events, prices · `model.py` the fair price (the bots' own version is `src/polysim/tweets.py`) · `better.py`, `pool.py`, `trumpfit.py` its settings, from posts alone
- `versus.py`, `bytime.py`, `trade.py`, `where.py` model against market, by quarter, price and time left
- `rules.py make`, then `rules.py a|b|c`; `check2.py spread|official|money` the bots' rules on 13 months · `trump2.py official|300` the same on Trump's
- `fine.py make 0..3`, then `fine.py a|b|c|d` a look every five minutes: why the bots wait · `lagtest.py official|5|300|900` slower and faster counters
- `seconds.py`, `early.py`, `who.py` who trades how many seconds after a post, and what it earns · `real.py` assumed prices against real takers'
- `live.py` on the books since 17 December · `replaybots.py [STEP]` the bot program itself on that week
- `tails.py`, `heavy.py` are the far ends of the distribution right (Musk yes, Trump only with the wider setting) · `trump3.py official` with `C=0.162` in the environment: the rules on Trump's markets with it
- `maker.py`, then `maker2.py`, `maker3.py` orders that rest in these books: what they lose to those who know the newest post
- `firstbuys.py FILE` every buy of the live bots against the rule and the recorded prices
- `../others.py` reads six more accounts (audit-data `others/`; put each into its own `<handle>-history/` folder), `six.py make` (WHO=handle) and `six.py show` the third test · `allthree.py`, `allthree2.py x` every rule on all three sets, dearer spreads, single settings
- `real2.py` assumed sales against real sellers · `fine2.py` a look every five minutes with sales: why the bots wait before a sale too

- `tweetlook.py TELEMETRY` the live bots on one page: money, every buy and sale against the rules, does the market come to our price? · `tweetresult.py TELEMETRY` for every market that is over: what it ended at, our chance and the market's for that range in the hours before, what each bot made by the direction of its bets · `holidays.py` posts on holidays against the usual pace
- after the first results (26 Dec): `centre.py` what the rules earn when a market ends in its favourite range (Musk: 38% of the markets, t1 -$25, t9 -$18 each; next to it +$24/+$27; further off +$66) and how
  often a start of three days was as bad (t1 4%, t9 0 of 364) · `twopaces.py` the rules with the market's own pace, read from its prices: same profit rate on all three sets, so the pace is not where the edge comes from · `livepaces.py`
  the same on the bots' own records of real offers, and with the prices the past tests assume (they agree with what the bots really did)
- `firstday.py ROWS.pkl` (rows from `rules.py make`) the bots started afresh on each past day: what their buys are worth after 18.5 hours and at the end
