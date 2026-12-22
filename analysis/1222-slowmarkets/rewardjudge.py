"""What would a small quote on both sides have earned in the recorded reward markets, and what would the takers have cost it?  rewardjudge.py DIR [dollars per market, default 100]

Minute by minute on the tape of rewardtape.py. Our quote is set from the book of one minute and stands until the next look. Pay: the day's pool x our share of the score, sampled once a minute; the score of the others is
the mean of their two sides (pessimistic) or the smaller one (optimistic). Fills: a real trade beyond our price fills us up to its size; a trade at our price first serves what lay there before us.
Shares of both sides together are worth a dollar; what is left over is valued at the middle at the end."""
import collections
import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

D, USD = Path(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 100.0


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


def middle(b, a, least=0.0):
    x, y = next((p for p, s in b if s >= least), None), next((p for p, s in a if s >= least), None)
    return None if x is None or y is None else (x + y) / 2


def simulate(term, looks, trades, back, most=3):
    """``looks``: (time, bids, asks) once a minute; ``back``: how far behind the middle, as a share of the allowed distance (0: at the best price)"""
    v, least, rate = float(term["v"]) / 100, float(term["min"] or 0), term["rate"]
    tick = 0.001 if any(round(p * 100, 6) % 1 for _, b, a in looks[:50] for p, _ in b + a) else 0.01
    n = max(least, USD)
    pos, cash, low, high, fills, shares, j, quote = 0.0, 0.0, 0.0, 0.0, 0, 0.0, 0, None
    mid = None
    for t, b, a in looks:
        # what traded since the last look
        while j < len(trades) and trades[j][0] <= t:
            _, first, buy, price, size = trades[j]
            j += 1
            if not quote:
                continue
            of_yes, up = (price if first else 1 - price), bool(first) == bool(buy)
            side = quote["ask" if up else "bid"]
            if not side or side[1] <= 0:
                continue
            better = (of_yes - side[0]) if up else (side[0] - of_yes)
            if better < -1e-6:
                continue
            if better <= 1e-6:
                first_in_line = min(size, side[2])
                side[2] -= first_in_line
                size -= first_in_line
            got = min(size, side[1])
            if got > 0:
                side[1] -= got
                pos, cash = (pos - got, cash + got * side[0]) if up else (pos + got, cash - got * side[0])
                fills, shares = fills + 1, shares + got
        now = middle(b, a, least)
        if now is None:
            quote = None
            continue
        mid = middle(b, a)
        if quote:  # the sample of this minute, with the orders that still stand
            score = lambda p: max(0.0, (v - abs(p - now)) / v) ** 2
            mine = [score(q[0]) * q[1] if q and q[1] >= least else 0.0 for q in (quote["bid"], quote["ask"])]
            m = max(min(mine), max(mine) / 3) if 0.1 <= now <= 0.9 else min(mine)
            s = [sum(score(p) * q for p, q in side if q >= least and abs(p - now) < v) for side in (b, a)]
            low += rate / 1440 * m / (m + sum(s) / 2) if m else 0.0
            high += rate / 1440 * m / (m + min(s)) if m else 0.0
        bid = min(b[0][0], np.floor((now - back * v) / tick + 1e-6) * tick) if back else b[0][0]
        ask = max(a[0][0], np.ceil((now + back * v) / tick - 1e-6) * tick) if back else a[0][0]
        there = lambda side, p: sum(q for x, q in side if abs(x - p) < 1e-6)
        quote = {"bid": [round(bid, 4), n, there(b, bid)] if pos < most * n - 1 and bid > 0 else None, "ask": [round(ask, 4), n, there(a, ask)] if pos > -most * n + 1 and ask < 1 else None}
    days = (looks[-1][0] - looks[0][0]) / 86400
    return dict(low=low / days, high=high / days, trade=(cash + pos * (mid or 0)) / days, fills=fills / days, shares=shares / days, left=pos, binds=n)


if __name__ == "__main__":
    terms, books, marks, trades = {}, collections.defaultdict(list), [], collections.defaultdict(list)
    for r in rows("terms*.jsonl.gz"):
        terms.setdefault(r["c"], r)
    for r in rows("books-*.jsonl.gz"):
        if "n" in r:
            marks.append(r["t"])
        else:
            books[r["c"]].append(r)
    for r in rows("trades-*.jsonl.gz"):
        trades[r["c"]].append(r["x"])
    print(len(terms), "markets,", len(marks), "rounds,", round((marks[-1] - marks[0]) / 3600, 1), "hours,", sum(map(len, trades.values())), "trades")
    out = []
    for c, m in terms.items():
        x, looks, i = books.get(c), [], 0
        if not x:
            continue
        for t in marks:
            while i + 1 < len(x) and x[i + 1]["t"] <= t:
                i += 1
            if x[i]["t"] <= t and x[i]["b"] and x[i]["a"]:
                looks.append((t, x[i]["b"], x[i]["a"]))
        if len(looks) < 60:
            continue
        tr = sorted(map(tuple, trades.get(c, [])))
        for back in (0.0, 0.3, 0.6):
            out.append(dict(q=m["q"][:60], c=c, back=back, rate=m["rate"], mid=middle(*looks[-1][1:]), v=m["v"], first=m["income"], **simulate(m, looks, tr, back)))
    P = pd.DataFrame(out)
    P["net"] = P.low + P.trade
    P.to_pickle(D / "judge.pkl")
    pd.set_option("display.width", 250)
    for back, g in P.groupby("back"):
        best = g.nlargest(40, "first")
        print(f"\nquote {'at the best price' if not back else f'{back:.0%} of the allowed distance behind the middle'}: all {len(g)} markets: pay {g.low.sum():.1f} to {g.high.sum():.1f}, trading {g.trade.sum():+.1f} dollars a day, {g.fills.sum():.0f} fills | "
              f"the 40 that looked best at first: pay {best.low.sum():.1f} to {best.high.sum():.1f}, trading {best.trade.sum():+.1f}, binding {best.binds.sum():.0f} dollars")
        print(best[["q", "rate", "mid", "v", "first", "low", "high", "trade", "net", "fills", "left"]].head(15).round(2).to_string(index=False))
