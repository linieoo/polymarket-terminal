import pickle,glob,pandas as pd,numpy as np
P=[pickle.load(open(p,"rb")) for p in sorted(glob.glob("/tmp/stop2_?.pkl"))]
for k in P[0]:
    if k=="n": continue
    X=pd.concat([p[k] for p in P]).sort_values("start"); L=X[X.won==0]; Wn=X[X.won==1]; s=Wn[Wn.sold>0]; H=X.pnl/X.cost; c=X.pnl.cumsum(); dd=(c.cummax().clip(lower=0)-c).max()
    print(f"{k:26s} {len(X)}b wrong {len(L)} at {100*(L.pnl/L.cost).mean():+.0f}% | right sold {len(s)} at {100*(s.pnl/s.cost).mean() if len(s) else 0:+.0f}% | {100*X.pnl.sum()/X.cost.sum():+.2f}%/buy sd {100*H.std():.1f}% worst {100*H.min():+.0f}% maxDD ${dd:.0f} total ${X.pnl.sum():+.0f}")
