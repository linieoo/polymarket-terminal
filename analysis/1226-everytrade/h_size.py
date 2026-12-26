"""How much to put on one hourly window: h3's rule on past trades, balance from $1,000.  First print per window with 2c+ under our price."""
import numpy as np, pandas as pd
rng = np.random.default_rng(1)
for name, f in (("Sep-17 Nov", "/home/user/audit/slow/oos-h-btc.pkl"), ("18 Nov-20 Dec", "/home/user/audit/slow/hc.pkl")):
    A = pd.read_pickle(f); out = []
    for age, a in enumerate(A):
        x = a[(a.left >= 7) & (a.left <= 50) & (a.q >= .5) & (a.q <= .98) & (a.edge >= .02) & (a.edge < .15) & (a["size"] * a.q >= 5)].sort_values(["market", "ts"], kind="stable").groupby("market").head(1).sort_values("ts")
        out.append(x)
    x = out[1]; days = (x["T"].max() - x["T"].min()) / 86400
    print(f"\n{name}: {len(x)} buys in {days:.0f} days, paid {x.q.mean():.3f}, won {x.won.mean():.3f}, {100 * (x.ret / x.q).mean():+.1f}% a buy raw, {100 * ((x.ret - .91 * (x.ret - x.hret)) / x.q).mean():+.1f}% without the coin's direction; mean edge {x.edge.mean():.3f}")
    def run(x, how, cap=250.):
        bal, low, peak, dd = 1000., 1000., 1000., 0.
        for q, r, e in zip(x.q.values, x.ret.values, x.edge.values):
            fair = q + e; k = max(0, (fair - q) / (1 - q))
            usd = {"fix250": 250., "fix100": 100., "fix50": 50., "kelly": k * bal, "half": .5 * k * bal, "quarter": .25 * k * bal, "5%": .05 * bal, "10%": .10 * bal}[how]
            usd = min(usd, cap, bal)
            if usd < 5: continue
            bal += usd / q * r; low = min(low, bal); peak = max(peak, bal); dd = max(dd, 1 - bal / peak)
        return bal, low, dd
    for how in ("fix50", "fix100", "fix250", "kelly", "half", "quarter", "5%", "10%"):
        a = run(x, how); B = []
        dd = x.groupby((x["T"] // 86400).astype(int))
        ks = list(dd.groups)
        for _ in range(300): B.append(run(pd.concat([dd.get_group(k) for k in rng.choice(ks, 14)]), how))
        B = np.array(B); print(f"  {how:8} end {a[0]:7.0f} lowest {a[1]:5.0f} deepest fall {a[2]:4.0%} | two weeks, days drawn at random: median {np.median(B[:, 0]):6.0f}, bad case (5%) {np.quantile(B[:, 0], .05):6.0f}, below $250 {np.mean(B[:, 1] < 250):4.0%}, median fall {np.median(B[:, 2]):4.0%}")
