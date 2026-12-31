"""h3b's, h10's, h9's and h11's sizing on past trades (1 Sep - 20 Dec), when every share costs 0 to 3c more than on paper."""
import sys, io, contextlib, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/ad/analysis/1230-review")
with contextlib.redirect_stdout(io.StringIO()):
    from hgap import A, ok
    from hsize3 import first, topup, flat, kelly
C = {"h3b: $250 flat, 2c+": (first, flat(250), .02), "h10: quarter Kelly, tops up, 2c+": (topup, kelly(.25), .02), "h9: quarter Kelly, one buy, 5c+": (first, kelly(.25), .05), "h11: quarter Kelly, tops up, 5c+": (topup, kelly(.25), .05)}
for n, (how, usd, m) in C.items():
    o = []
    for dear in (0, .01, .02, .03, .04):
        u = w = 0; W = []
        for L in A.values():
            x, d = how(ok(L[1], m=m), usd); r = (x.ret - dear) / x.q * d; W.append(r.groupby(x["T"]).sum()); u += d.sum()
        W = pd.concat(W); o.append(f"{100 * W.sum() / u:+.1f}% (t {W.sum() / np.sqrt((W ** 2).sum()):+.1f})")
    print(f"{n:34} {len(W)} hours, dearer by 0/1/2/3/4c:", "  ".join(o))
print("-- the real rules")
def rule(L, late, early=.05, cut=40): x = ok(L[1], m=late); return x[(x.left <= cut) | (x.edge >= early)]
n4 = None
for name, how, usd, f in (("h11 as it runs: 5c+, from 40 min on 2c+", topup, kelly(.25), lambda L: rule(L, .02)), ("h10 as it runs", topup, kelly(.25), lambda L: ok(L[1], m=.02)), ("h9 as it runs", first, kelly(.25), lambda L: ok(L[1], m=.05)), ("h11's sizing, always 5c+", topup, kelly(.25), lambda L: ok(L[1], m=.05)), ("h11's sizing, 5c+, from 40 min on 3c+", topup, kelly(.25), lambda L: rule(L, .03))):
    o = []
    for dear in (0, .01, .02, .03):
        u, W = 0, []
        for L in A.values(): x, d = how(f(L), usd); W.append(((x.ret - dear) / x.q * d).groupby(x["T"]).sum()); u += d.sum()
        W = pd.concat(W); o.append(f"{100 * W.sum() / u:+.1f}% (t {W.sum() / np.sqrt((W ** 2).sum()):+.1f})")
    print(f"{name:42} {len(W)} hours, 0/1/2/3c dearer:", "  ".join(o))
sys.path.insert(0, "/home/user/r32"); sys.argv = ["x"]
with contextlib.redirect_stdout(io.StringIO()): import pastrisk as pr
n = pr.n; o = []
for dear in (0, .01, .02, .03): r = n.won - n.q - dear - .01 * n.q * (1 - n.q); w = r.groupby(n["T"]).sum(); o.append(f"{100 * r.sum() / (n.q + dear).sum():+.1f}% (t {w.sum() / np.sqrt((w ** 2).sum()):+.1f})")
print(f"{'v4b, 5 shares a buy':42} {n['T'].nunique()} noons, {len(n)} buys, 0/1/2/3c dearer:", "  ".join(o))
