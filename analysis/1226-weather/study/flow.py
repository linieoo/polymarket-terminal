"""do our errors depend on the kind of day? the model's own daily range (clear and calm: large) as a first stand-in for clouds and wind; slopes by airport, learned from earlier days only"""
from base import *
D=pd.read_pickle("day.pkl"); D["st"]=np.array([str(s) for s in np.load("runs.npz")["st"]])[D.si.values]
for h in (-24,-12,0):
    a=D[(D.kind=="high")&(D.h==h)].set_index(["si","di"]); b=D[(D.kind=="lowe")&(D.h==h)].set_index(["si","di"]); j=a.index.intersection(b.index); a,b=a.loc[j],b.loc[j]
    rng=(a.mu-b.mu).values; X=pd.DataFrame(dict(si=[i for i,_ in j],di=[k for _,k in j],rng=rng,hi=a.mu.values,lo=b.mu.values,eh=(np.fmax(a.M,a.mu+a.sh)-a.D).values,el=(np.fmin(b.M,b.mu+b.sh)-b.D).values)).sort_values("di")
    for t in ("el","eh"):
        out=np.full(len(X),np.nan); d=X.di.values; s=X.si.values; r=X.rng.values; y=X[t].values
        for k in np.unique(d)[10:]:
            tr=d<k-1; te=d==k; gm=np.nanmean(y[tr]); mr=pd.Series(r[tr]).groupby(s[tr]).mean(); rr=r-pd.Series(s).map(mr).values; ok=tr&np.isfinite(y)&np.isfinite(rr); g=(rr[ok]*y[ok]).sum()/(rr[ok]**2).sum()
            sxy=pd.Series(rr[ok]*y[ok]).groupby(s[ok]).sum(); sxx=pd.Series(rr[ok]**2).groupby(s[ok]).sum(); lam=60; sl=(sxy+lam*g)/(sxx+lam); out[te]=rr[te]*pd.Series(s[te]).map(sl).fillna(g).values
        m=np.isfinite(out)&np.isfinite(y); print(h,"low" if t=="el" else "high",m.sum(),"slope all",round(g,3),"error before",round(np.abs(y[m]).mean(),3),"after",round(np.abs(y[m]-out[m]).mean(),3),"rms",round(y[m].std(),3),round((y[m]-out[m]).std(),3))
