"""Do h3b's rule and g8b's rule have opposite hours or days?  1 Nov - 14 Dec, prices real takers paid."""
import numpy as np, pandas as pd, sys, time
t0 = time.time(); sys.path[:0] = ["/home/user/ad/analysis/1230-review", "/home/user/ad/analysis/1221-night", "/home/user/audit/scripts"]; sys.argv = ["x", "5m"]
from hgap import A, ok, hedged
import sixwk as s
from scipy.stats import spearmanr
X, W, Z, Ls = s.prep("5m", 300); p = s.rule(X, W, Z, Ls, "", lag=1, tops=(.95, .98, .98)); fee = .05 * p.q * (1 - p.q); p["ret"] = np.where(p.won > 0, 1 - p.q - fee, -.89 * p.q - fee) / p.q; p["hr"] = p.start // 3600 * 3600
h = pd.concat([ok(L[1]).groupby("market").head(1) for L in A.values()]); h["hr"] = h["T"].astype(int) - 3600; h["r"] = h.ret / h.q
G = p.groupby("hr").ret.agg(["sum", "size"]); J = h.set_index("hr").r.to_frame("h").join(G, how="inner"); print(len(J), "hours with both, link by the hour", round(np.corrcoef(J.h, J["sum"])[0, 1], 3), "rank", [round(v, 3) for v in spearmanr(J.h, J["sum"])])
for n in (24, 12, 6):
    D = J.assign(d=(J.index - 18000) // (3600 * n)).groupby("d")[["h", "sum"]].sum(); r = spearmanr(D.h, D["sum"]); print(f"by {n} hours: {len(D)} blocks, link {np.corrcoef(D.h, D['sum'])[0, 1]:+.3f}, rank {r[0]:+.3f} (p {r[1]:.2f})")
D = J.assign(d=(J.index - 18000) // 86400).groupby("d")[["h", "sum"]].sum(); a = 250 * D; print("days with h under -500 and g over +0:", ((a.h < -500) & (a["sum"] > 0)).sum(), "of", (a.h < -500).sum(), "days with h under -500; all days", len(a), "| h day sd at $250:", round(a.h.std()), "worst", a.h.nsmallest(5).round().tolist())
R = a.h.rolling(2).sum(); print("two days in a row at $250 flat: share under -1000:", round((R < -1000).mean(), 3), "worst", R.nsmallest(5).round().tolist())
