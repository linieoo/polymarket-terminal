import sys; sys.path.insert(0,"/home/user/audit/work")
import pandas as pd, numpy as np, fair01
pd.set_option("display.width",250); pd.set_option("display.max_columns",40); pd.set_option("display.max_rows",100)
X=pd.read_pickle("/tmp/feat_all.pkl"); off=pd.read_pickle("/home/user/audit/work/off.pkl")
K5={int(s.rsplit("-",1)[1]):k for s,k in off.k.items() if "-5m-" in s and k==k}; K15={int(s.rsplit("-",1)[1]):k for s,k in off.k.items() if "-15m-" in s and k==k}
fin={int(s.rsplit("-",1)[1])+(300 if "-5m-" in s else 900):v for s,v in off.final.items() if v==v}
A=X[(X.series=="15")&(X.secs_left<=300)&(X.secs_left>2)].copy(); B=X[(X.series=="5")].copy()
B["s15"]=B.start-600; B=B[B.s15%900==0]
A["sec"]=(A.ts//500); B["sec"]=(B.ts//500)
c=["ts","exch_ts","b1p","b1s","a1p","a1s","secs_left"]
A=A.sort_values("ts"); B=B.sort_values("ts")
M=pd.merge_asof(A[["start"]+c].rename(columns={k:k+"_15" for k in c}).assign(ts=A.ts.values),B[["s15"]+c].rename(columns={k:k+"_5" for k in c}).assign(ts=B.ts.values),on="ts",left_by="start",right_by="s15",direction="nearest",tolerance=300).dropna(subset=["s15"])
M["k5"]=M.start.map(lambda s:K5.get(s+600)); M["k15"]=M.start.map(K15); M["fin"]=M.start.map(lambda s:fin.get(s+900,K5.get(s+900)))
M=M.dropna(subset=["k5","k15","fin"]); print("windows",M.start.nunique(),"rows",len(M))
up=M.k5>=M.k15    # buy 15m Up + 5m Down
M["pa"]=np.where(up,M.a1p_15,1-M.b1p_15); M["sa"]=np.where(up,M.a1s_15,M.b1s_15)
M["pb"]=np.where(up,1-M.b1p_5,M.a1p_5); M["sb"]=np.where(up,M.b1s_5,M.a1s_5)
fee=lambda p:.05*p*(1-p)
M["cost"]=M.pa+M.pb+fee(M.pa)+fee(M.pb); lo=np.minimum(M.k5,M.k15); hi=np.maximum(M.k5,M.k15); M["dk"]=(M.k5-M.k15)
M["band"]=((M.fin>=lo)&(M.fin<hi)).astype(float); M["age"]=np.maximum(M.ts_15-M.exch_ts_15,M.ts_5-M.exch_ts_5)
pb=np.full(len(M),np.nan); pos={}
for s,g in M.groupby("start"):
    a=fair01.fair(s+600,K=K5[s+600]); b=fair01.fair(s+600,K=K15[s])
    if a is None: continue
    i=np.clip(((g.ts.values-a[0][0])//100),0,len(a[0])-1).astype(int); pb[M.index.get_indexer(g.index)]=np.abs(a[1][i]-b[1][i])
M["p_band"]=pb; M=M.dropna(subset=["p_band","cost"]); M["left"]=M.secs_left_15
M.to_pickle("/tmp/pairs.pkl")
f=M[M.age<=300]
print("fresh rows",len(f),"windows",f.start.nunique())
f=f.assign(e=1+f.p_band-f.cost, mk=f.cost-1)
print("average over windows: cost-1",f.groupby("start").mk.mean().mean().round(4),"model band",f.groupby("start").p_band.mean().mean().round(4),"real band rate",f.groupby("start").band.first().mean().round(4))
f["bin"]=pd.cut(f.p_band,[-.001,.02,.05,.1,.2,.4,1]); g=f.groupby(["bin","start"]).agg(b=("band","first"),p=("p_band","mean"),mk=("mk","mean")).dropna()
print(g.groupby("bin").agg(n=("b","size"),real=("b","mean"),model=("p","mean"),cost_over_1=("mk","mean")).round(3))
for fresh in (300,100000):
    h=M[M.age<=fresh]; h=h.assign(e=1+h.p_band-h.cost)
    for m in (0,.02,.04,.06,.1):
        for mx in (.0,.02,.04,.10):
            y=h[(h.e>=m)&(h.cost-1<=mx)&(np.minimum(h.sa,h.sb)>=10)].sort_values("ts").drop_duplicates("start"); 
            if len(y)<3: continue
            r=1+y.band-y.cost; print(f"age<={fresh} edge>={m:.2f} cost<=1+{mx:.2f}: {len(y)} windows, band {int(y.band.sum())} (model {y.p_band.sum():.1f}), avg cost {y.cost.mean():.4f}, pnl/pair {100*r.mean():+.2f}c t {r.mean()/r.std()*len(r)**.5:.1f}, without band wins {100*(1-y.cost[y.band==0]).mean():+.2f}c")
