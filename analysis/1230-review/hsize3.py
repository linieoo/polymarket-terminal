"""h3b: the stake follows the gap?  Every rule on the same past trades, scaled to the same daily swings so that only the shape of the stake counts."""
import sys, numpy as np, pandas as pd
from hgap import A, ok
RULES = {}
def first(X, usd):  # one buy a window at its first print
    x = X.groupby("market").head(1); return x, usd(x)
def topup(X, usd, least=20.):
    """buys more whenever the stake that fits the gap of the moment is larger than what the window already holds; same side only"""
    out_i, out_u = [], []; u = usd(X).values; mk, yes = X.market.values, X.yes.values; cur = None
    for i in range(len(X)):
        if mk[i] != cur: cur, side, held = mk[i], yes[i], 0.
        if yes[i] != side: continue
        add = u[i] - held
        if add >= least or held == 0 and add >= 5: out_i.append(i); out_u.append(add); held += add
    return X.iloc[out_i], pd.Series(out_u, index=X.index[out_i])
flat = lambda n: lambda x: pd.Series(float(n), index=x.index)
kelly = lambda k: lambda x: np.minimum(k * 1000 * x.edge / (1 - x.q), 250.)
line = lambda e0, e1, top=250.: lambda x: top * np.clip((x.edge - e0) / (e1 - e0), 0, 1)
steps = lambda x: pd.Series(np.select([x.edge < .03, x.edge < .05], [50., 125.], 250.), index=x.index)
R = {"h3b: $250 from 2c": (2, first, flat(250)), "$250 from 3c": (3, first, flat(250)), "$250 from 4c": (4, first, flat(250)), "$250 from 5c": (5, first, flat(250)),
     "first buy, stake by gap 50/125/250": (2, first, steps), "first buy, stake 0 at 1c .. 250 at 6c": (2, first, line(.01, .06)), "first buy, quarter Kelly": (2, first, kelly(.25)), "h9: quarter Kelly from 5c": (5, first, kelly(.25)),
     "tops up, 50/125/250": (2, topup, steps), "tops up, 0 at 1c .. 250 at 6c": (2, topup, line(.01, .06)), "tops up, 0 at 1c .. 250 at 8c": (2, topup, line(.01, .08)), "tops up, quarter Kelly": (2, topup, kelly(.25)), "tops up, half Kelly": (2, topup, kelly(.5)), "tops up, quarter Kelly from 3c": (3, topup, kelly(.25)), "tops up, quarter Kelly from 5c": (5, topup, kelly(.25))}
def result(L, age, rule, l0=7):
    m, how, usd = R[rule]; X = ok(L[age], l0=l0, m=m / 100); x, u = how(X, usd); days = (L[1]["T"].max() - L[1]["T"].min()) / 86400; d = (x["T"] // 86400).astype(int)
    h = (x.ret - .91 * (x.ret - x.hret)) / x.q * u; r = x.ret / x.q * u; allday = range(int(L[1]["T"].min() // 86400), int(L[1]["T"].max() // 86400) + 1); H = h.groupby(d).sum().reindex(allday, fill_value=0.); Z = r.groupby(d).sum().reindex(allday, fill_value=0.); return x, u, H, Z
if __name__ == "__main__":
    for name, L in A.items():
        print("===", name)
        for rule in R:
            row = []
            for age in (1, 3):
                x, u, H, Z = result(L, age, rule); k = 100 / Z.std(); c = Z.cumsum(); dd = (c.cummax() - c).max(); row.append(f"${u.sum() / x.market.nunique():4.0f} a window, hedged {100 * H.sum() / u.sum():+5.1f}% of the money, ${H.mean():+6.1f} a day (t {H.mean() / H.std() * len(H) ** .5:+.1f}); raw ${Z.mean():+6.1f}, swing ${Z.std():4.0f}, at $100 swing: ${H.mean() * k:+5.1f} a day, deepest fall ${dd * k:4.0f}")
            print(f"{rule:40s} {row[0]}\n{'':34s}3 s old {row[1]}")
