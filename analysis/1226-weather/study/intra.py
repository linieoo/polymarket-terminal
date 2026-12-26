"""Rest-of-day model: what the day's extreme will be, from the forecast curve and the reports so far. Walk-forward, archive forecasts with a lead of 1 (h>=-5) or 2 days."""
from base import *
import pickle
MODS,F=pickle.load(open("fc.pkl","rb")); R=pd.read_pickle("reports.pkl"); us={}
for s,g in R.groupby("st"): c=((g.t//60)%60).value_counts(normalize=True); us[s]=set(c[c>.05].index)
R["routine"]=[(t=="METAR") or (t=="?" and (q//60)%60 in us[s]) for s,q,t in zip(R.st,R.t,R.typ)]
R=R[R.routine]; G={s:(g.t.values,g.v.values/10.) for s,g in R.groupby("st")}
W=np.array([0,.2,.24,.42,.1,.04])          # weights of the models (best_match left out: it is one of the others)
HS=list(range(-29,23))
def build():
    rows=[]; days=[dt.date(2026,10,1)+dt.timedelta(days=i) for i in range(78)]
    for s,f in F.items():
        if s not in TZ or s not in G: continue
        u0=int(dt.datetime.fromisoformat(f["t0"]).replace(tzinfo=dt.timezone.utc).timestamp())-f["off"]; n=f["n"]; tm=u0+3600*np.arange(n); ot,ov=G[s]
        obs=np.interp(tm,ot,ov); gap=np.abs(ot[np.clip(np.searchsorted(ot,tm),0,len(ot)-1)]-tm)>5400; obs[gap]=np.nan
        hod=((tm+f["off"])//3600)%24; C={}
        for l in (1,2):
            cur=np.zeros(n); 
            for m in range(1,6):
                e=obs-f["A"][m,l]                 # hour-of-day bias of each model, past days only (half-life 12 days)
                b=np.zeros(n)
                for h in range(24):
                    i=np.where(hod==h)[0]; x=pd.Series(e[i]); k=l+1; q=x.shift(k).ewm(halflife=12,min_periods=1).mean().fillna(0).values; c=x.shift(k).expanding().count().values; b[i]=q*c/(c+3)
                cur+=W[m]*(f["A"][m,l]+b)
            C[l]=cur
        for d in days:
            a,b=local_day(s,d); io=(ot>=a)&(ot<b); 
            if io.sum()<16: continue
            tt,vv=ot[io],ov[io]; j0,j1=np.searchsorted(tm,[a,b]); 
            if j1>=n or j0<30: continue
            for h in HS:
                tau=a+h*3600; l=1 if h>=-5 else 2; cur=C[l]; i=np.searchsorted(ot,tau-480,side="right")-1      # a report counts 8 minutes after its time
                if i<0 or tau-ot[i]>3*3600: continue
                e0=ov[i]-np.interp(ot[i],tm,cur); past=[ov[q]-np.interp(ot[q],tm,cur) for q in np.searchsorted(ot,[tau-480-3600*x for x in (1,2,3)],side="right")-1 if q>=0]; e3=np.mean(past) if past else e0
                k0=max(j0,np.searchsorted(tm,tau)); rest=cur[k0:j1]
                if len(rest)<1: continue
                so=tt<=tau-480; M=vv[so].max() if so.any() else -99.; m=vv[so].min() if so.any() else 99.; r=vv[~so]
                if len(r)<1: continue
                sp=np.std([f["A"][q,l][k0:j1].max() for q in range(1,5)]); sn=np.std([f["A"][q,l][k0:j1].min() for q in range(1,5)])
                rows.append((s,d,h,rest.max(),rest.min(),r.max(),r.min(),M,m,e0,e3,ov[i],sp,sn,vv.max(),vv.min()))
    return pd.DataFrame(rows,columns="st d h fx fn yx yn M m e0 e3 cur sx sn dx dn".split())
if __name__=="__main__":
    t=time.time(); X=build(); X.to_pickle("intra.pkl"); print(len(X),round(time.time()-t),"s"); g=X.groupby("h"); print(pd.DataFrame(dict(n=g.size(),mae_max=(X.yx-X.fx).abs().groupby(X.h).mean(),mae_min=(X.yn-X.fn).abs().groupby(X.h).mean())).round(2).T.to_string())
