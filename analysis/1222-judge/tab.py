import numpy as np, pandas as pd, sys
X = pd.read_pickle("/home/user/audit/judge/X.pkl"); 
if len(sys.argv) > 1 and sys.argv[1] == "nex2": pass
def ratio(num, den, cl):
    g = pd.DataFrame({"n": num, "d": den, "c": cl}).groupby("c").sum(); r = g.n.sum() / g.d.sum(); return r, np.sqrt(((g.n - r * g.d) ** 2).sum()) / g.d.sum()
rows = []
for b, x in X.groupby("bot"):
    x = x.dropna(subset=["rnd"]); 
    if len(x) < 25: continue
    cost = x.sh * (x.p + x.fee); cl = x.ser + x.start.astype(str)
    r, rs = ratio(x.sh * x.res, cost, cl); q, _ = ratio(x.sh * x.rnd, cost, cl); d, ds = ratio(x.sh * (x.res - x.rnd), cost, cl)
    out = [b, x.ser.iloc[0], len(x), cl.nunique(), cost.sum(), 100 * r, 100 * q, 100 * d, 100 * ds]
    for m in ("m1", "m5", "m15", "m30"):
        y = x.dropna(subset=[m]); u, us = ratio(y.sh * y[m], y.sh, (y.ser + y.start.astype(str))) if len(y) > 5 else (np.nan, np.nan); out += [100 * u] + ([100 * us] if m == "m5" else [])
    y = x.dropna(subset=["m5"]); out += [100 * (y.sh * y.m5).sum() / (y.sh * (y.p + y.fee)).sum(), (x.liq == "maker").mean()]
    rows.append(out)
T = pd.DataFrame(rows, columns="bot ser buys windows cost res% random% diff% ± m1 m5 ±5 m15 m30 m5% maker".split()).sort_values("m5%", ascending=False)
print(T.round({"cost": 0, "res%": 1, "random%": 1, "diff%": 1, "±": 1, "m1": 2, "m5": 2, "±5": 2, "m15": 2, "m30": 2, "m5%": 1, "maker": 2}).to_string(index=False))
