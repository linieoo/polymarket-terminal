"""The rule with the official price: lead = Chainlink-scale price (exchange price moved by the usual gap) against the official price to beat."""
import numpy as np, pandas as pd, pickle, sys
import ms100
from f4e import stats, rule
Z = np.load("/home/user/audit/d/cl90.npz"); S0 = int(Z["s0"]); now = Z["bn"] + Z["gap"]; cl = Z["cl"]; tw = Z["tw"]; c = np.r_[0, np.cumsum(np.nan_to_num(cl))]
def strike(s):  # official average of the minute before the start, else our own from the same tape
    i = s - S0; v = tw[i] if 0 <= i < len(tw) else np.nan
    return v if v == v else (c[i] - c[i - 60]) / 60
def lead_at(s, sec, price):  # sec: seconds since the start (int array); the price known at the end of second sec-1
    i = s + sec - 1 - S0; k = np.array([strike(x) for x in np.unique(s)]); k = pd.Series(k, np.unique(s)).reindex(s).values; ok = (i >= 0) & (i < len(price)); out = np.full(len(s), np.nan); out[ok] = 1e4 * np.log(price[i[ok]] / k[ok]); return out
if __name__ == "__main__":
    res = pd.concat([pd.read_csv(f) for f in sorted(ms100.glob.glob(ms100.D + "*results*"))]).set_index("start"); d = [(strike(s) - res.price_to_beat[s]) for s in res.index if S0 < s < S0 + len(tw)]; print("our strike less the official one: median", np.nanmedian(d).round(3), "p95 of |d|", np.nanpercentile(np.abs(d), 95).round(2), len(d))
    W2 = {}
    for s, (t, L, age, A, up) in ms100.W.items():
        if s + 300 > S0 + len(cl): continue
        sec = t // 1000; k = res.price_to_beat[s]; i = s + sec - 1 - S0; L2 = 1e4 * np.log(now[i] / k); W2[s] = (t, L2, np.where(np.isnan(L2), 1e9, age), A, up)
    both = [(L[(t > 240000)].mean(), W2[s][1][t > 240000].mean()) for s, (t, L, age, A, up) in ms100.W.items() if s in W2]; b = np.array(both); print("lead by Binance alone less official-scale lead, last minute: mean", np.nanmean(b[:, 0] - b[:, 1]).round(2), "bp, sd", np.nanstd(b[:, 0] - b[:, 1]).round(2))
    ms100.W = W2; st = np.array(sorted(W2)); print(len(W2), "windows", pd.to_datetime(st[-1], unit="s"))
    for lead in (3, 5, 7):
        for lo, hi in ((180, 239), (240, 280)):
            for a in ((60, 90), (90, 97)): print(f"100 ms books, lead>={lead}bp {lo}-{hi}s ask {a[0]}-{a[1]}c, 200 ms: {ms100.line(ms100.run(lead, lo, hi, *a))}", flush=True)
    x = ms100.run(); b = x.start < 1797523200; print("before 17 Dec 16:00:", ms100.line(x[b])); print("after:", ms100.line(x[~b]))
    G = pd.read_pickle("/home/user/audit/judge/G2.pkl"); G = G[G.start >= 1793000000].copy(); G["lead"] = lead_at(G.start.values, G.sec.values, now); up = G.lead > 0; G["ask"] = np.where(up, G.a0, G.a1); G["win"] = np.where(up, G.up, 1 - G.up); G["nask"] = np.where(up, G.n0, G.n1); G = G.dropna(subset=["lead"])
    G["per2"] = np.where(G.start < 1795219200, "17-20 Nov (7%)", np.where(G.start < 1795737600, "21-26 Nov (5%)", "27 Nov-12 Dec (5%)")); G.to_pickle("/home/user/audit/judge/G3.pkl")
    for per, X in list(G.groupby("per2")) + [("all", G)]:
        print("==", per, X.start.nunique(), "windows")
        for lead in (3, 5, 7):
            for lo, hi in ((180, 239), (240, 280)):
                for a in ((.6, .9), (.9, .97)):
                    x = rule(X, lead, lo, hi, *a); print(f"lead>={lead:2d}bp {lo}-{hi}s ask {a[0]:.2f}-{a[1]:.2f} | same second {stats(x,'ask',None)} | next {stats(x[x.nask<=a[1]+.02],'nask',None)}")
