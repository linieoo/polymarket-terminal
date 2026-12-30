"""The live h bots' buys, without Bitcoin's own move counted from the look before / after the buy (10 s grid): what of the gap was real?"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/r30"); from hall import X as Y
A = pd.read_pickle("/home/user/r30/out/hb-1h.pkl").dropna(subset=["win"]).sort_values(["start", "ts"]); G = {s: g for s, g in A.groupby("start")}
out = []
for r in Y.itertuples():
    g = G.get(r.T)
    if g is None: continue
    t = g.ts.values; i = np.searchsorted(t, r.t)
    if i == 0 or i >= len(g) or t[i] - r.t > 15000 or r.t - t[i - 1] > 15000: continue
    a, b = g.iloc[i - 1], g.iloc[i]; sg = 1 if r.yes else -1; e = g.iloc[-1].h; raw = r.pnl / r.sh; f = lambda q: q.fu if r.yes else 1 - q.fu
    out.append((r.bot, r.T, r.gap, r.paid, raw, raw - sg * (e - a.h), raw - sg * (e - b.h), f(a) - r.paid, f(b) - r.paid, (r.T + 3600 - r.t / 1000) / 60, r.cost, r.pnl))
D = pd.DataFrame(out, columns="bot start gap paid raw hb ha fb fa left cost pnl".split()); D.to_pickle("/home/user/r30/out/hlive.pkl")
def show(x, n): k = len(x); s = lambda c: f"{100 * x[c].mean():+5.2f}c (t {x[c].mean() / x[c].std() * k ** .5:+.1f})"; print(f"  {n:24} {k:4} buys, gap {100 * x.gap.mean():4.1f}c, of it left 10 s later {100 * x.fa.mean():+5.1f}c | raw {s('raw')}, hedged from the look before {s('hb')}, after {s('ha')} | ${x.pnl.sum():+.0f}")
for bots, n in ((["h3b"], "h3b"), (["h9"], "h9"), (["h6"], "h6"), (["h3", "h4", "h5"], "older ones")):
    x = D[D.bot.isin(bots)].drop_duplicates(["start", "gap"]); show(x, n)
    for a, b in ((0, .03), (.03, .04), (.04, .05), (.05, .07), (.07, 1)):
        z = x[(x.gap >= a) & (x.gap < b)]
        if len(z) > 4: show(z, f"  gap {100 * a:.0f}-{100 * b:.0f}c")
x = D[D.bot == "h3b"]; print("h3b by minutes left")
for a, b in ((7, 15), (15, 25), (25, 35), (35, 45), (45, 50.1)): show(x[(x.left >= a) & (x.left < b)], f"  {a}-{b:.0f} min")
print("h3b by price")
for a, b in ((.5, .55), (.55, .6), (.6, .7), (.7, .8), (.8, .9), (.9, 1)): show(x[(x.paid >= a) & (x.paid < b)], f"  {a}-{b}")
