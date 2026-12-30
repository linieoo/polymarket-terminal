"""Candidates for the ten best: result by independent end, t, days up, share of the best end, hedged where a coin decides."""
import pandas as pd, numpy as np, sys
P = pd.read_pickle("all.pkl"); P["day"] = pd.to_datetime(P.tc - 5 * 3600, unit="s").dt.strftime("%m-%d")
rows = []
for b, g in P[~P.open].groupby("bot"):
    e = g.groupby("e").pnl.sum(); s = g.cost.sum() + g.fee.sum(); d = g.groupby("day").pnl.sum()
    if len(e) < 5: continue
    c = e.sort_index().cumsum(); fall = (c.cummax().clip(lower=0) - c).max(); best = e.max()
    rows.append(dict(bot=b, svc=g.svc.iloc[-1], bets=len(g), ends=len(e), won=round(100 * (e > 0).mean()), staked=round(s), pnl=round(e.sum()), pct=round(100 * e.sum() / s, 1), t=round(e.sum() / np.sqrt((e ** 2).sum()), 1), tday=round(d.sum() / np.sqrt((d ** 2).sum()), 1) if len(d) > 2 else None, days=f"{(d > 0).sum()}/{len(d)}", fall=round(fall), best=round(best), nobest=round(e.sum() - best), last=" ".join(f"{x:+.0f}" for x in d.tail(9))))
T = pd.DataFrame(rows).sort_values(["svc", "pnl"], ascending=[True, False]); pd.set_option("display.width", 260)
for s, g in T.groupby("svc"): print("==", s); print(g.drop(columns="svc").head(14).to_string(index=False))
