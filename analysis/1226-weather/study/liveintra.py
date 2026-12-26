"""The rest-of-day model on the live days (17 to 26 December) with the forecasts as they were known at every moment"""
from intra import *
import intrafit
L=pickle.load(open("live.pkl","rb")); D0=dt.date(2026,12,17)
def bias_tables():
    B={}
    for s,f in F.items():
        if s not in TZ or s not in G: continue
        u0=int(dt.datetime.fromisoformat(f["t0"]).replace(tzinfo=dt.timezone.utc).timestamp())-f["off"]; n=f["n"]; tm=u0+3600*np.arange(n); ot,ov=G[s]; obs=np.interp(tm,ot,ov); gap=np.abs(ot[np.clip(np.searchsorted(ot,tm),0,len(ot)-1)]-tm)>5400; obs[gap]=np.nan; uh=(tm//3600)%24
        for m in range(1,6):
            e=obs-f["A"][m,1]; b=np.zeros(24)
            for h in range(24):
                x=pd.Series(e[uh==h]).dropna(); k=len(x); 
                if k: b[h]=x.ewm(halflife=12).mean().iloc[-1]*k/(k+3)
            B[s,m]=b      # by UTC hour
    return B
BT=bias_tables()
def curve(s,tau):
    """corrected hourly forecast known at tau: (first hour, values)"""
    lo=None; parts=[]
    for m in range(1,6):
        x=L.get((s,m)); 
        if not x: return None
        i=np.searchsorted([q[0] for q in x],tau,side="right")-1
        if i<0: return None
        ts,u0,h=x[i]; t=u0+3600*np.arange(len(h)); parts.append((t,h+BT[s,m][(t//3600)%24]))
    a=max(p[0][0] for p in parts); b=min(p[0][-1] for p in parts); n=int((b-a)//3600)+1; t=a+3600*np.arange(n); C=np.array([p[1][int((a-p[0][0])//3600):][:n] for p in parts]); return t,C
def build_live(step=.5,hs=(-36,22.5),d0=dt.date(2026,12,18),d1=dt.date(2026,12,26)):
    rows=[]
    for s in F:
        if s not in TZ or s not in G or (s,1) not in L: continue
        ot,ov=G[s]; d=d0
        while d<=d1:
            a,b=local_day(s,d); io=(ot>=a)&(ot<b); tt,vv=ot[io],ov[io]
            for h in np.arange(hs[0],hs[1],step):
                tau=a+int(h*3600); 
                if tau>1798313000: break
                i=np.searchsorted(ot,tau-480,side="right")-1
                if i<0 or tau-ot[i]>3*3600: continue
                c=curve(s,tau)
                if c is None: continue
                tm,C=c; cur=W[1:]@C/W[1:].sum(); 
                if tm[0]>tau-3600*4: 
                    # the forecast starts at local midnight of its day: errors of the hours before are not known
                    pass
                f=lambda t:np.interp(t,tm,cur,left=np.nan,right=np.nan); e0=ov[i]-f(ot[i]); past=[ov[q]-f(ot[q]) for q in np.searchsorted(ot,[tau-480-3600*x for x in (1,2,3)],side="right")-1 if q>=0]; past=[p for p in past if np.isfinite(p)]; e3=np.mean(past) if past else e0
                if not np.isfinite(e0): e0=e3=0.
                k0=np.searchsorted(tm,max(a,tau)); k1=np.searchsorted(tm,b); 
                if k1-k0<1 or tm[-1]<b-3600: continue
                rest=cur[k0:k1]; so=tt<=tau-480; M=vv[so].max() if so.any() else -99.; mn=vv[so].min() if so.any() else 99.; r=vv[~so]
                rows.append((s,d,h,rest.max(),rest.min(),r.max() if len(r) else np.nan,r.min() if len(r) else np.nan,M,mn,e0,e3,ov[i],np.std(C[:4,k0:k1].max(1)),np.std(C[:4,k0:k1].min(1)),vv.max() if len(vv) else np.nan,vv.min() if len(vv) else np.nan))
            d+=dt.timedelta(days=1)
    return pd.DataFrame(rows,columns="st d h fx fn yx yn M m e0 e3 cur sx sn dx dn".split())
if __name__=="__main__":
    t=time.time(); Y=build_live(); Y.to_pickle("livei.pkl"); print(len(Y),round(time.time()-t),"s"); Y["hh"]=np.floor(Y.h); g=Y.groupby("hh"); print(pd.DataFrame(dict(n=g.size(),mae_max=(Y.yx-Y.fx).abs().groupby(Y.hh).mean(),mae_min=(Y.yn-Y.fn).abs().groupby(Y.hh).mean(),e0=Y.e0.abs().groupby(Y.hh).mean())).round(2).iloc[::3].T.to_string())
