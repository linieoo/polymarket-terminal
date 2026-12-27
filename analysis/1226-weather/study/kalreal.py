"""the hard test: Polymarket's recorded offers (18-26 Dec, a look every ~2 minutes) with Kalshi's price of that minute.  kalreal.py kind [lag seconds] -> kalreal_KIND.pkl"""
import sys; KIND=sys.argv[1]; LAG=int(sys.argv[2]) if len(sys.argv)>2 else 20; sys.argv=["x"]
from kmin import *
O=[o for o in load_min(("new",)) if o.kind==KIND and o.ev>=0 and len(o.t)]; print(KIND,len(O),"Kalshi events that Polymarket has too")
R=pd.read_pickle("reports.pkl"); RG={s:(g.t.values,g.v.values/10.) for s,g in R.sort_values("t").groupby("st")}
K=pd.read_pickle("day_kal2.pkl"); off=K.drop_duplicates(["st","kind","d"]).set_index(["st","kind","d"])[["off","osd","D"]]
B=pd.read_pickle("booksq.pkl"); B=B[B.ev.isin([o.ev for o in O])]; rows=[]
for o in O:
    g=B[B.ev==o.ev]; 
    if not len(g) or (o.st,o.kind,o.d) not in off.index: continue
    t0,t1=meta.t0[o.ev],meta.t1[o.ev]; A=g.pivot_table(index="t",columns="mk",values=["bid","ask"],aggfunc="last").ffill(); ts=A.index.values;  # the file has a row only where something changed
    h=(ts-t0)/3600.; k=(h>=-14)&(h<18); A,ts,h=A[k],ts[k],h[k]
    if not len(ts): continue
    bid=A["bid"].reindex(columns=range(11)).values.astype(float); ask=A["ask"].reindex(columns=range(11)).values.astype(float); i=at(o,ts,LAG); ok=(i>=0)&(ts-o.t[np.maximum(i,0)]<3*3600); 
    if not ok.any(): continue
    mu,sd,s=fit_many(o,o.q[np.maximum(i,0)]); of,osd,D_=off.loc[(o.st,o.kind,o.d)]; rt,rv=RG[o.st]; a=np.searchsorted(rt,t0); M=np.full(len(ts),np.nan)
    for j,t in enumerate(ts):
        n=np.searchsorted(rt,t-240); 
        if n>a: M[j]=rv[a:n].max() if o.kind=="high" else rv[a:n].min()
    rows.append(pd.DataFrame(dict(ev=o.ev,st=o.st,d=o.d,kind=o.kind,t=ts,h=h,kf=np.where(ok,mu,np.nan),ksd=sd/1.8,M=M,off=of,osd=osd,D=D_)).assign(bid=list(bid),ask=list(ask)))
X=pd.concat(rows,ignore_index=True); X["w"]=meta.w.reindex(X.ev).values; X=X[X.kf.notna()&X.w.notna()].reset_index(drop=True); X["w"]=X.w.astype(int); X["mu"]=(X.kf-32)/1.8-X.off; X["sh"]=0.; X["fa"]=1.; X["sd"]=np.sqrt(X.ksd**2+X.osd**2); X.to_pickle(f"kalreal_{KIND}.pkl"); print(len(X),"looks,",X.ev.nunique(),"markets, every",X.groupby("ev").t.diff().median(),"s")
