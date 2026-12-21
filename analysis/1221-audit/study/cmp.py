"""Every live or planned safe rule on the 1-Hz data of 17-21 Dec: fresh quotes only (book age <= 300 ms), exit after 3 s of z < -0.5"""
import numpy as np, pandas as pd
F=pd.read_pickle("/home/user/audit/work/F7.pkl"); f=F[(F.ts-F.exch_ts<=300)&F.agree].sort_values("ts")
B=((.7999,.95,1.5),(.95,.98,1.75),(.98,.99,2))
R=(("g1",((.8999,.99,2),),20,120),("g2",((.8999,.99,2),),10,240),("g3",((.8999,.98,1.75),),20,240),("g4",((.6999,.90,1.5),),20,240),("bands 20-120",B,20,120),("bands 10-240",B,10,240),("bands 20-240",B,20,240),
   ("z1.75 .80-.98 20-240",((.7999,.98,1.75),),20,240),("z1.5 .80-.95 20-240",((.7999,.95,1.5),),20,240),("z1.75 .90-.95, 2 -.98 10-240",((.7999,.95,1.75),(.95,.98,2)),10,240))
sel={}
for nm,b,a0,b0 in R:
    m=np.zeros(len(f),bool)
    for lo,hi,z in b: m|=((f.askd>lo+1e-9)&(f.askd<=hi+1e-9)&(f.z>=z)).values
    sel[nm]=f[m&f.secs_left.between(a0,b0).values].drop_duplicates("start")
need=set().union(*[set(x.start) for x in sel.values()]); G={k:v for k,v in F[F.start.isin(need)].sort_values("ts").groupby("start")}
nd=F.start.nunique()/288
for nm,X in sel.items():
    v=[];ex=0;bad=0
    for r in X.itertuples():
        g=G[r.start]; g=g[(g.ts>r.ts+300)&(g.secs_left>2)]; c=(np.where(r.su>0,g.zv,-g.zv)<-.5); val=float(r.won); run=0
        for j in range(len(g)):
            run=run+1 if c[j] else 0
            if run>=4:
                k=min(j+1,len(g)-1); bid=g.b1p.values[k] if r.su>0 else 1-g.a1p.values[k]; bid=bid if np.isfinite(bid) else 0.
                val=bid-.05*bid*(1-bid); ex+=1; bad+=r.won==1; break
        v.append(val/r.askd-1-.05*(1-r.askd))
    v=np.array(v); X=X.assign(v=v); los=X.v<0
    print(f"{nm:30s} {len(X)}w = {len(X)/nd:.0f}/day, lost {int((X.won==0).sum())}, sold {ex} (winners {bad}), {100*v.mean():+.2f}%/buy t {v.mean()/v.std()*len(v)**.5:.1f}, total {v.sum():.2f} stakes, avg loss {100*X.v[los].mean() if los.any() else 0:.0f}%, worst day "+str({str(d)[5:]:round(float(q),2) for d,q in X.groupby(pd.to_datetime(X.start,unit='s').dt.date).v.sum().items()}),flush=True)
