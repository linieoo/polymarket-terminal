"""Deployed safe bots at prices real takers paid 1-3 s after the signal, 14-21 Dec, losses at the size the order-book tapes showed"""
import sys,glob,pickle; sys.path.insert(0,"/home/user/audit/work"); sys.path.insert(0,"/home/user/polymarket-terminal/src")
import numpy as np, pandas as pd, altz, altz2
from polysim.strategy.bots import us_open
spot,tw,bi,T=altz.load_btc(); T0=pd.concat([altz.z_(p) for p in sorted(glob.glob("/home/user/audit/d/alts-p0/wt-btc-*.csv.zst"))]); T=pd.concat([T0,T]).drop_duplicates()
R=altz.build(spot,tw,bi,cadj=0.0); R=R[R.start.isin(set(T.start.unique()))]; print("windows",R.start.nunique(), "columns",list(R.columns))
if "sd" in R and "m" in R: pass
R=R[~R.start.map({s:us_open(int(s)) for s in R.start.unique()})]; print("without the US open",R.start.nunique())
B98=altz2.B[:2]; P0=1797524000; rows=[]
for nm,bd,a,b,h in (("g1",altz2.G1,20,120,0),("g2",altz2.G1,10,240,0),("g6",altz2.B,10,240,0),("g8",B98,10,240,0),("g7",B98,10,240,3)):
    y=altz2.paid(R,T,bd,a,b,hold=h,ex=False); win=1/y.p-1-.05*(1-y.p); y["r89"]=np.where(y.won==1,win,-.89); y["r100"]=np.where(y.won==1,win,-1); y["r55"]=np.where(y.won==1,win*(250/253)-.55*3/253,-.55)
    for lab,q in (("all",y),("14-17 Dec",y[y.start<P0]),("17-21 Dec",y[y.start>=P0])):
        w=int((q.won==0).sum()); t=lambda c:q[c].mean()/q[c].std()*len(q)**.5
        print(f"{nm:3s} {lab:10s} {len(q):4d} windows, wrong {w:2d} (1 in {len(q)/max(1,w):.0f}), paid {q.p.mean():.4f}, loss 89%: {100*q.r89.mean():+.2f}% t {t('r89'):.1f}; stop, loss 55%: {100*q.r55.mean():+.2f}% t {t('r55'):.1f}")
    rows.append(y.assign(bot=nm))
pd.concat(rows).to_pickle("/tmp/real_all.pkl")
