"""how to read Kalshi's price for Polymarket's ranges: log scores of variants (offset memory, width), alone and pooled with Polymarket's middle price (hourly prices of both)"""
import sys; KIND=sys.argv[1] if len(sys.argv)>1 else "high"; OUT=["KORD","KLGA"] if KIND=="high" else []; sys.argv=["x"]
from dayeval import *
D=load("day_kal2.pkl"); D=D[(D.kind==KIND)&~D.st.isin(OUT)&(D.h>=-14)&(D.h<=16)].reset_index(drop=True); one=D.drop_duplicates(["st","d"]).sort_values("d").copy(); one["dif"]=one.kval-one.D
q=mids(D.ev.values,D.tau.values.astype("int64")); s=q.sum(1); ok=np.isfinite(s)&(s>.8)&(s<(1.4 if KIND=="high" else 2.2)); Q=np.where(ok[:,None],np.clip(q/np.where(ok,s,1)[:,None],1e-4,1),np.nan); W=D.w.values; r=np.arange(len(D))
def with_off(f):
    o=one.copy(); o["off2"]=o.groupby("st").dif.transform(f); k=pd.MultiIndex.from_arrays([D.st,D.d]); return o.set_index(["st","d"]).off2.reindex(k).values
offs={"mean of all days before":D.off.values,"half-life 10 days":with_off(lambda x:x.clip(-3,3).ewm(halflife=10).mean().shift(1)),"half-life 25 days":with_off(lambda x:x.clip(-3,3).ewm(halflife=25).mean().shift(1)),"median before":with_off(lambda x:x.shift(1).expanding(5).median())}
gm=one.dif.clip(-3,3).mean(); offs["pulled to the common mean"]=with_off(lambda x:(x.clip(-3,3).shift(1).expanding(1).sum()+8*gm)/(x.shift(1).expanding(1).count()+8))
hb=pd.cut(D.h,[-15,-7,-1,4,8,12,16],labels=["-14..-7","-6..-1","0..4","5..8","9..12","13..16"]); per=D.d<dt.date(2026,11,25)
def sc(P,g): return -np.log(np.maximum(P[r,W],1e-4))[g].mean()
base=np.isfinite(Q).all(1)&np.all([np.isfinite(o) for o in offs.values()],axis=0); print(KIND,base.sum(),"rows,",D[base].ev.nunique(),"markets")
print("%-44s"%"Polymarket's middle price"," ".join(f"{sc(Q,base&(hb==b).values):.3f}" for b in hb.cat.categories))
for nm,o in offs.items():
    for wid in (.8,1.,1.25):
        X=D.copy(); X["mu"]=D.kc-o; X["sd"]=np.sqrt(D.ksd**2+D.osd**2)*wid; P=chances(X); 
        if nm!="mean of all days before" and wid!=1: continue
        out=[]
        for b in hb.cat.categories:
            g=base&(hb==b).values; ga,gb=g&per.values,g&~per.values; xa,xb=fit(P[ga],Q[ga],W[ga]),fit(P[gb],Q[gb],W[gb]); p=np.where(per.values[:,None],pool(P,Q,xb),pool(P,Q,xa)); out.append(f"{sc(P,g):.3f}/{sc(p,g):.3f}({xa[0]:.1f}/{xa[1]:.1f},{xb[0]:.1f}/{xb[1]:.1f})")
        print("%-44s"%f"Kalshi, {nm}, width x{wid}"," ".join(out))
