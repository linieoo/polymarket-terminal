"""The same rule on the friend's books: 6,616 windows, 15 Aug to 12 Dec (before the exchange switch)."""
import numpy as np, pandas as pd, datetime as dt
from f4e import stats, rule
P = '/home/user/faudit/pre/'; U = dt.timezone.utc
C = {'aug': (np.fromfile(P + 'aug.f8'), int(dt.datetime(2026, 8, 15, tzinfo=U).timestamp())), 'nov': (np.fromfile(P + 'nov.f8'), int(dt.datetime(2026, 11, 1, tzinfo=U).timestamp()))}
G = pd.read_pickle("/home/user/faudit/safe/G.pkl"); L = np.full(len(G), np.nan)
for k, m in (("aug", G.start < 1793000000), ("nov", G.start >= 1793000000)):
    a, t0 = C[k]; bad = ~(a > 0); idx = np.where(bad, 0, np.arange(len(a))); np.maximum.accumulate(idx, out=idx); a = a[idx]; c = np.r_[0, np.cumsum(np.nan_to_num(a))]
    g = G[m]; i = (g.start + g.sec).values - 1 - t0; i0 = g.start.values - 1 - t0; k0 = (c[i0 + 1] - c[i0 - 59]) / 60; L[m.values] = 1e4 * np.log(a[i] / k0)
G["lead"] = L; up = G.lead > 0; G["ask"] = np.where(up, G.a0, G.a1); G["win"] = np.where(up, G.up, 1 - G.up); G["nask"] = np.where(up, G.n0, G.n1)
G.to_pickle("/home/user/audit/judge/G2.pkl")
G["per2"] = np.where(G.start < 1793000000, "15-21 Aug (7%)", np.where(G.start < 1795219200, "17-20 Nov (7%)", np.where(G.start < 1795737600, "21-26 Nov (5%)", "27 Nov-12 Dec (5%)")))
for per, X in list(G.groupby("per2")) + [("all", G)]:
    print("==", per, X.start.nunique(), "windows")
    for lead in (3, 5, 7):
        for lo, hi in ((180, 239), (240, 280)):
            for a in ((.6, .9), (.9, .97)):
                x = rule(X, lead, lo, hi, *a); print(f"lead>={lead:2d}bp {lo}-{hi}s ask {a[0]:.2f}-{a[1]:.2f} | same second {stats(x,'ask',None)} | next {stats(x[x.nask<=a[1]+.02],'nask',None)}")
