"""Do the groups that looked good in the first fifth of the past markets also look good in the other four fifths?  pastsplit.py DIR [first=2549]   (after pastjudge.py, which writes DIR/table.pkl; the markets were fetched in random order)"""
import sys

import numpy as np
import pandas as pd

from pastjudge import se

P = pd.read_pickle(sys.argv[1].rstrip("/") + "/table.pkl")
n = int(sys.argv[2]) if len(sys.argv) > 2 else 2549
order = {s: i for i, s in enumerate(dict.fromkeys(P.slug))}
P["first"] = P.slug.map(order) < n * P.slug.nunique() / 11064
Q = P[P.p.notna() & (P.before >= 1000)].copy()
Q["take"] = np.where(Q.p_no.notna(), (1 - Q.y) - (1 - Q.p_no) - Q.rate * Q.p_no * (1 - Q.p_no), np.nan)
Q["make"] = np.where(Q.p_yes.notna(), Q.p_yes - Q.y, np.nan)
Q["dear"] = Q.p - Q.y
S = ~Q.neg
groups = {"all": Q.p > -1, "one of many answers": Q.neg, "single, no date": S & ~Q.by, "single, with a date": S & Q.by, "single politics": S & (Q.g == "politics"), "all politics": Q.g == "politics", "single business": S & (Q.g == "business"),
          "single, Yes at 5-20c": S & (Q.p >= .05) & (Q.p < .2), "single politics, Yes 5-50c": S & (Q.g == "politics") & (Q.p >= .05) & (Q.p < .5), "single culture": S & (Q.g == "culture")}
f = lambda x, e: f"{100 * x.mean():+5.1f} (±{200 * se(x, e):4.1f}) {len(x):5d}" if len(x) >= 25 else f"      -        {len(x):5d}"
print("cents a share, held to the end; in brackets two standard errors, then the number of markets")
for name, m in groups.items():
    print("\n" + name)
    for d in (3, 7, 14, 21, 30):
        out = []
        for part in (True, False):
            g = Q[m & (Q.d == d) & (Q["first"] == part)]
            out.append("  ".join(f(g[c][g[c].notna()], g.ev[g[c].notna()]) for c in ("dear", "take", "make")))
        print(f"  day {d:2d}  first fifth: {out[0]}   |   the rest: {out[1]}")
print("\ncolumns: Yes too dear | buy No at once, after the fee | No by a waiting order")
