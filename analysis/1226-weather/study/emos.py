from base import *
from scipy.stats import norm, t as tdist
from scipy.optimize import minimize
D=pd.read_pickle("fcday.pkl"); D["dd"]=pd.to_datetime(D.d); MODS="best gfs ecmwf icon gem jma".split()
days=sorted(D.d.unique()); print(days[0],days[-1],len(days))
def run(k,l,use=(1,2,3,4,5),win=45,verbose=True):
    """walk-forward: forecast of the daily extreme k (mx/mn) from models with lead l; station bias per model from the past; weights + sd by regression on the past"""
    D2=D.copy(); lag=1+(l>0)      # what is known when the forecast is used: days up to D-lag
    B={}
    for m in use:
        e=D2[k]-D2[f"{k}_{m}_{l}"]; g=e.groupby(D2.st); b=g.transform(lambda x:x.shift(lag).ewm(halflife=15,min_periods=4).mean()); n=g.transform(lambda x:x.shift(lag).expanding().count()); B[m]=D2[f"{k}_{m}_{l}"]+b*n/(n+3)
    X=pd.DataFrame({m:B[m] for m in use}); y=D2[k]; ok=X.notna().all(axis=1)&y.notna(); sp=X.std(axis=1)
    mu=pd.Series(np.nan,index=D2.index); sg=mu.copy()
    for d in days:
        i=(D2.d==d)&ok; tr=ok&(D2.d<d-dt.timedelta(days=lag-1))&(D2.d>=d-dt.timedelta(days=win))
        if tr.sum()<150 or not i.any(): continue
        # weights: nonnegative, sum 1, shrunk to equal
        A=X[tr].values; yy=y[tr].values; w0=np.ones(len(use))/len(use); 
        R=yy[:,None]-A; C=R.T@R/len(R)+np.eye(len(use))*.05; w=np.linalg.solve(C,np.ones(len(use))); w=np.maximum(w,0); w/=w.sum()
        mt=A@w; r=yy-mt; 
        # sd: a + b*spread, station factor
        S=sp[tr].values; z=np.column_stack([np.ones(len(S)),S]); c,*_=np.linalg.lstsq(z,np.abs(r)*1.2533,rcond=None); base=np.maximum(z@c,.3); 
        q=pd.Series((r/base)**2).groupby(D2.st[tr].values).agg(["sum","count"]); f=np.sqrt((q["sum"]+8)/(q["count"]+8))
        mu[i]=X[i].values@w; sg[i]=np.maximum(c[0]+c[1]*sp[i].values,.3)*D2.st[i].map(f).fillna(1).values
    D2["mu"]=mu; D2["sg"]=sg; o=D2[D2.mu.notna()]; r=o[k]-o.mu
    if verbose: print(k,"lead",l,"n",len(o),"MAE %.3f"%r.abs().mean(),"RMSE %.3f"%np.sqrt((r**2).mean()),"mean sd %.3f"%o.sg.mean(),"z sd %.3f"%(r/o.sg).std(),"CRPS-like logscore %.3f"%(-norm.logpdf(r/o.sg).mean()+np.log(o.sg).mean()), "weights",np.round(w,2))
    return o
if __name__=="__main__":
    for k in ("mx","mn"):
        for l in (0,1,2):
            o=run(k,l); o[["st","d",k,"mu","sg"]].to_pickle(f"emos_{k}{l}.pkl")
        run(k,1,use=(2,3)); run(k,1,use=(1,2,3)); run(k,1,win=80)
