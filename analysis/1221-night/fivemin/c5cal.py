"""Said against happened for the Binance-seconds model of 5-minute windows, 1 Nov - 20 Dec (settled on Binance's own 60-second averages)"""
import sys; sys.path[:0]=["/home/user/audit/work"]; import numpy as np, pickle, os, c5, datetime as dt
u=lambda s:int(dt.datetime.fromisoformat(s+"T00:00:00+00:00").timestamp())
for coin in sys.argv[1:]:
    S=c5.Sec(coin); f=f"/home/user/audit/work/c5-{coin}.pkl"
    if not os.path.exists(f): pickle.dump(c5.fit(S,u("2026-10-01"),u("2026-11-01"))[0],open(f,"wb"))
    p=pickle.load(open(f,"rb")); s=np.arange(u("2026-11-01"),u("2026-12-20"),300); K=S.tw(s-S.t0); fin=S.tw(s+300-S.t0); up=fin>=K; print("==",coin,len(s),"windows")
    for left in (270,180,120,60,30):
        P,z,r=c5.fair(S,p,s,300,K,s+300-left,0,ebp=0.); q=np.maximum(P,1-P); ok=(P>=.5)==up; o=[]
        for a,c in ((.5,.6),(.6,.7),(.7,.8),(.8,.9),(.9,.96),(.96,1.01)): k=(q>=a)&(q<c); o.append(f"{q[k].mean():.3f}>{ok[k].mean():.3f}±{ok[k].std()/max(1,k.sum())**.5:.3f}")
        print(f" left {left:3d} "+"  ".join(o))
