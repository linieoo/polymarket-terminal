import pandas as pd, numpy as np
from math import erf
F = pd.read_pickle("F1.pkl")
k = F.dropna(subset=["k_official"]).groupby("start").k_official.last()
F["final"] = F.start.map(lambda s: k.get(s + 300, np.nan)); F["K"] = F.start.map(k)
G = F.dropna(subset=["final", "mean", "sd", "up_mid", "spot_lead", "k", "up_ask_px", "down_ask_px"]).copy()
G["win"] = (G.winner == "Up").astype(int)
cdf = np.vectorize(lambda x: 0.5 * (1 + erf(x / 2 ** 0.5)))
lg = lambda p: np.log(p / (1 - p)); sg = lambda x: 1 / (1 + np.exp(-x)); eps = 2e-3
m = np.clip(G.up_mid.values, eps, 1 - eps)
op = np.clip((G.secs_left + 1.5) / 60, 0, 1)
G["mean2"] = G["mean"] + op * (G.spot_lead - G.spot)
sd2 = G.sd * np.sqrt((5e-5) ** 2 + 0.5 * G.sigma ** 2) / G.sigma
G["pv2"] = np.clip(cdf(((G.mean2 - G.k) / sd2).values), eps, 1 - eps)
G["pv1"] = np.clip(G.p_model.values, eps, 1 - eps)
fee = lambda a: 0.05 * a * (1 - a)
def sim(p, thr, lo=0.03, hi=0.97, tmin=5, tmax=300, max_per_win=3, gap=20):
    """flat $ per buy; at most max_per_win buys a window, gap seconds apart"""
    ua, da = G.up_ask_px.values, G.down_ask_px.values
    eu = p - ua - fee(ua); ed = (1 - p) - da - fee(da)
    side = eu >= ed
    e = np.where(side, eu, ed); a = np.where(side, ua, da)
    ok = (e >= thr) & (a >= lo) & (a <= hi) & (G.secs_left.values >= tmin) & (G.secs_left.values <= tmax)
    idx = np.nonzero(ok)[0]
    st = G.start.values; ts = G.ts.values; w = G.win.values
    last = {}; cnt = {}; out = []
    for i in idx:
        s = st[i]
        if cnt.get(s, 0) >= max_per_win or ts[i] - last.get(s, -1e18) < gap * 1000: continue
        cnt[s] = cnt.get(s, 0) + 1; last[s] = ts[i]
        won = w[i] if side[i] else 1 - w[i]
        out.append((s, won / a[i] - 1 - 0.05 * (1 - a[i]), a[i], won, e[i]))
    if not out: return "none"
    o = np.array(out); 
    d = pd.DataFrame(o, columns=["s", "r", "a", "won", "e"]); ws = d.groupby("s").r.sum()
    return f"n {len(d):4d} win {len(ws):3d} ret/buy {d.r.mean():+.3f} won {d.won.mean():.3f} ask {d.a.mean():.3f} edge {d.e.mean():.3f} t {ws.mean() / (ws.std() / len(ws) ** .5):+.2f}"
for nm, p in (("v1 pooled .5", sg(.5 * lg(m) + .5 * lg(G.pv1.values))), ("v2 pooled .5", sg(.5 * lg(m) + .5 * lg(G.pv2.values))), ("v2 alone", G.pv2.values)):
    for thr in (0.0, 0.01, 0.02, 0.03, 0.05):
        print(nm, thr, sim(p, thr))
