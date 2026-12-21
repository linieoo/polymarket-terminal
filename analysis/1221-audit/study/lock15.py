"""15m windows: corrected z against prices real takers paid (no recorded book needed). Same on 5m as a check of the method."""
import numpy as np, pandas as pd
R=pd.read_pickle("R.pkl"); T=pd.read_pickle("T.pkl")
print(R.columns.tolist(), len(R)); 
R["sec"]=(R.start+R.len-R.left).astype(int)
T["sec"]=np.floor(T.ts).astype(int)-1   # Data-API stamps come ~0.75 s after the match
T["up_buy"]=np.where((T.outcome=="Up")==(T.side.str.upper().str[0]=="B"),1,0)
for ln,ser in ((900,"15m"),(300,"5m")):
    r=R[R.len==ln]; t=T[(T.ser==ser)&(T.left<290)]
    # last price paid for the favourite (either side seen as a purchase of it) per second
    x=t.groupby(["start","sec","up_buy"]).agg(p=("pb","mean"),sh=("size","sum")).reset_index()
    for zc in ("zv",):
        for zm,lo,hi,a,b in ((2,.90,.99,20,120),(2.5,.90,.99,20,120),(2,.90,.99,120,280),(2.5,.90,.99,120,280),(2,.95,.995,20,280),(1.5,.80,.95,20,240),(1.75,.80,.95,20,240)):
            q=r[(r[zc].abs()>=zm)&r.agree&r.left.between(a,b)][["start","sec",zc,"up","left","per"]].copy()
            q["up_buy"]=(q[zc]>0).astype(int)
            # price paid 1-2 s after the signal second
            y=q.assign(sec=q.sec+1).merge(x,on=["start","sec","up_buy"],how="inner")
            y=y[(y.p>=lo-1e-9)&(y.p<=hi+1e-9)].sort_values(["start","sec"]).drop_duplicates("start")
            won=(y.up_buy==1)==y.up; ret=won/y.p-1-.05*(1-y.p)
            s=" ".join(f"{p}: {int((~won)[y.per==p].sum())}/{(y.per==p).sum()} {100*ret[y.per==p].mean():+.2f}%" for p in ("P0","P1","P2"))
            print(ser,f"z>={zm} paid {lo}-{hi} {a}-{b}s: lost {int((~won).sum())}/{len(y)} avg {y.p.mean():.4f} ret {100*ret.mean():+.2f}% | {s}")
