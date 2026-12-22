"""How long does a well-paid place in a book stay well paid?  payfade.py DIR [--usd 25] [--back 0.4]   (DIR: output of rewardtape.py)

At every minute of the tape: what our quote would get in every market (dollars a day). Then: take the best 36 by the book of one moment, or by the mean of the half hour before, and see what they pay in the minutes after."""
import argparse
import collections
from pathlib import Path

import gzrows
import numpy as np
import pandas as pd

from polysim.rewards import Pool, RewardBot, seconds
from polysim.slowfeed import Book

ap = argparse.ArgumentParser()
ap.add_argument("dir", type=Path)
ap.add_argument("--usd", type=float, default=25)
ap.add_argument("--back", type=float, default=0.4)
ap.add_argument("--n", type=int, default=36)
ap.add_argument("--vmin", type=float, default=0)
a = ap.parse_args()
rows = lambda pattern: (r for f in sorted(a.dir.glob(pattern)) for r in gzrows.rows(f))
terms = {}
for r in rows("terms*.jsonl.gz"):
    terms[r["c"]] = r
books, marks = collections.defaultdict(list), []
for r in rows("books-*.jsonl.gz"):
    marks.append(r["t"]) if "n" in r else books[r["c"]].append((r["t"], r["b"], r["a"]))
marks = np.array(marks)
bot = RewardBot.make("x", usd=a.usd, back=a.back, v_min=a.vmin, pay_min=0.01)
P = {}
for c, x in books.items():
    r = terms[c]
    pool = Pool(c, "y", "n", r["slug"], r["q"], r["event"], seconds(r["end"]), r["rate"], r["v"] / 100, r["min"], r["vol"] or 0)
    if not bot.wants(pool, marks[0]):
        continue
    line, i = np.full(len(marks), np.nan), -1
    last = None
    for k, t in enumerate(marks):
        while i + 1 < len(x) and x[i + 1][0] <= t + 1e-6:
            i, last = i + 1, None
        if i >= 0:
            if last is None:
                b = Book([tuple(q) for q in x[i][1]], [tuple(q) for q in x[i][2]])
                last = bot.expects(pool, b) if b.bids and b.asks else 0.0
            line[k] = last
    P[c] = line
P = pd.DataFrame(P, index=marks).T
print(len(P), "markets that fit,", P.shape[1], "minutes")
k = P.shape[1]
steps = [0, 1, 2, 5, 10, 20, 30, 45, 60]
out = collections.defaultdict(list)
for s in range(30, k - 1, 5):
    whole = P.loc[P.iloc[:, s - 30:s + 1].notna().all(axis=1)]
    if len(whole) < a.n * 2:
        continue
    now, past = whole.iloc[:, s], whole.iloc[:, s - 30:s + 1]
    pick = dict(moment=now.nlargest(a.n).index, mean30=past.mean(axis=1).nlargest(a.n).index, median30=past.median(axis=1).nlargest(a.n).index, low30=past.quantile(.25, axis=1).nlargest(a.n).index, least30=past.min(axis=1).nlargest(a.n).index)
    for name, idx in pick.items():
        out[name].append([P.loc[idx].iloc[:, s + d].sum() if s + d < k else np.nan for d in steps] + [P.loc[idx].iloc[:, s + 1:s + 31].mean(axis=1).sum()])
print(f"\nbest {a.n} markets, ${a.usd:.0f} at {a.back} of v, dollars a day that they pay so many minutes after they were chosen (mean of {len(out['moment'])} starts)")
print(pd.DataFrame({n: np.nanmean(np.array(v), axis=0) for n, v in out.items()}, index=[f"+{d}" for d in steps] + ["mean of the next 30"]).T.round(0).to_string())
one = P.loc[P.notna().all(axis=1)]
print("\none market: its pay now against 1, 10, 30, 60 minutes later (correlation of logs):", {d: round(float(np.nanmean([np.corrcoef(np.log(one.iloc[:, s] + .05), np.log(one.iloc[:, s + d] + .05))[0, 1] for s in range(0, k - d, 5)])), 3) for d in (1, 10, 30, 60) if d < k})

print("\nhow often to choose again, and how loyal to be (dollars a day, mean over the tape; stay: what a market must still pay to be kept, best: always the best ones, a kept one counts 1.25 times)")
V = P.fillna(0).values
for every in (1, 5, 10, 30, 60):
    line = []
    for rule in ("stay 0.5", "stay 1", "best"):
        got, chosen = [], []
        for s in range(k - 1):
            if s % every == 0:
                x = V[:, s]
                if rule == "best":
                    y = x.copy()
                    y[chosen] *= 1.25
                    chosen = list(np.argsort(-y)[:a.n])
                else:
                    keep = [i for i in chosen if x[i] >= float(rule.split()[1])]
                    chosen = keep + [i for i in np.argsort(-x) if i not in keep and x[i] >= 0.3][:a.n - len(keep)]
            got.append(V[chosen, s + 1].sum())
        line.append(f"{rule}: {np.mean(got):6.1f} (last half {np.mean(got[len(got) // 2:]):6.1f})")
    print(f"every {every:2d} min   ", "   ".join(line))
print("sum over all markets, each quarter of the tape:", [round(float(V[:, i * k // 4:(i + 1) * k // 4].sum(axis=0).mean())) for i in range(4)])
