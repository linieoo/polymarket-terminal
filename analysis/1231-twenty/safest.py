"""Every steady bot with the exchange's smallest order (5 shares) instead of its own size: what does it risk, what does it bring, how much money keeps it alive?
safest.py POS.pkl   (positions of all bots; what ends together is ONE bet)"""
import sys, numpy as np, pandas as pd
P = pd.read_pickle(sys.argv[1]); P = P[~P.open & (P.sh > 0)].copy(); P["paid"] = P.cost / P.sh; P["u"] = P.pnl / P.sh  # result a share bought, sales and fees included
P["end"] = np.where(P.svc.eq("fast"), P.e, P.tc); P["end"] = P.end.fillna(P.t0 / 1000); rng = np.random.default_rng(2); NOW = P.t0.max() / 1000; out = []
for b, x in P.groupby("bot"):
    if len(x) < 12: continue
    days = (x.t0.max() - x.t0.min()) / 864e5
    if x.t0.max() / 1000 < NOW - 2 * 86400 or days < .7: continue
    lots = np.maximum(1, np.minimum(x.n, 1)); x = x.assign(r5=5 * x.u, c5=5 * x.paid, wv=5 * x.paid * (1 - x.paid), h=x.end // 3600 if x.svc.iloc[0] != "fast" or b[0] == "h" else x.end // 300)
    g = x.groupby("h").agg(r=("r5", "sum"), c=("c5", "sum"), wv=("wv", "sum"), t=("t0", "min")).sort_values("t"); r = g.r.values; n = len(g); t = r.mean() / r.std() * n ** .5 if r.std() else 0
    e = np.cumsum(r); fall = (np.maximum.accumulate(np.r_[0, e])[1:] - e).max(); per14 = n / days * 13; k = int(round(per14))
    def alive(start, shift):  # chance to fall to a quarter within 13 days, with the edge taken down by `shift` of itself
        q = r - shift * r.mean(); s = np.cumsum(rng.choice(q, (4000, max(1, k))), axis=1); return np.mean(s.min(axis=1) <= -.75 * start)
    out.append(dict(bot=b, svc=x.svc.iloc[0], days=round(days, 1), bets=n, a_day=round(n / days, 1), price=round(x.paid.mean(), 2), once=round(g.c.median(), 2), most=round(g.c.max(), 1), result=round(r.sum(), 1), t=round(t, 1), worst=round(r.min(), 1), fall=round(fall, 1), wv14=round(g.wv.sum() / days * 13), exp14=round(r.mean() * k, 1), broke20_as_paper=round(100 * alive(20, 0)), broke20_half=round(100 * alive(20, .5)), broke20_none=round(100 * alive(20, 1)), broke100_none=round(100 * alive(100, 1))))
D = pd.DataFrame(out); D = D[(D.result > 0)].sort_values("t", ascending=False); pd.set_option("display.width", 260, "display.max_columns", 30, "display.max_rows", 100); print(D.head(45).to_string(index=False)); D.to_pickle("out/safest.pkl")
