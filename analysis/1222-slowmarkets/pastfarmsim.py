"""What would our orders have cost us in the past week in each market that pays rewards now?  pastfarmsim.py DIR OUT.pkl   (DIR: output of pastfarm.py)

Every minute a bid and an offer of --shares at --back x v from the price of the minute before. A real trade beyond our price fills us, one at our price with the chance --queue. With --jump all somebody also takes all
that is left of an order when the middle has come to it a minute later, whether there was a trade or not. Many such moves are thin books that recover, so --jump worst counts only those where the price is still worse for us
six hours later: as if everybody who took our orders knew it, the hardest case. We hold at most --most orders of a side
and stay away for an hour after the price has moved 4 cents in 15 minutes. One row per market and day: fills, shares, what they were worth an hour, six hours and a day later, and at the end; with what was known
that morning (trades and dollars of the day before, price, age). What the market pays: the book of today, `pay`."""
import argparse
import bisect
import collections
import math
import sys
from pathlib import Path

import gzrows
import numpy as np
import pandas as pd

from polysim.rewards import Pool, RewardBot
from polysim.slowfeed import Book

DAY = 86400


def markets(d):
    out = {}
    for r in gzrows.rows(d / "markets.jsonl.gz"):
        r["pool"] = Pool(r["c"], r["yes"], r["no"], r["slug"], r["q"], r["event"], r["end"] or math.inf, r["rate"], r["v"], r["min"], r["vol"])
        r["book"] = Book([tuple(x) for x in r["bids"]], [tuple(x) for x in r["asks"]])
        out[r["c"]] = r
    return out


class Prices:
    """Price of each minute; it stays until the next change."""

    def __init__(self, px):
        self.t, self.p = [x[0] for x in px], [x[1] for x in px]

    def at(self, t):
        i = bisect.bisect_right(self.t, t) - 1
        return self.p[i] if i >= 0 else None

    def moved(self, t, back):
        """The furthest move in the last seconds."""
        i, k = bisect.bisect_right(self.t, t), bisect.bisect_right(self.t, t - back)
        x = self.p[max(k - 1, 0):i]
        return max(abs(q - x[-1]) for q in x) if x else 0.0


def simulate(trades, px, v, n, back, queue, most, tick, jump=""):
    """Our fills: time, Yes bought?, price, shares."""
    if jump:  # the prices of the minutes are events too, after the trades of their minute
        trades = sorted([*trades, *((t - 0.001, None, p, 0.0) for t, p in zip(px.t[1:], px.p[1:]))], key=lambda x: x[0])
    out, pos, minute, left, quote, quiet = [], 0.0, None, None, None, 0.0
    d = back * v
    for t, up, p, size in trades:
        m = int(t) // 60
        if m != minute:  # new orders each minute, from the price a minute before
            minute, now = m, m * 60
            mid = px.at(now - 60)
            if mid is None:
                quote = None
                continue
            if px.moved(now, 900) >= 0.04 - 1e-9:
                quiet = now + 3600
            quote = None if now < quiet else (math.floor((mid - d) / tick + 1e-6) * tick, math.ceil((mid + d) / tick - 1e-6) * tick)
            left = [min(n, max(0.0, most * n - pos)), min(n, max(0.0, most * n + pos))]
        if quote is None:
            continue
        if up is None:  # where is the middle now?
            for side, o in enumerate(quote):
                if 0 < o < 1 and left[side] >= 0.01 and (p <= o + 1e-6 if side == 0 else p >= o - 1e-6) and (jump == "all" or (px.at(t + 21600) - o) * (-1 if side else 1) < 0):
                    got, left[side] = left[side], 0.0
                    pos += -got if side else got
                    out.append((t, side == 0, o, got))
            continue
        o = quote[1] if up else quote[0]
        beyond = (p - o) * (1 if up else -1)
        if beyond < -1e-6 or not 0 < o < 1:
            continue
        got = min(size * (1.0 if beyond > 1e-6 else queue), left[1 if up else 0])
        if got >= 0.01:
            left[1 if up else 0] -= got
            pos += -got if up else got
            out.append((t, not up, o, got))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--shares", type=float, default=25)
    ap.add_argument("--back", type=float, default=0.4)
    ap.add_argument("--queue", type=float, default=0.5)
    ap.add_argument("--most", type=float, default=2)
    ap.add_argument("--jump", choices=("", "all", "worst"), default="")
    a = ap.parse_args()
    ms = markets(a.dir)
    tr = {r["c"]: r["x"] for r in gzrows.rows(a.dir / "trades.jsonl.gz")}
    bot = RewardBot.make("x", usd=a.shares, back=a.back, mid_min=0.02, gap=2)
    rows = []
    for r in gzrows.rows(a.dir / "prices.jsonl.gz"):
        c, m = r["c"], ms[r["c"]]
        if len(r["px"]) < 2:
            continue
        px, x = Prices(r["px"]), tr.get(c, [])
        first, last = px.t[0], px.t[-1]
        tick = 0.001 if any(abs(p * 100 - round(p * 100)) > 1e-6 for p, _ in m["book"].bids[:20] + m["book"].asks[:20]) else 0.01
        fills = simulate([y for y in x if y[0] >= first], px, m["v"], a.shares, a.back, a.queue, a.most, tick, a.jump)
        pay = bot.expects(m["pool"], m["book"]) if a.shares >= m["min"] else 0.0
        end, by = px.p[-1], collections.defaultdict(list)
        for t, yes, o, got in fills:
            s = 1 if yes else -1
            by[int((last - t) // DAY)].append([got] + [got * s * (q - o) if q is not None and t + h <= last else np.nan for h, q in ((h, px.at(t + h)) for h in (600, 3600, 21600, DAY))] + [got * s * (end - o)])
        for day in range(7):
            t1 = last - day * DAY
            t0 = t1 - DAY
            if t0 < first - 1:
                break
            f = np.array(by.get(day, [])).reshape(-1, 6)
            before = [y for y in x if t0 - DAY <= y[0] < t0]
            rows.append(dict(c=c, q=m["q"], why=m.get("why"), day=day, v=m["v"], rate=m["rate"], min=m["min"], comp=m["comp"], pay=pay, price=px.at(t0), tick=tick, age=(t0 - first) / DAY, hours=(m["end"] - t0) / 3600 if m["end"] else np.inf, created=m["created"],
                             before_n=len(before), before_usd=sum(y[2] * y[3] if y[1] else (1 - y[2]) * y[3] for y in before), before_sh=sum(y[3] for y in before), trades=sum(1 for y in x if t0 <= y[0] < t1),
                             fills=len(f), shares=f[:, 0].sum(), m10=np.nansum(f[:, 1]), h1=np.nansum(f[:, 2]), h6=np.nansum(f[:, 3]), d1=np.nansum(f[:, 4]), end=f[:, 5].sum(), n_h6=f[~np.isnan(f[:, 3]), 0].sum(), n_d1=f[~np.isnan(f[:, 4]), 0].sum()))
    T = pd.DataFrame(rows)
    T.to_pickle(a.out)
    s = T[["shares", "m10", "h1", "h6", "d1", "end"]].sum()
    print(f"{T.c.nunique()} markets, {len(T)} market days, {int(T.fills.sum())} fills, {T.shares.sum():.0f} shares | cents a share: 10 min {100*s.m10/s.shares:.2f}, 1 h {100*s.h1/s.shares:.2f}, 6 h {100*s.h6/T.n_h6.sum():.2f}, "
          f"a day {100*s.d1/T.n_d1.sum():.2f}, end {100*s.end/s.shares:.2f} | pay a market and day {T.groupby('c').pay.first().mean():.2f}, trading at the end {T.end.sum()/len(T):.2f}")


if __name__ == "__main__":
    sys.exit(main())
