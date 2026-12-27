"""real thermometers next to the airports' reports: how well does the newest reading tell what the next official report will say?
therm.load() -> {station: (time of reading, time it could be known, degrees C)}"""
import sys; ARG=sys.argv; sys.argv=["x"]
from curve import *
import csv, gzip, os
DIR=os.environ.get("THERM","therm")
LAG={"RJTT":450,"EFHK":420,"WSSS":230}      # seconds until a reading can be read, where it wasn't recorded (measured by the probe)
def load(us_extra=25):
    """us_extra: seconds between Kalshi's receipt and ours"""
    H={}
    f=f"{DIR}/kalshi-minutes.csv.gz"
    if os.path.exists(f):
        K=pd.read_csv(f); K=K[(K.source=="hf_asos")&K.temp_f.notna()]; K["st"]=K.station.str[:4]
        for s,g in K.groupby("st"):
            u=(g.obs_ms.fillna(g.t*1000)/1000).values.astype("int64"); r=np.where(g.received_ms.notna(),g.received_ms.fillna(0)/1000+us_extra,u+300); o=np.argsort(u,kind="stable"); k=np.unique(u[o],return_index=True)[1]; o=o[k]; H[s]=(u[o],r[o].astype("int64"),((g.temp_f.values-32)/1.8)[o])
    f=f"{DIR}/past.csv.gz"
    if os.path.exists(f):
        P=pd.read_csv(f,names=["st","t","v"]).dropna(); P=P[~P.st.isin(["EDDM","EFHK/10"])]
        for s,g in P.groupby("st"):
            g=g.sort_values("t").drop_duplicates("t"); n=s[:4]
            if n in H and len(H[n][0])>len(g): continue
            u=g.t.values.astype("int64"); H[n]=(u,u+LAG.get(n,600),g.v.values.astype(float))
    return H
def at(h,tau,back=()):
    """newest reading known at the times tau: value, age in seconds, and the means of the readings back seconds before it"""
    u,r,x=h; rr=np.maximum.accumulate(r); i=np.searchsorted(rr,tau,side="right")-1; ok=i>=0; j=np.maximum(i,0); out=[np.where(ok,x[j],np.nan),np.where(ok,tau-u[j],np.nan)]; cs=np.concatenate([[0],np.cumsum(x)])
    for b0,b1 in back:      # mean of the readings between b0 and b1 seconds before the newest one
        a=np.searchsorted(u,u[j]-b1,side="left"); e=np.searchsorted(u,u[j]-b0,side="right"); e=np.minimum(e,j+1); n=e-a; out.append(np.where(ok&(n>0),(cs[e]-cs[a])/np.maximum(n,1),np.nan))
    return out
if __name__=="__main__":
    H=load(); print({s:(len(h[0]),time.strftime("%d %b %H:%M",time.gmtime(h[0][0])),time.strftime("%d %b %H:%M",time.gmtime(h[0][-1])),"gap min",round(float(np.median(np.diff(h[0]))/60),1),"known after min",[round(float(x)/60,1) for x in np.percentile(h[1]-h[0],[10,50,90])],"tenths",round(float((np.abs(h[2]*10-np.round(h[2]*10))<1e-6).mean()),2)) for s,h in H.items()})
    rows=[]
    for s,h in H.items():
        if s not in G: continue
        t,v=G[s]; k=(t>h[0][0]+7200)&(t<=h[0][-1]); T=t[k]; V=v[k]; prev=np.interp(T-1,t,v); i=np.searchsorted(t,T)-1; prev=v[np.maximum(i,0)]; gap=T-t[np.maximum(i,0)]
        for lead in (0,2,5,8,10,15,20,30):
            x0,age,m5,m15,m30=at(h,T-60*lead,[(0,300),(300,900),(900,1800)]); rows.append(pd.DataFrame(dict(st=s,T=T,v=V,prev=prev,gap=gap,lead=lead,x0=x0,age=age,m5=m5,m15=m15,m30=m30)))
    R=pd.concat(rows,ignore_index=True); R=R[np.isfinite(R[["x0","m5","m15","m30"]]).all(axis=1)&(R.gap<=3700)&(R.age<3000)]; R["us"]=R.st.str[0]=="K"; R["day"]=(R["T"]//86400).astype(int); R.to_pickle("therm_rows.pkl")
    for us in (True,False):
        for lead,g in R[R.us==us].groupby("lead"):
            if len(g)<200: continue
            X=np.stack([np.ones(len(g)),g.x0-g.prev,g.m5-g.prev,g.m15-g.prev,g.m30-g.prev],1); y=(g.v-g.prev).values; p=np.zeros(len(g)); d=g.day.values
            for k in range(5):
                te=d%5==k; tr=~te; p[te]=X[te]@np.linalg.lstsq(X[tr].T@X[tr]+1e-3*np.eye(5),X[tr].T@y[tr],rcond=None)[0]
            e=y-p; unit=1/1.8 if us else 1.; r=np.round((g.prev.values+p)/unit)*unit if not us else (np.round((g.prev.values+p)*1.8+32)-32)/1.8
            print("US" if us else "others",f"{lead:2d} min before the report: reports {len(g)}, reading {g.age.median()/60:.0f} min old | off by: last report {np.sqrt((y**2).mean()):.2f}, newest reading {np.sqrt(((g.v-g.x0)**2).mean()):.2f}, best mix {np.sqrt((e**2).mean()):.2f} C | right to the unit: last report {100*(np.abs(y)<.05).mean():.0f} %, best mix {100*(np.abs(g.v-r)<.06).mean():.0f} %")
