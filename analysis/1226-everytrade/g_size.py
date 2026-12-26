"""How big should a buy of the g rule be?  Balance after two weeks of random days, for flat dollars and for parts of Kelly, a losing buy costs all of it (89% on past trades, sold early).  python g_size.py own|f6|past"""
import sys, numpy as np, pandas as pd
which = sys.argv[1]; G = {}; fee = lambda p: .05 * p * (1 - p)
if which == "past":
    sys.path[:0] = ["/home/user/ad/analysis/1221-night", "/home/user/audit/scripts"]; sys.argv = ["x"]
    import sixwk as s
    X, W, Z, Ls = s.prep("5m", 300)
    for m in (None, .02, .03):
        P = s.rule(X, W, Z, Ls, "", lag=2, edge=m, tops=(.95, .98, .98)); w = 1 - s.wrong(P.z.values, P.left.values + 2); G[m] = pd.DataFrame({"start": P.start.values, "q": P.q.values, "won": P.won.values, "e": w - P.q.values - fee(P.q.values)})
else:
    src = open("g_feat.py" if which == "own" else "g_f6.py").read()
    if which == "own":
        a = src.index("    for m in (None, 0, .01"); sys.argv = ["x"]; exec(src[:a]); lateq = lambda b0, m: (b0[b0.nextok & (b0.askn <= np.minimum(.98, b0.w - (m or 0) - fee(b0.ask)) + 1e-9)], "askn"); B = X; US = B.us; AZ = B.az
    else:
        a = src.index("for m in (None,.01"); exec(src[:a]); lateq = lambda b0, m: (b0[b0.nx <= np.minimum(.98, b0.w - (m or 0) - fee(b0.ask)) + 1e-9], "nx"); B = F
    for m in (None, .02, .03):
        b0 = B[(B.az >= Z95) & (B.ask >= .8) & (B.ask <= .98) & B.secs_left.between(10, 240) & ~B.us & ((B.me >= m) if m is not None else True)]; b, c = lateq(b0, m); b = b.drop_duplicates("start"); G[m] = pd.DataFrame({"start": b.start.values, "q": b[c].values, "won": b.won.values, "e": b.w.values - b[c].values - fee(b[c].values)})
loss = .89 if which == "past" else 1.; rng = np.random.default_rng(4)
def run(R, E, Q, kind, cap):
    bal = low = peak = 1000.; dd = 0.
    for r, e, q in zip(R, E, Q):
        usd = min(cap, (kind if kind > 1 else kind * max(e, 0) / (1 - q) * bal), .98 * bal)
        if usd < 5: continue
        bal += usd * r; low = min(low, bal); peak = max(peak, bal); dd = max(dd, 1 - bal / peak)
    return bal, low, dd
for m, P in G.items():
    P["r"] = np.where(P.won > 0, 1 - P.q - fee(P.q), -loss * P.q - fee(P.q)) / P.q; P["d"] = P.start // 86400; D = [g for _, g in P.groupby("d")]; n = len(P)
    print(f"\n{which}: margin {m}: {n} buys in {len(D)} days, at {100 * P.q.mean():.1f}c, lost {int((P.won == 0).sum())}, {100 * P.r.mean():+.2f}% a buy (t {P.r.mean() / P.r.std() * n ** .5:+.1f})")
    pick = [rng.choice(len(D), 14) for _ in range(300)]; A = [(g.r.values, g.e.values, g.q.values) for g in D]
    for kind, cap in ((50, 50), (100, 100), (250, 250), (.1, 250), (.15, 250), (.25, 250)):
        if m is None and kind < 1: continue
        z = np.array([run(*[np.concatenate([A[i][k] for i in p]) for k in range(3)], kind, cap) for p in pick]); one = run(P.r.values, P.e.values, P.q.values, kind, cap)
        use = np.mean([min(cap, kind if kind > 1 else kind * max(e, 0) / (1 - q) * 1000) for e, q in zip(P.e, P.q)])
        print(f"   {'$' + str(kind) if kind > 1 else str(kind) + ' Kelly':>10} (first buys ~${use:3.0f}): two weeks median {np.median(z[:, 0]):7.0f}, bad 5% {np.quantile(z[:, 0], .05):6.0f}, under $250 at some time {np.mean(z[:, 1] < 250):4.0%}, deepest fall {np.median(z[:, 2]):4.0%} | the days as they were {one[0]:6.0f}, least {one[1]:5.0f}")
