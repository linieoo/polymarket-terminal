"""Pre-open: does the market price the part of the price to beat that is already fixed? Taker and maker on the tapes before the start."""
import sys, time, numpy as np, pandas as pd
import esim
from mkr import loadw, order_ok, per, summ
from preopen import pre
from fair01 import O5
from jump import taker
from mkimb import seen
def books(W, ts_=(-45,-30,-20,-10,-5,-2,0)):
    rows=[]
    for s,(recv,ts,kd,px,sz) in W.items():
        o=pre(s)
        if o is None or recv[0]>(s-50)*1000: continue
        tg,p,d,sd=o; q=seen(recv.astype(np.int64),kd.astype(np.int64),px.astype(np.int64),sz.astype(np.int64),tg,5)
        for t in ts_:
            i=min(len(tg)-1,int((t+58)*10)); rows.append((s,per(s),t,p[i],q[i,0],q[i,1],q[i,2],q[i,3],float(O5.final[s]>=O5.k[s])))
    return pd.DataFrame(rows,columns=["s","per","t","pm","mid","i5","sp","age","up"])
if __name__=="__main__":
    t0=time.time(); W=loadw(); B=books(W); print(len(W),"windows",B.s.nunique(),"with pre-open book",round(time.time()-t0,1),"s")
    B["gap"]=B.pm-B.mid
    print(B.groupby("t").agg(n=("s","size"),sd_model=("pm","std"),sd_mid=("mid","std"),gap_abs=("gap",lambda v:v.abs().mean()),spread=("sp","mean")).round(3).to_string())
    print("corr(model, mid) by t",{t:round(g[["pm","mid"]].corr().iloc[0,1],2) for t,g in B.groupby("t")})
    for t,g in B.groupby("t"):
        c1=np.corrcoef(g.pm-.5,g.up)[0,1]; c2=np.corrcoef(g.mid-.5,g.up)[0,1]; c3=np.corrcoef(g.gap,g.up-g.mid)[0,1]; print(t,"corr with outcome: model",round(c1,3),"mid",round(c2,3),"gap vs mid's error",round(c3,3))
    for emin in (.02,.03,.05):
        for d in (0,145):
            rows=[]
            for s,(recv,ts,kd,px,sz) in W.items():
                o=pre(s)
                if o is None or recv[0]>(s-50)*1000: continue
                tg,p,_,_=o; k=tg>=(s-50)*1000
                r=taker(recv.astype(np.int64),order_ok(ts).astype(np.int64),kd.astype(np.int64),px.astype(np.int64),sz.astype(np.int64),tg[k],np.clip(p[k],1e-4,1-1e-4),d,emin,emin/2,50.,1,5000,.05,.95,0.,0)
                if len(r): rows.append(np.column_stack([np.full(len(r),s),r,np.full(len(r),float(O5.final[s]>=O5.k[s]))]))
            if not rows: print("none",emin,d); continue
            X=pd.DataFrame(np.concatenate(rows),columns=["start","ts","side","ask","lim","px","sh","q","arr","g","up"]); X["won"]=np.where(X.side==0,X.up,1-X.up); f=X[X.sh>0]; r=f.won-f.px-.05*f.px*(1-f.px)
            print(f"taker pre-open edge>={emin} d{d}: tries {len(X)} filled {len(f)} px {f.px.mean():.3f} model {f.q.mean():.3f} won {f.won.mean():.3f} net {100*r.mean():+.2f}c se {100*r.std()/np.sqrt(max(1,len(f))):.2f}")
