"""where the thermometers' gain comes from: by airport, day, side, price and time before the next report"""
import pandas as pd, numpy as np, sys
o=pd.read_pickle("therm/bets.pkl"); names=list(dict.fromkeys(k[0] for k in o)); th=[n for n in names if n.startswith("thermo")][0]; ba=names[0]
for e in (.06,.08):
    T=o[th,"high",e]; B=o[ba,"high",e]; P=o["10 min early, no error","high",e]
    f=lambda x,k:x.groupby(k).pnl.sum()
    print(f"from {100*e:.0f}c by airport: "+" | ".join(f"{s}: {len(g)} bets ${g.pnl.sum():+.0f} (without {f(B,'st').get(s,0):+.0f}, no error {f(P,'st').get(s,0):+.0f})" for s,g in T.groupby("st")))
    print("   by day: "+" ".join(f"{str(d)[5:]}:{g.pnl.sum():+.0f}" for d,g in T.groupby("d"))+" | without: "+" ".join(f"{g.pnl.sum():+.0f}" for d,g in B.groupby("d")))
    print("   by side: "+" | ".join(f"{'Yes' if y else 'No'}: {len(g)} bets, paid {g.c.mean():.2f}, said {g.p.mean():.2f}, won {g.won.mean():.2f}, ${g.pnl.sum():+.0f}" for y,g in T.groupby("yes")))
    print("   by price: "+" | ".join(f"{k}: {len(g)}, won {g.won.mean():.2f}, ${g.pnl.sum():+.0f}" for k,g in T.groupby(pd.cut(T.c,[0,.1,.25,.5,.75,.97]),observed=True)))
    print("   by hour: "+" | ".join(f"{int(h)}h: {len(g)} ${g.pnl.sum():+.0f}" for h,g in T.groupby(T.h.astype(int))))
T=o[th,"high",.08].sort_values("pnl"); print(T[["st","d","h","mk","yes","c","p","won","pnl"]].tail(12).round(2).to_string()); print(T[["st","d","h","mk","yes","c","p","won","pnl"]].head(5).round(2).to_string())
