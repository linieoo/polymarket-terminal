"""The reward bots on the tape, plus the takers that paper cannot see: those who would come only because our order is the best one.   PYTHONPATH=<repo>/src attract.py OUT TAPEDIR... -- bot.key=value ...
Their number: this market's own takers an hour x (exp(k x cents that we are better than the others) - 1), k from elastic.py. Each takes a usual size from us; the middle then goes their way by `knows` cents."""
import sys, collections, json, math, shutil, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, "/home/user/ad/analysis/1222-slowmarkets"); import gzrows
from polysim.rewards import RewardBot, RewardPaper
i = sys.argv.index("--"); OUT, DIRS, ARGS = Path(sys.argv[1]), [Path(x) for x in sys.argv[2:i]], sys.argv[i + 1:]
src = open("/home/user/ad/analysis/1222-slowmarkets/rewardreplay.py").read(); g = {"__name__": "x"}
def rows(pattern):
    for d in DIRS:
        for f in sorted(d.glob(pattern)): yield from gzrows.rows(f)
body = src[src.index("class Tape:"):src.index("\ntape = Tape()")]; g.update(collections=collections, gzrows=gzrows, rows=rows, json=json); exec("import bisect\n" + body, g); tape = g["Tape"]()
P = pd.read_pickle("minutes.pkl"); hours = P.groupby(["c", "side"]).size() / 60; takes = P.groupby(["c", "side"]).n.sum(); mean = takes.sum() / hours.sum(); RATE = ((takes + .5) / (hours + .5 / mean)).to_dict()
SZ = np.array([x[4] for t in tape.trades.values() for x in t]); K = {.13: "as measured on all takes", .22: "as measured after a quiet hour", .5: "three times that"}
class Paper(RewardPaper):
    def hits(self, b, pool, trades, book):
        q = (b.quotes.get(pool.condition) or [None])[-1]; dt = min(self.clock() - self.last_look, 300) / 3600
        if q and book and book.bids and book.asks and self.last_look:
            bid = next((p for p, s in book.bids if s >= 5), None); ask = next((p for p, s in book.asks if s >= 5), None)
            if bid and ask:
                mid = (bid + ask) / 2
                for o, better, side in ((q.bid, q.bid and q.bid.price - bid, 0), (q.ask, q.ask and ask - q.ask.price, 1)):
                    if o and o.shares > 0:
                        z = self.z[b.bot_id]; z["hours"] += dt; d = 100 * abs(mid - o.price); up = max(0., 100 * better); z["better"] += dt * up; z["best"] += dt * (up > 0); z["dist"] += dt * d; lam = RATE.get((pool.condition, side), mean); n = np.minimum(SZ, o.shares).mean(); z["base"] += dt * lam * n
                        for k in K: x = dt * lam * (math.exp(min(k * up, 4)) - 1) * n; z["sh", k] += x; z["d", k] += x * d
        super().hits(b, pool, trades, book)
Paper.z = collections.defaultdict(lambda: collections.defaultdict(float)); kw = collections.defaultdict(dict)
for s in ARGS:
    head, _, v = s.partition("="); b, _, k = head.partition("."); kw[b] |= {k: v} if k else {}
shutil.rmtree(OUT, ignore_errors=True); tape.t = tape.marks[0]; paper = Paper(OUT, [RewardBot.make(b, **k) for b, k in kw.items()], get=tape.get, results=lambda due: {}, clock=lambda: tape.t, sleep=lambda s: None); last = 0.
for t in tape.marks: tape.t = t; paper.look()
H = (tape.marks[-1] - tape.marks[0]) / 3600; T = [json.loads(l) for l in open(OUT / "telemetry.jsonl")]; print(f"{H:.1f} hours, {len(tape.marks)} rounds; dollars a day")
for b in paper.bots.values():
    mid = 0.
    for c, x in b.held.items():
        k = paper.books.get(x.pool.yes); mid += x.cost if not k or not k.bids or not k.asks else x.shares * ((k.bids[0][0] + k.asks[0][0]) / 2 if x.yes else 1 - (k.bids[0][0] + k.asks[0][0]) / 2)
    pay = sum(r["usd"] for r in T if r["type"] == "reward" and r["bot_id"] == b.bot_id); f = [r for r in T if r["type"] == "fill" and r["bot_id"] == b.bot_id and r["source"] != "sold"]; sh = collections.Counter()
    for r in f: sh[r["source"]] += r["size_u"] / 1e6
    z = paper.z[b.bot_id]; day = 24 / H; got = (pay + sum(b.earned.values())) * day; tr = (b.cash - b.p["bankroll"] - pay + mid) * day
    print(f"{b.bot_id:4s} pay {got:6.1f} trading {tr:+7.1f} net {got+tr:+7.1f} | filled shares {', '.join(f'{k} {v*day:.0f}' for k, v in sh.items())} | our order is the best one {100*z['best']/max(z['hours'],1e-9):3.0f}% of the time, better by {z['better']/max(z['hours'],1e-9):4.2f}c, {z['dist']/max(z['hours'],1e-9):.2f}c from the middle")
    for k, name in K.items():
        s, d = z["sh", k] * day, z["d", k] / max(z["sh", k], 1e-9); print(f"       {name:32s} +{s:6.0f} shares a day (+{100*s/max(1,sum(sh.values())*day):3.0f}% of all fills): each knows 1.5c: {s*(d-1.5)/100:+6.1f}, 3c: {s*(d-3)/100:+6.1f}, 5c: {s*(d-5)/100:+6.1f}")
