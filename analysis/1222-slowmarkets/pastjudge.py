"""Is Yes too dear in markets about events, and can somebody who buys No earn it?  pastjudge.py DIR   (DIR: output of pastevents.py)

Moments are counted from a market's start, never back from its end: the end depends on the result. Errors in brackets: one standard error, markets of one event together.
"goes No": a taker bought No or sold Yes (that is what we would pay for No at once); "goes Yes": a taker bought Yes or sold No (that is where a waiting order for No would have been filled)."""
import json
import re
import sys

import gzrows
import numpy as np
import pandas as pd

DAY, MOMENTS = 86400, (1, 3, 7, 14, 21, 30)
GROUPS = {"geopolitics": {"geopolitics", "world", "middle-east", "ukraine", "israel", "iran", "russia", "china"}, "politics": {"politics", "elections", "trump", "us-politics"}, "culture": {"pop-culture", "culture", "movies", "music", "celebrities", "awards"},
          "tech": {"tech", "ai", "science", "space", "big-tech"}, "business": {"business", "finance", "economy", "economic-policy", "fed", "ipos"}, "mentions": {"mentions"}}
RATE = {"geopolitics": 0.0, "politics": 0.04, "culture": 0.05, "tech": 0.04, "business": 0.04, "mentions": 0.04, "other": 0.05}  # taker fee, only used when the market does not name its own
BY = re.compile(r"\b(by|before|in|until|through)\b.*\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|20\d\d|end of|q[1-4]|week|month|year)", re.I)
listed = lambda x: json.loads(x) if isinstance(x, str) else x or []


def ts(s):
    return pd.Timestamp(s).timestamp() if s else np.nan


def group(tags):
    t = set(tags)
    return next((g for g in ("mentions", "geopolitics", "politics", "business", "tech", "culture") if GROUPS[g] & t), "other")


def load(folder):
    return list(gzrows.rows(folder + "/markets.jsonl.gz"))


def fee_rate(m, g):
    s = m.get("feeSchedule") or {}
    s = json.loads(s) if isinstance(s, str) else s
    return float(s["rate"]) if isinstance(s, dict) and s.get("rate") is not None else (0.0 if m.get("feesEnabled") is False else RATE[g])


def table(ms):
    """one row per market and moment"""
    rows = []
    for r in ms:
        m, o = r["m"], [float(x) for x in listed(r["m"].get("outcomePrices"))]
        if len(o) != 2 or sorted(o) != [0.0, 1.0]:
            continue
        y, end, t0, g = o[0], ts(m.get("closedTime")) if m.get("closedTime") else r["t1"], r["t0"], group(r["tags"])
        px = np.array(r["px"], float).reshape(-1, 2)
        if len(px):  # trap: whatever range is asked for, the last point of an answer is the price of today, i.e. the result; there were two requests of 15 days
            two = px[:, 0] >= t0 + 15 * DAY
            px = np.concatenate([px[~two][:-1], px[two][:-1]])
        tr = np.array(r["tr"], float).reshape(-1, 5)[::-1]  # oldest first
        rate = fee_rate(m, g)
        yes = np.where(tr[:, 1] == 1, tr[:, 3], 1 - tr[:, 3]) if len(tr) else np.zeros(0)  # price of Yes in each trade
        up = (tr[:, 1] == tr[:, 2]) if len(tr) else np.zeros(0, bool)  # the taker goes Yes
        cash = np.cumsum(tr[:, 3] * tr[:, 4]) if len(tr) else np.zeros(0)
        for d in MOMENTS:
            t = t0 + d * DAY
            if end <= t:
                continue
            i = np.searchsorted(px[:, 0], t, "right") - 1 if len(px) else -1
            p = px[i, 1] if i >= 0 and px[i, 0] > t - 3 * DAY else np.nan
            j = np.searchsorted(tr[:, 0], t) if len(tr) else 0
            known = bool(len(tr)) and (not r["cut"] or tr[0, 0] <= t)  # the trades reach back that far
            row = dict(ev=r["event"], slug=m["slug"], q=m["question"], g=g, neg=bool(m.get("negRisk")), by=bool(BY.search(m["question"])), d=d, t=t, y=y, p=p, end=end, due=r["t1"], vol=m["volumeNum"], rate=rate,
                       before=(np.inf if r["cut"] else 0.0) + (cash[j - 1] if j else 0.0), known=known)
            for name, side in (("no", ~up), ("yes", up)):  # the first trade of each kind in the next two days: its price of Yes
                k = np.flatnonzero(side[j:] & (tr[j:, 0] <= t + 2 * DAY)) if known else []
                row[f"p_{name}"] = yes[j + k[0]] if len(k) else np.nan
                row[f"n_{name}"] = tr[j + k[0], 4] if len(k) else np.nan
            rows.append(row)
    return pd.DataFrame(rows)


def se(x, ev):
    e = (x - x.mean()).groupby(ev).sum()
    return (e ** 2).sum() ** 0.5 / len(x)


def line(g, what):
    if len(g) < 25:
        return f"{what:34s} {len(g):5d} -"
    d = g.p - g.y  # Yes too dear by this much
    a, b = g[g.p_no.notna()], g[g.p_yes.notna()]
    take = (1 - a.y) - (1 - a.p_no) - a.rate * a.p_no * (1 - a.p_no)
    make = b.p_yes - b.y
    f = lambda x, e: f"{100*x.mean():+5.1f} (±{100*se(x, e):3.1f})" if len(x) >= 25 else "      -      "
    return f"{what:34s} {len(g):5d} {g.ev.nunique():5d} | Yes price {100*g.p.mean():5.1f} came true {100*g.y.mean():5.1f} | too dear by {f(d, g.ev)} | buy No at once {f(take, a.ev)} on {100*(1-a.p_no).mean():4.1f}c | No by waiting order {f(make, b.ev)} on {100*(1-b.p_yes).mean():4.1f}c"


if __name__ == "__main__":
    ms = load(sys.argv[1])
    P = table(ms)
    P.to_pickle(sys.argv[1].rstrip("/") + "/table.pkl")
    print(len(ms), "markets,", P.slug.nunique(), "with a result,", P.ev.nunique(), "events; cents a share, held to the end")
    Q = P[P.p.notna() & (P.before >= 1000)]
    print("\nall, by days after the start (at least $1,000 traded before)")
    for d, g in Q.groupby("d"):
        print(line(g, f"day {d}"))
    for d in (3, 7, 14):
        D = Q[Q.d == d]
        print(f"\nday {d}")
        for (neg, by), g in D.groupby(["neg", "by"]):
            print(line(g, ("one of many answers" if neg else "single question") + (", with a date" if by else "")))
        S = D[~D.neg]
        for k, g in S.groupby("g"):
            print(line(g, "single: " + k))
        for lo, hi in ((0, .05), (.05, .1), (.1, .2), (.2, .35), (.35, .5), (.5, .65), (.65, .8), (.8, .95), (.95, 1.01)):
            print(line(S[(S.p >= lo) & (S.p < hi)], f"single: Yes at {100*lo:.0f}-{min(100, 100*hi):.0f}c"))
        for lo, hi in ((1e3, 1e4), (1e4, 1e5), (1e5, 1e12)):
            print(line(S[(S.vol >= lo) & (S.vol < hi) & (S.p > .05) & (S.p < .95)], f"single, 5-95c: volume {lo:.0e}-{hi:.0e}"))
