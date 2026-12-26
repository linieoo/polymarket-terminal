"""the same g rules on our books of 17-21 December with the corrected volatility (table F6 of 21 Dec)"""
import sys, numpy as np, pandas as pd; sys.argv=["x","none"]
src=open("g_feat.py").read(); exec(src[:src.index("if sys.argv[1:] == ")].replace('D = "/home/user/audit/d/alltrades1226"; ',''))
F=pd.read_pickle("/home/user/audit/work/F6.pkl"); F=F[F.askd.notna()&(F.spot_age_ms<3000)].copy(); F["az"]=F.zv.abs(); s=np.sign(F.zv); up=(F.up.astype(float) if "up" in F else None)
print("side agrees with lead:", (np.sign(F.lead-.5)==0).mean()); F["ask"]=np.where(s>0,F.a1p,1-F.b1p); F["won2"]=np.where(s>0,up,1-up); print("won/won2 same",(F.won==F.won2).mean().round(3),"ask same",(np.abs(F.ask-F.askd)<1e-6).mean().round(3))
F["won"]=F.won2; us=pd.to_datetime(F.start,unit="s",utc=True).dt.tz_convert("America/New_York"); F["us"]=(us.dt.weekday<5)&(us.dt.hour==9)&(us.dt.minute>=30); fee=lambda p:.05*p*(1-p); F["w"]=1-wrong(F.az.values,F.secs_left.values); F["me"]=F.w-F.ask-fee(F.ask); F=F[F.ask.notna()].sort_values(["start","ts"]); Z95=np.where(F.ask<=.95,1.5,np.where(F.ask<=.98,1.75,2.)); F["nx"]=np.where(F.start.shift(-1)==F.start,np.where(s.reindex(F.index)>0,F.a1p.shift(-1),1-F.b1p.shift(-1)),np.nan)
def go(name,m,z0=None,lo=.8,hi=.98,l0=10,l1=240):
    b0=F[(F.az>=(Z95 if z0 is None else z0))&(F.ask>=lo)&(F.ask<=hi)&F.secs_left.between(l0,l1)&~F.us&((F.me>=m) if m is not None else True)]; out=[]
    for late in (0,1):
        lim=np.minimum(hi,b0.w-(m or 0)-fee(b0.ask)); b=b0[b0.nx<=lim+1e-9] if late else b0; q=b.nx if late else b.ask; b=b.assign(q=q).drop_duplicates("start"); r=(b.won-b.q-fee(b.q))/b.q
        out.append(f"{len(b):4d} buys at {100*b.q.mean():4.1f}c, lost {int((b.won==0).sum()):3d} (table {100*(1-b.w.mean()):4.1f}%, real {100*(1-b.won.mean()):4.1f}%) {100*r.mean():+5.2f}% t {r.mean()/r.std()*len(b)**.5:+4.1f}")
    print(f"{name:34s} at once: {out[0]} | 1 s later: {out[1]}")
for m in (None,.01,.015,.02,.03,.04,.05): go(f"g8 rule, margin {m}",m)
for z in (1.,.5):
    for m in (.02,.04,.06): go(f"z>={z}, 50-98c, margin {m}",m,z,.5)
for a,b_ in ((10,60),(60,120),(120,180),(180,240)): go(f"z>=1, 60-98c, 3c+, {a}-{b_} s",.03,1.,.6,l0=a,l1=b_)
