"""Balance after two weeks for h rules and stakes, windows of random days (both past periods), settled at the end of each window."""
import numpy as np, pandas as pd, sys
S = {"old": pd.read_pickle("/home/user/audit/slow/oos-h-btc.pkl")[1], "new": pd.read_pickle("/home/user/audit/slow/hc.pkl")[1]}
def buys(a, l0, l1, q0, q1, m, gap=300, nmax=1):
    X = a[(a.left >= l0) & (a.left <= l1) & (a.q >= q0) & (a.q <= q1) & (a.edge >= m) & (a.edge < .15) & (a["size"] * a.q >= 5)].sort_values(["T", "market", "ts"], kind="stable"); keep = np.zeros(len(X), bool); cur, last, n = None, 0, 0
    for i, (k, t) in enumerate(zip(X.market.values, X.ts.values)):
        if k != cur: cur, last, n = k, -1e12, 0
        if n < nmax and t >= last + gap: keep[i] = True; last = t; n += 1
    return X[keep]
def run(W, kind, cap):
    bal = low = peak = 1000.; dd = 0.
    for q, r, e in W:  # one window: arrays of its buys
        k = np.maximum(0, e / (1 - q)); usd = np.full(len(q), float(kind)) if not isinstance(kind, str) else float(kind[1:]) * k * bal
        usd = np.minimum(usd, cap); usd = usd * min(1, bal * .98 / usd.sum()) if usd.sum() > 0 else usd
        usd = np.where(usd < 5, 0, usd); bal += float((usd / q * r).sum()); low = min(low, bal); peak = max(peak, bal); dd = max(dd, 1 - bal / peak)
        if bal < 10: break
    return bal, low, dd
rng = np.random.default_rng(3)
for name, rule, stakes in (("h3 (2c+, one buy)", (7, 50, .5, .98, .02), [(50, 250), (250, 250), ("k.25", 250), ("k.5", 250)]), ("h6 (5c+, up to 5 buys)", (4, 50, .5, .98, .05, 300, 5), [(40, 250), (100, 250), ("k.1", 250), ("k.2", 250), ("k.3", 250)]), ("5c+, one buy", (4, 50, .5, .98, .05), [(100, 250), ("k.25", 250), ("k.5", 250), ("k.5", 500)]), ("3c+, up to 5 buys", (4, 50, .5, .98, .03, 300, 5), [(20, 250), ("k.1", 250), ("k.2", 250)])):
    for s, a in S.items():
        X = buys(a, *rule); byday = {}
        for (T, m), g in X.groupby(["T", "market"]): byday.setdefault(int(T) // 86400, []).append((g.q.values, g.ret.values, g.edge.values))
        hed = {}
        for (T, m), g in X.groupby(["T", "market"]): hed.setdefault(int(T) // 86400, []).append((g.q.values, (g.ret - .91 * (g.ret - g.hret)).values, g.edge.values))
        days = list(byday); pick = [rng.choice(len(days), 14) for _ in range(400)]
        for kind, cap in stakes:
            r = np.array([run([w for d in p for w in byday[days[d]]], kind, cap) for p in pick]); one = run([w for d in days for w in byday[d]], kind, cap)
            print(f"{name:24} {s} {len(X) / len(days):4.1f} buys a day, stake {str(kind):>5}: two weeks median {np.median(r[:, 0]):6.0f}  bad 5% {np.quantile(r[:, 0], .05):6.0f}  good 5% {np.quantile(r[:, 0], .95):7.0f}  ruin (<$250) {np.mean(r[:, 1] < 250):4.0%}  fall {np.median(r[:, 2]):4.0%} | whole period {one[0]:8.0f}, lowest {one[1]:5.0f}, fall {one[2]:4.0%}")
