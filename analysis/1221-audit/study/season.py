"""Is the corrected model's spread right at every hour of the day? Mean squared standardised error by UTC hour, weekdays and weekend apart."""
import numpy as np, pandas as pd, sys
sys.path.insert(0,"/home/user/audit/work"); import altz
R=pd.read_pickle("/home/user/audit/work/R.pkl"); R=R[R.len==300]; print(R.columns.tolist())
spot,tw,bi,T=altz.load_btc(); Q=altz.build(spot,tw,bi); Q=Q[(Q.sec%10==0)&(Q.left>=20)]; Q["h"]=(Q.start%86400)//3600; Q["wd"]=pd.to_datetime(Q.start,unit="s").dt.dayofweek<5; Q["e2"]=Q.e**2; Q["big"]=(Q.e.abs()>2)
print("windows",Q.start.nunique(),"overall mean e2",round(Q.e2.mean(),2),"P(|e|>2)",round(Q.big.mean(),4))
def tab(q,nm):
    w=q.groupby(["h","start"]).agg(e2=("e2","mean"),big=("big","mean")).reset_index(); g=w.groupby("h").agg(n=("e2","size"),e2=("e2","mean"),med=("e2","median"),big=("big","mean")); print(nm); print("  hour "+" ".join(f"{h:5d}" for h in g.index)); print("  n    "+" ".join(f"{v:5d}" for v in g.n)); print("  e2   "+" ".join(f"{v:5.2f}" for v in g.e2)); print("  med  "+" ".join(f"{v:5.2f}" for v in g.med)); print("  >2sd "+" ".join(f"{100*v:5.1f}" for v in g.big))
tab(Q[Q.wd],"weekdays"); tab(Q[~Q.wd],"weekend")
for nm,k in (("weekday 13:15-17:00",Q.wd&(Q.start%86400).between(13.25*3600,17*3600-1)),("weekday 14:15-15:00",Q.wd&(Q.start%86400).between(14.25*3600,15*3600-1)),("weekday rest",Q.wd&~(Q.start%86400).between(13.25*3600,17*3600-1)),("weekend",~Q.wd)):
    q=Q[k]; w=q.groupby("start").agg(e2=("e2","mean"),big=("big","mean")); print(f"{nm}: {len(w)} windows, e2 {w.e2.mean():.2f} +- {w.e2.std()/len(w)**.5:.2f}, |e|>2: {100*w.big.mean():.1f}%, by left:",{f"{a}-{b}":round(q[q.left.between(a,b)].e2.mean(),2) for a,b in ((20,60),(61,120),(121,240))})
Q.to_pickle("/tmp/Q.pkl")
