"""Is "Yes" too dear in markets on what somebody will say, and could somebody who only buys "No" earn it?

    python wordsjudge.py DIR        (DIR: output of words.py, markets.jsonl.gz)

Moments count from a market's start. Errors in brackets: one standard error, all markets of one event together (they are decided by one speech).
"at once": what we would pay for No as a taker (the next trade in which somebody bought No or sold Yes, within 12 hours), after the fee; "by waiting": what a waiting order for No would have got (the next trade in which somebody bought Yes
or sold No). The main question was fixed before the data came: 6 hours after the start, No in every market at 10 to 90 cents, held to the end.

Answer (494 events, 6,427 markets, May to December 2026): no. Yes was too dear by -0.3c (+-1.2), a waiting order for No earned +0.1c (+-1.5). One to three days after the start +2.6 to +3.1c (+-1.2), but only before mid September; since then -1.4 to +1.2c.
"At once" flatters: it only counts moments in which somebody else wanted No, and such takers are right a little more often than the price says, in both directions."""
import json
import re
import sys

import gzrows
import numpy as np
import pandas as pd
from pastjudge import fee_rate, listed, se, ts

HOUR, DAY = 3600, 86400
HOURS = (1, 3, 6, 12, 24, 48, 72)


def table(folder):
    """one row a market: result, price at each moment, next trades in both directions"""
    rows = []
    for r in gzrows.rows(folder + "/markets.jsonl.gz"):
        m, pays = r["m"], [float(x) for x in listed(r["m"].get("outcomePrices"))]
        if len(pays) != 2 or sorted(pays) != [0.0, 1.0]:
            continue
        t0, end = r["t0"], ts(m.get("closedTime")) if m.get("closedTime") else r["t1"]
        px = np.array(r["px"], float).reshape(-1, 2)
        tr = np.array(r["tr"], float).reshape(-1, 5)[::-1]  # oldest first
        yes = np.where(tr[:, 1] == 1, tr[:, 3], 1 - tr[:, 3]) if len(tr) else np.zeros(0)
        up = (tr[:, 1] == tr[:, 2]) if len(tr) else np.zeros(0, bool)  # the taker goes Yes
        row = dict(ev=r["event"], title=r["title"], q=m["question"], slug=m.get("slug"), t0=t0, end=end, due=ts(m.get("endDate")), y=pays[0], vol=m["volumeNum"], rate=fee_rate(m, "mentions"), n=len(tr), whole=bool(len(tr)) and not r["cut"], tick=m.get("orderPriceMinTickSize"),
                   prize_size=m.get("rewardsMinSize"), prize_spread=m.get("rewardsMaxSpread"))
        for h in HOURS:
            t = t0 + h * HOUR
            i = np.searchsorted(px[:, 0], t, "right") - 1 if len(px) else -1
            j = np.searchsorted(tr[:, 0], t) if len(tr) else 0
            row[f"p{h}"] = np.nan if end <= t else px[i, 1] if i >= 0 else yes[j - 1] if j else np.nan  # no price history before mid September 2026: the last trade
            for name, side in (("no", ~up), ("yes", up)):
                k = np.flatnonzero(side[j:] & (tr[j:, 0] <= t + 12 * HOUR)) if row["whole"] and end > t else []
                row[f"{name}{h}"], row[f"{name}{h}n"] = (yes[j + k[0]], tr[j + k[0], 4]) if len(k) else (np.nan, np.nan)
        rows.append(row)
    return pd.DataFrame(rows)


def earn(g, h):
    """cents a share: Yes too dear by the price, No at once after the fee, No by waiting"""
    a, b = g[g[f"no{h}"].notna()], g[g[f"yes{h}"].notna()]
    out = [f"{len(g):5d} markets {g.ev.nunique():4d} events | price {100 * g[f'p{h}'].mean():5.1f} true {100 * g.y.mean():5.1f} | Yes too dear {show(g[f'p{h}'] - g.y, g.ev)}"]
    out.append(f"No at once {show(a[f'no{h}'] - a.y - a.rate * a[f'no{h}'] * (1 - a[f'no{h}']), a.ev)} n {len(a)}")
    out.append(f"by waiting {show(b[f'yes{h}'] - b.y, b.ev)} n {len(b)}")
    return " | ".join(out)


def show(x, ev):
    return f"{100 * x.mean():+5.1f} (±{100 * se(x, ev):.1f})" if len(x) > 7 else "      -      "


def part(X, h, lo=0.1, hi=0.9):
    return X[(X[f"p{h}"] >= lo) & (X[f"p{h}"] <= hi)]


if __name__ == "__main__":
    X = table(sys.argv[1])
    X.to_pickle(sys.argv[1].rstrip("/") + "/table.pkl")
    said = X.groupby("ev").y.mean()
    X["said"] = X.ev.map(said)
    X["size"] = X.groupby("ev").y.transform("size")
    order = {e: i for i, e in enumerate(dict.fromkeys(X.ev))}
    X["half"] = np.where(X.ev.map(order) < len(order) / 2, "first half of the events", "second half")
    print(f"{len(X)} markets, {X.ev.nunique()} events, came true {100 * X.y.mean():.1f}%, events where nothing was said: {(said == 0).sum()} ({(said[X.groupby('ev').size() >= 4] == 0).sum()} of {(X.groupby('ev').size() >= 4).sum()} with 4 or more words)")
    print("life in days:", ((X.end - X.t0) / DAY).describe().round(2).to_dict())
    print("\nMAIN QUESTION, 6 h after the start, 10-90c:", earn(part(X, 6), 6))
    print("\nby moment (10-90c):")
    for h in HOURS:
        print(f"  {h:3d} h", earn(part(X, h), h))
    print("\nby moment, all prices:")
    for h in HOURS:
        print(f"  {h:3d} h", earn(X[X[f"p{h}"].notna()], h))
    Z = part(X, 6)
    print("\nat 6 h, halves:")
    for k, g in Z.groupby("half"):
        print(f"  {k:26s}", earn(g, 6))
    print("at 6 h, by price of Yes:")
    for lo, hi in ((0, 0.1), (0.1, 0.25), (0.25, 0.4), (0.4, 0.5), (0.5, 0.6), (0.6, 0.75), (0.75, 0.9), (0.9, 1.01)):
        print(f"  {100 * lo:3.0f}-{100 * hi:3.0f}c", earn(X[(X.p6 >= lo) & (X.p6 < hi)], 6))
    print("at 6 h, by money traded in the whole life:")
    for lo, hi in ((0, 1e3), (1e3, 3e3), (3e3, 1e4), (1e4, 3e4), (3e4, 1e9)):
        print(f"  ${lo:,.0f} to {hi:,.0f}", earn(Z[(Z.vol >= lo) & (Z.vol < hi)], 6))
    print("at 6 h, by days to the due date:")
    for lo, hi in ((-9, 1), (1, 2), (2, 4), (4, 8), (8, 30), (30, 999)):
        left = (Z.due - Z.t0) / DAY - 0.25
        print(f"  {lo} to {hi} days", earn(Z[(left >= lo) & (left < hi)], 6))
    print("at 6 h, kind of event:")
    kinds = (("Trump", r"trump"), ("other politician", r"vance|biden|newsom|harris|leavitt|starmer|mamdani|zelensk|putin|rubio|hegseth|powell|bessent|senator|governor|president"), ("company call or keynote", r"earnings|keynote|call|conference|tesla|nvidia|apple"), ("show, podcast, sport", r"episode|podcast|show|game|match|announcer|interview|stream|snl|night"))
    left = Z
    for name, words in kinds:
        g = left[left.title.str.contains(words, case=False, regex=True)]
        left = left.drop(g.index)
        print(f"  {name:26s}", earn(g, 6))
    print(f"  {'the rest':26s}", earn(left, 6))
    print("at 6 h, month of the start:")
    for k, g in Z.groupby(pd.to_datetime(Z.t0, unit="s").dt.strftime("%Y-%m")):
        print(f"  {k}", earn(g, 6))
    print("at 6 h, without the events where nothing was said:", earn(Z[Z.said > 0], 6))
    for h in (3, 6, 24):
        g = part(X, h)
        for name, col, fee in (("at once", f"no{h}", True), ("by waiting", f"yes{h}", False)):
            a = g[g[col].notna()]
            cost = 1 - a[col] + (a.rate * a[col] * (1 - a[col]) if fee else 0)
            win = 25 / cost * ((1 - a.y) - cost)  # $25 of No in every market
            e = win.groupby(a.ev).sum()
            d = win.groupby(pd.to_datetime(a.end, unit="s").dt.strftime("%Y-%m-%d")).sum()
            print(f"$25 of No {name:10s} {h:2d} h after the start: {len(a)} bets, ${win.sum():+,.0f} on ${25 * len(a):,}, per event {e.mean():+.1f} (t {e.mean() / e.std() * len(e) ** 0.5:.1f}), days up {100 * (d > 0).mean():.0f}% of {len(d)}, worst day {d.min():.0f}, best {d.max():.0f}, worst event {e.min():.0f}")
