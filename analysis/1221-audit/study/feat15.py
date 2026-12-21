"""What do the wrong windows have in common? First second with z >= 1.5 (10-240 s left), all of 14-21 Dec, wrong rate by thirds of each feature."""
import numpy as np, pandas as pd, sys
sys.path.insert(0,"/home/user/audit/work"); import altz, fair01
spot,tw,bi,T=altz.load_btc(); s0=int(max(spot.index.min(),bi.index.min())); s1=int(min(spot.index.max(),bi.index.max()))
cl=spot.reindex(range(s0,s1+1)).ffill(limit=10).values; b=bi.reindex(range(s0,s1+1)).ffill(limit=10).values; lx=np.log(cl); lb=np.log(b)
r1,r10,r90=altz.rv(lx,1,60),altz.rv(lx,10,300),altz.rv(lx,10,5400); b10=altz.rv(lb,1,10); b60=altz.rv(lb,1,60); b300=altz.rv(lb,1,300); b54=altz.rv(lb,1,5400)
Q=altz.build(spot,tw,bi); Q=Q[Q.agree&(Q.left<=240)&(Q.left>=10)].sort_values(["start","sec"]); X=Q[Q.z.abs()>=1.5].drop_duplicates("start").copy(); i=X.sec.values-s0; sg=np.sign(X.z.values)
X["wrong"]=((X.z>0)!=(X.up==1)); v=np.exp(-3.22+.24*np.log(r1)+.30*np.log(r10)+.26*np.log(r90))[i-2]
X["vol now / vol 90 min (chainlink)"]=r1[i-2]/r90[i-2]; X["vol 5 min / 90 min"]=r10[i-2]/r90[i-2]; X["vol level 90 min"]=r90[i-2]; X["binance vol 10 s / 5 min"]=b10[i-1]/b300[i-1]; X["binance vol 60 s / 5 min"]=b60[i-1]/b300[i-1]; X["binance vol 5 min / 90 min"]=b300[i-1]/b54[i-1]
for k in (5,10,30,60,120): X[f"move {k}s toward leader, sd"]=sg*(lb[i-1]-lb[i-1-k])/np.sqrt(v*k)
X["binance ahead of chainlink, bp"]=1e4*sg*((b[i-1]-cl[i-2])/cl[i-2]-pd.Series(np.log(cl/b)).ewm(alpha=.05).mean().values[i-2]*-1)
X["seconds left"]=X.left; X["distance bp"]=X.bp.abs()
hi=np.array([np.nanmax(b[j-300:j]) for j in i]); lo=np.array([np.nanmin(b[j-300:j]) for j in i]); X["range 5 min, bp"]=1e4*(hi/lo-1); K=np.array([tw[s] for s in X.start]); 
X["crossings of K in 5 min"]=[int((np.diff(np.sign(b[j-240:j]-k))!=0).sum()) for j,k in zip(i,K)]
X["per"]=np.where(X.start<1797524000,"P0",np.where(X.start<1797670800,"P1","P2")); print(len(X),"windows, wrong",int(X.wrong.sum()))
for c in [c for c in X.columns if c not in ("start","sec","left","z","agree","up","e","bp","wrong","per")]:
    q=pd.qcut(X[c].rank(method="first"),4,labels=False); g=X.groupby(q).wrong; s=" ".join(f"{int(a)}/{n}" for a,n in zip(g.sum(),g.size())); w,r=X[c][X.wrong],X[c][~X.wrong]; from scipy.stats import mannwhitneyu as mw; p=mw(w.dropna(),r.dropna()).pvalue
    print(f"{c:36s} wrong by quarter {s}  p={p:.3f}  median wrong {w.median():.3g} right {r.median():.3g}")
X.to_pickle("/tmp/X15.pkl")
