import pickle,glob,pandas as pd,numpy as np
P=[pickle.load(open(p,"rb")) for p in sorted(glob.glob("/tmp/stop_?.pkl"))]
print("windows",sum(p["n"] for p in P))
for k in P[0]:
    if k in("n","nu"): continue
    X=pd.concat([p[k] for p in P]); L=X[X.won==0]; Wn=X[X.won==1]; s=Wn[Wn.sold>0]; H=X.pnl/X.cost
    print(f"{k:24s} buys {len(X)} wrong {len(L)}: loss each {100*(L.pnl/L.cost).mean():+.0f}% | right ones sold too early {len(s)} costing {100*(s.pnl/s.cost).mean() if len(s) else 0:+.0f}% each | total {100*X.pnl.sum()/X.cost.sum():+.2f}% per buy, worst {100*H.min():+.0f}%")
