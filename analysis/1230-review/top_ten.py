import pandas as pd, numpy as np, sys, warnings; warnings.filterwarnings("ignore")
P = pd.read_pickle("all.pkl"); P = P[~P.open].copy(); P["day"] = pd.to_datetime(P.tc - 5 * 3600, unit="s").dt.strftime("%m-%d")
W = "h3b h9 h6 g8b g8 g10 g11 g1 g7 f4g f4e r13 r1 r19 r20 r18 v4b v12b v8w v26 v5h k11 k7 k10".split()
print(f"{'bot':5}{'bets':>5}{'ends':>5}{'perday':>7}{'won%':>5}{'price':>6}{'staked':>8}{'pnl':>6}{'%':>6}{'+-2se':>7}{'t':>5}{'avgwin':>7}{'avgloss':>8}{'medbet':>7}{'maxbet':>7}{'best':>6}{'worst':>6}{'days':>6}{'hold_h':>7}")
for b in W:
    g = P[P.bot == b]; c = g.cost + g.fee; e = g.groupby("e").pnl.sum(); d = g.groupby("day").pnl.sum(); s = c.sum(); span = (g.tc.max() - g.t0.min() / (1000 if g.t0.max() > 1e11 else 1)) / 86400
    w = g[g.pnl > 0].pnl; l = g[g.pnl <= 0].pnl; hold = np.median(g.tc - g.t0 / (1000 if g.t0.max() > 1e11 else 1)) / 3600
    print(f"{b:5}{len(g):5}{len(e):5}{len(g)/span:7.1f}{100*(g.pnl>0).mean():5.0f}{(g.cost.sum()/g.sh.sum()):6.2f}{s:8.0f}{e.sum():6.0f}{100*e.sum()/s:6.1f}{200*np.sqrt(((e-e.mean())**2).sum())/s:7.1f}{e.sum()/np.sqrt((e**2).sum()):5.1f}{w.mean():7.1f}{l.mean():8.1f}{c.median():7.0f}{c.max():7.0f}{e.max():6.0f}{e.min():6.0f}{(d>0).sum():3}/{len(d):<2}{hold:7.2f}")
