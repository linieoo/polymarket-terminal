"""One balance for the growing bet in the other coins' hourly windows and the 4-hour windows of all coins: how much of Kelly, how much on one end?  Past trades 7 Oct-17 Nov, price 1 s old; 0.3 s later is not simulated."""
import numpy as np, pandas as pd, itertools
D = "/home/user/audit/slow/"; P = lambda f, i=1: pd.read_pickle(D + f + ".pkl")[i]
def take(a, l0, l1, m, n): a = a[(a.left >= l0) & (a.left <= l1) & (a.f >= .5) & (a.q >= .5) & (a.q <= .97) & (a.edge >= m) & (a.edge < .15) & (a["size"] * a.q >= 5) & (a.ts >= 1791331200)].copy(); a["k"] = n; a["h"] = a.ret - .91 * (a.ret - a.hret); return a[["k", "market", "ts", "yes", "q", "size", "T", "edge", "ret", "h", "left"]]
def book(m, hours, four):
    X = []
    for c, f in (("eth", "oos-h-eth"), ("sol", "win-h-sol"), ("xrp", "win-h-xrp")) if hours else (): X.append(take(P(f), 4, hours, m, c + "1h"))
    for c in four: X.append(take(P("win-f-" + c), 4, 240, m, c + "4h"))
    return pd.concat(X).sort_values("ts", kind="stable")
def run(X, part, cap, all_end, start=1000.):
    bal, held, ends, W = start, {}, {}, []; hb = 0.; fin = []
    for r in X.itertuples():
        for T in [t for t in ends if t <= r.ts]:
            v = ends.pop(T); bal += sum(u + p for u, p, h in v); fin.append((T, sum(u for u, p, h in v), sum(p for u, p, h in v), sum(h for u, p, h in v), bal))
            for k in [k for k in held if held[k][2] == T]: held.pop(k)
        owns = bal + sum(u for v in ends.values() for u, _, _ in v); side, have, _ = held.get(r.market, (r.yes, 0., r.T))
        if side != r.yes: continue
        usd = min(cap, part * r.edge / (1 - r.q) * owns) - have; usd = min(usd, all_end * owns / 1000 - sum(u for u, _, _ in ends.get(r.T, [])), bal, r.size * r.q * 3)
        if usd < (20 if have else 5 * r.q): continue
        bal -= usd; held[r.market] = (side, have + usd, r.T); ends.setdefault(r.T, []).append((usd, usd / r.q * r.ret, usd / r.q * r.h))
    for T, v in ends.items(): bal += sum(u + p for u, p, h in v); fin.append((T, sum(u for u, p, h in v), sum(p for u, p, h in v), sum(h for u, p, h in v), bal))
    F = pd.DataFrame(fin, columns="T u p h bal".split()).sort_values("T"); d = (F["T"] // 86400).astype(int); n = d.nunique(); g = F.groupby(d); H, R = g.h.sum(), g.p.sum(); eq = np.r_[start, F.bal]; dd = (1 - eq / np.maximum.accumulate(eq)).max()
    return f"{len(F):4d} ends, ${F.u.sum() / n:4.0f} a day, hedged {100 * F.h.sum() / F.u.sum():+5.1f}% (t {H.mean() / H.std() * n ** .5:+.1f}), raw {100 * F.p.sum() / F.u.sum():+5.1f}% (t {R.mean() / R.std() * n ** .5:+.1f}), $1000 -> {F.bal.iloc[-1]:6.0f} in {n} days, deepest fall {dd:.0%}, worst day {R.min():+.0f}"
if __name__ == "__main__":
    for m in (.02, .03, .05):
        for name, h, four in (("1h of eth sol xrp", 40, ()), ("4h of btc sol xrp", 0, ("btc", "sol", "xrp")), ("both", 40, ("btc", "sol", "xrp")), ("both, eth 4h too", 40, ("btc", "eth", "sol", "xrp"))):
            X = book(m, h, four); print(f"{100 * m:.0f}c+ {name:20} quarter Kelly, no cap on an end: {run(X, .25, 250, 1e9)}")
    X = book(.03, 40, ("btc", "eth", "sol", "xrp"))
    for part, ae in itertools.product((.1, .15, .25), (150, 250, 400)): print(f"3c+ all, {part} Kelly, at most ${ae} of $1,000 on one end: {run(X, part, 250, ae)}")
