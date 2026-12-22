"""The reward bots themselves (polysim.rewards) on the tape of rewardtape.py: what would each setting have earned?  PYTHONPATH=<repo>/src rewardreplay.py DIR OUT bot.key=value ...

The tape holds the books of the 180 to 270 markets that looked best or were drawn at random, not all of them. Trading is counted at the middle of the book at the end (and at the price somebody would really pay: `out`)."""
import bisect
import collections
import gzip
import json
import shutil
import sys
from pathlib import Path

import pandas as pd

from polysim.rewards import RewardBot, RewardPaper

D, OUT = Path(sys.argv[1]), Path(sys.argv[2])


def rows(pattern):
    for f in sorted(D.glob(pattern)):
        with gzip.open(f, "rt") as fh:
            try:
                for line in fh:
                    try:
                        yield json.loads(line)
                    except ValueError:
                        pass
            except EOFError:  # still being written
                pass


class Tape:
    def __init__(self):
        self.t, self.terms, self.lists = 0.0, collections.defaultdict(list), []
        for r in rows("terms*.jsonl.gz"):
            self.terms[r["at"]].append(r)
        self.lists = sorted(self.terms)
        token = {r["c"]: r["token"] for x in self.terms.values() for r in x}
        self.books, self.marks, self.trades = collections.defaultdict(list), [], collections.defaultdict(list)
        for r in rows("books-*.jsonl.gz"):
            if "n" in r:
                self.marks.append(r["t"])
            else:
                self.books[token[r["c"]]].append((r["t"], r["b"], r["a"]))
        for r in rows("trades-*.jsonl.gz"):
            self.trades[r["c"]].append(r["x"])
        for x in self.trades.values():
            x.sort()
        self.n = 0

    def get(self, url, body=None, timeout=0):
        if url.endswith("/books"):
            out = []
            for b in body:
                x = self.books.get(b["token_id"])
                i = bisect.bisect_right(x, self.t, key=lambda r: r[0]) - 1 if x else -1
                if i >= 0:
                    level = lambda side: [{"price": p, "size": s} for p, s in side]
                    out.append({"asset_id": b["token_id"], "bids": level(x[i][1]), "asks": level(x[i][2])})
            return out
        if "/rewards/markets/multi" in url:
            at = self.lists[max(0, bisect.bisect_right(self.lists, self.t) - 1)]
            return {"data": [{"condition_id": r["c"], "question": r["q"], "market_slug": r["slug"], "event_slug": r["event"], "end_date": r["end"], "rewards_config": [{"rate_per_day": r["rate"]}],
                              "rewards_max_spread": r["v"], "rewards_min_size": r["min"], "volume_24hr": r["vol"], "tokens": [{"token_id": r["token"]}, {"token_id": r["token"] + "-N"}]} for r in self.terms[at]], "next_cursor": "LTE="}
        out = []
        for c in url.split("condition=")[1].split("&")[0].split("%2C"):
            x = self.trades.get(c, [])
            for k in range(bisect.bisect_right(x, [self.t - 200]), bisect.bisect_right(x, [self.t + 1])):
                at, first, buy, price, size = x[k]
                out.append({"condition_id": c, "timestamp": at, "transaction_hash": k, "token_id": c, "outcome_index": 1 - first, "side": "BUY" if buy else "SELL", "price": price, "size": size})
        return {"data": sorted(out, key=lambda r: -r["timestamp"])[:5000], "pagination": {"has_more": False}}


tape = Tape()
kw = collections.defaultdict(dict)
for s in sys.argv[3:]:
    head, _, v = s.partition("=")
    b, _, k = head.partition(".")
    kw[b] |= {k: v} if k else {}
shutil.rmtree(OUT, ignore_errors=True)
tape.t = tape.marks[0]
paper = RewardPaper(OUT, [RewardBot.make(b, **k) for b, k in kw.items()], get=tape.get, results=lambda due: {}, clock=lambda: tape.t, sleep=lambda s: None)
for t in tape.marks:
    tape.t = t
    paper.look()
hours = (tape.marks[-1] - tape.marks[0]) / 3600
print(f"{len({r['c'] for x in tape.terms.values() for r in x})} markets, {len(tape.marks)} rounds, {hours:.1f} hours, {sum(map(len, tape.trades.values()))} trades")
fills = collections.defaultdict(list)
for r in map(json.loads, open(OUT / "telemetry.jsonl")):
    if r["type"] == "fill":
        fills[r["bot_id"]].append(r)
table = []
for b in paper.bots.values():
    mid = out = 0.0
    for c, x in b.held.items():
        k = paper.books.get(x.pool.yes)
        if not k or not k.bids or not k.asks:
            mid, out = mid + x.cost, out + x.cost
            continue
        m = (k.bids[0][0] + k.asks[0][0]) / 2
        mid += x.shares * (m if x.yes else 1 - m)
        out += x.shares * (k.bids[0][0] if x.yes else 1 - k.asks[0][0])
    pay = sum(r["usd"] for r in map(json.loads, open(OUT / "telemetry.jsonl")) if r["type"] == "reward" and r["bot_id"] == b.bot_id)
    trading = b.cash - b.p["bankroll"] - pay
    f = fills[b.bot_id]
    table.append(dict(bot=b.bot_id, **{k: b.p[k] for k in kw[b.bot_id]}, markets=len(b.chosen), promised=sum(b.chosen.values()), pay=(pay + sum(b.earned.values())) / hours * 24, trading=(trading + mid) / hours * 24, out=(trading + out) / hours * 24,
                      net=(pay + sum(b.earned.values()) + trading + mid) / hours * 24, fills=len(f), dollars=sum(r["price_u"] * r["size_u"] / 1e12 for r in f), held=sum(x.cost for x in b.held.values()), cash=b.cash))
pd.set_option("display.width", 250, "display.max_columns", 40)
print("dollars a day: pay, trading (held shares at the middle), out (at what somebody pays), net = pay + trading")
print(pd.DataFrame(table).round(2).to_string(index=False))
