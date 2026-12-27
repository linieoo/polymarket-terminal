"""fifteen months of day-old forecasts with clouds, wind and moisture + the reports: one table per station and hour, one per station and day.  -> mos.npz (hours), mosday.pkl (days)"""
import gzip, glob, os
from curve import *            # st, reports_routine, local_day, ...
MOSDIR="/home/user/audit/d/weather1226/mos/"; H0=int(dt.datetime(2025,10,1,tzinfo=dt.timezone.utc).timestamp()); HN=24*((dt.date(2026,12,26)-dt.date(2025,10,1)).days+1); HT=H0+3600*np.arange(HN)
V=["temperature_2m_previous_day1","dew_point_2m_previous_day1","cloud_cover_previous_day1","wind_speed_10m_previous_day1","wind_direction_10m_previous_day1","pressure_msl_previous_day1","precipitation_previous_day1","shortwave_radiation_previous_day1","temperature_2m_previous_day2","temperature_2m"]
SV=["t1","td","cc","ws","wd","p","rr","sw","t2","t0"]
def reps():
    """routine reports of the whole time: the old archive until 1 October 2026, the study's own reports after"""
    out={}
    for s in st:
        f=MOSDIR+f"rep-{s}.json.gz"; a=json.load(gzip.open(f)) if os.path.exists(f) else []; cut=int(dt.datetime(2026,10,1,3,tzinfo=dt.timezone.utc).timestamp())
        t=np.array([x[0] for x in a if x[0]<cut],"int64"); v=np.array([x[1] for x in a if x[0]<cut],float)/10; g=G.get(s)
        if len(t): q=pd.Series((t//60)%60); share=q.map(q.value_counts(normalize=True)).values; k=share>.05; t,v=t[k],v[k]          # the usual minutes of the hour: routine reports
        if g is not None: k=g[0]>=cut; t=np.r_[t,g[0][k]]; v=np.r_[v,g[1][k]]
        o=np.argsort(t,kind="stable"); t,v=t[o],v[o]; k=np.r_[True,np.diff(t)>0] if len(t) else np.zeros(0,bool); out[s]=(t[k],v[k])
    return out
def hourly_obs(R):
    O=np.full((len(st),HN),np.nan,"float32")
    for i,s in enumerate(st):
        t,v=R[s]
        if len(t)<100: continue
        j=np.searchsorted(t,HT); l=np.clip(j-1,0,len(t)-1); r=np.clip(j,0,len(t)-1); lo=np.abs(HT-t[l]); hi=np.abs(t[r]-HT); x=np.where(lo<=hi,v[l],v[r]); far=np.minimum(lo,hi)>600; y=np.interp(HT,t,v); y[(np.minimum(lo,hi)>2400)|(lo>5400)|(hi>5400)]=np.nan; O[i]=np.where(far,y,x)
    return O
def load(models):
    X=np.full((len(models),len(st),len(V),HN),np.nan,"float32")
    for m,n in enumerate(models):
        for i,s in enumerate(st):
            for f in sorted(glob.glob(MOSDIR+f"{n}-{s}.json.gz")+glob.glob(MOSDIR+f"{n}-{s}-20*.json.gz")):
                d=json.load(gzip.open(f)); o=(int(dt.datetime.fromisoformat(d["t0"]).replace(tzinfo=dt.timezone.utc).timestamp())-H0)//3600
                for k,q in enumerate(V):
                    if q in d["v"]:
                        x=np.array(d["v"][q],"float32"); a=max(0,o); e=min(HN,o+len(x)); y=x[a-o:e-o]; X[m,i,k,a:e]=np.where(np.isfinite(y),y,X[m,i,k,a:e])
    return X
if __name__=="__main__":
    M=[m for m in ("icon_seamless","ecmwf_ifs","ecmwf_ifs025","ecmwf_aifs025_single") if glob.glob(MOSDIR+m+"-*")]; R=reps(); O=hourly_obs(R); X=load(M); np.savez("mos.npz",X=X,O=O,M=np.array(M)); print(M,X.shape); 
    for m,n in enumerate(M): print(n,{k:round(float(np.isfinite(X[m][:,i]).mean()),2) for i,k in enumerate(SV)})
    rows=[]
    for i,s in enumerate(st):
        t,v=R[s]; 
        if len(t)<100: continue
        for k in range((dt.date(2026,12,26)-dt.date(2025,10,2)).days+1):
            d=dt.date(2025,10,2)+dt.timedelta(days=k); a,b=local_day(s,d); u=v[np.searchsorted(t,a):np.searchsorted(t,b)]
            if len(u)>=16: rows.append((i,d,a,b,u.max(),u.min(),len(u)))
    D=pd.DataFrame(rows,columns="si d a b mx mn n".split()); D.to_pickle("mosday.pkl"); print(len(D),"station days"); print("reports a station day",D.groupby("si").n.median().describe().round(1).to_dict())
