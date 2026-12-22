"""f4e's rule (5m, 240-280 s in, Bitcoin >= 5 bp past the price to beat, the favourite agrees, ask 60-90c, first moment, held) on every recorded window."""
import numpy as np, pandas as pd, sys
W = "/home/user/audit/work/"; FEE = .05
off = pd.read_pickle(W + "off.pkl"); ok = off[off.final.notna() & off.k.notna()]; ok = ok[ok.index.str.contains("-5m-")]; st = ok.index.str.rsplit("-", n=1).str[1].astype(int); K = pd.Series(ok.k.values, st); R = pd.Series((ok.final >= ok.k).values, st)
F = pd.read_pickle(W + "Fall.pkl"); F = F[(F.series == "5m")][["ts", "start", "secs_left", "spot", "spot_lead", "b1p", "a1p", "b1s", "a1s"]].copy(); F["k"] = F.start.map(K); F["w"] = F.start.map(R); F = F.dropna(subset=["k", "w", "spot"]).sort_values(["start", "ts"]).drop_duplicates(["start", "ts"])
F["sec"] = 300 - F.secs_left
def book(F):
    F["lead"] = 1e4 * np.log(F.spot / F.k); up = F.lead > 0; F["ask"] = np.where(up, F.a1p, 1 - F.b1p); F["bid"] = np.where(up, F.b1p, 1 - F.a1p); F["size"] = np.where(up, F.a1s, F.b1s); F["win"] = (F.w.astype(bool) == up).astype(float)
    g = F.groupby("start"); F["nask"] = g.ask.shift(-1); F["nside"] = g.lead.shift(-1); F.loc[np.sign(F.nside) != np.sign(F.lead), "nask"] = 1 - F.groupby("start").bid.shift(-1)
    return F
F = book(F)
G = pd.read_pickle("/home/user/faudit/safe/G.pkl")
def stats(x, col, rate=None):
    r = x.win - x[col] - (x.rate if rate is None else rate) * x[col] * (1 - x[col]); r = r.dropna(); c = x.loc[r.index, col]
    return f"{len(r):5d} buys, won {x.win[r.index].mean():6.1%} at {c.mean():.3f}: {100*r.mean():+5.2f}c ({100*r.sum()/c.sum():+5.1f}%, t {r.mean()/r.std()*len(r)**.5:+.1f})" if len(r) > 3 else f"{len(r)} buys"
def rule(X, lead, lo, hi, amin, amax):
    m = (X.sec >= lo) & (X.sec <= hi) & (X.lead.abs() >= lead) & (X.ask >= amin) & (X.ask <= amax) & (X.ask > .5); return X[m].groupby("start").head(1)
F["rate"] = FEE
if "lead" not in G: 
    G["lead"] = np.nan
G = None if False else G
if __name__ == "__main__":
    print("ours, 17-21 Dec (NEX):", F.start.nunique(), "windows")
    for lead in (3, 5, 7, 10):
        for lo, hi in ((180, 239), (240, 280)):
            for a in ((.6, .9), (.9, .97)):
                x = rule(F, lead, lo, hi, *a); print(f"lead>={lead:2d}bp {lo}-{hi}s ask {a[0]:.2f}-{a[1]:.2f} | same second {stats(x,'ask')} | a second later {stats(x[x.nask<=a[1]+.02],'nask')}")
