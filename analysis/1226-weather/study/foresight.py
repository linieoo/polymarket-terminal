"""what would it be worth to know the next report some minutes before its time stamp?  price of the ranges that the report kills, minute by minute (last real trade).  foresight.py kind"""
import sys; KIND=sys.argv[1]; sys.argv=["x"]
from dayeval import *
R=pd.read_pickle("reports.pkl"); G={s:g.sort_values("t") for s,g in R.groupby("st")}
T=pd.read_pickle("trades.pkl"); T=T[T.kind==KIND].sort_values("ts"); T["py"]=np.where(T.bet==1,T.c,1-T.c).astype(float); TR={k:(g.ts.values,g.py.values) for k,g in T.groupby(["ev","mk"])}
OFF=[-60,-40,-30,-20,-15,-10,-5,0,2,4,6,10,15,30]; rows=[]
val=lambda v,f: half_up(v*.18+32+1e-9) if f else half_up(v/10+1e-9)
M=meta[(meta.kind==KIND)&meta.st.notna()&(meta.date>=dt.date(2026,10,1))&(meta.date<dt.date(2026,12,26))]
for m in M.reset_index(names="evx").rename(columns={"evx":"ev"}).itertuples() if "ev" not in M.columns else M.itertuples():
    g=G.get(m.st)
    if g is None or not np.isfinite(LO[m.ev]).all(): continue
    t=g.t.values; a,b=np.searchsorted(t,m.t0),np.searchsorted(t,m.t1); f=m.unit=="F"; x=val(g.v.values[a:b].astype(float),f); tt=t[a:b]
    if len(x)<10: continue
    cum=np.maximum.accumulate(x) if KIND=="high" else np.minimum.accumulate(x)
    for i in range(1,len(x)):
        if cum[i]==cum[i-1]: continue
        alive0=(HI[m.ev]>=cum[i-1]) if KIND=="high" else (LO[m.ev]<=cum[i-1]); alive1=(HI[m.ev]>=cum[i]) if KIND=="high" else (LO[m.ev]<=cum[i]); s=tt[i]
        for j in np.where(alive0&~alive1)[0]:
            z=TR.get((m.ev,j))
            if z is None: continue
            p=[]
            for o in OFF:
                k=np.searchsorted(z[0],s+60*o,side="right")-1; p.append(z[1][k] if k>=0 and s+60*o-z[0][k]<3*3600 else np.nan)
            rows.append((m.ev,j,m.st,m.date,(s-m.t0)/3600.,m.w==j)+tuple(p))
K=pd.DataFrame(rows,columns=["ev","mk","st","d","h","bad"]+[f"o{o}" for o in OFF]); K.to_pickle(f"foresight_{KIND}.pkl"); c=[f"o{o}" for o in OFF]; nd=K.d.nunique()
print(KIND,len(K),"ranges killed by a report in",nd,"days; of these the official winner after all:",K.bad.sum()); q=K[K["o-10"].notna()]; print("with a trade in the 3 h before:",len(q)); print("mean Yes price by minutes from the stamp:"); print((100*q[c].mean()).round(1).to_string())
print("sum of prices a day (= $ per share held against each), by price ten minutes before:"); b=pd.cut(q["o-10"],[0,.03,.1,.2,.4,.6,.8,1.]); print(q.groupby(b,observed=True)[c].agg("mean").mul(100).round(1).assign(n=q.groupby(b,observed=True).size()/nd).to_string())
q2=q[q["o-10"]>=.05]; e=q2.groupby("st").agg(n=("ev","size"),**{x:(x,"mean") for x in ("o-60","o-30","o-20","o-10","o-5","o0","o2","o4","o6","o10","o30")}); e.iloc[:,1:]*=100; e["day"]=e.n/nd; print("by airport, ranges at 5c+ ten minutes before:"); print(e.sort_values("o0").round(1).to_string())
