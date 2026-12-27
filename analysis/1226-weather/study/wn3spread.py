"""how sure is Google's model of itself? its percentiles at the hour of the day's highest / lowest, today, tomorrow and the day after, against our own spread"""
import io,contextlib,gzip
with contextlib.redirect_stdout(io.StringIO()): from acc import *
d=json.load(gzip.open("/home/user/audit/d/weather1226/wn3/google_weathernext3_ensemble_mean-2026122606.json.gz")); t0=int(dt.datetime.fromisoformat(d["t0"]).replace(tzinfo=dt.timezone.utc).timestamp()); print(list(d["st"]["CYYZ"])); rows=[]
for s,x in d["st"].items():
    m=np.array(x["temperature_2m"],float); p10,p90,p25,p75=(np.array(x["temperature_2m_"+k],float) for k in ("p10","p90","p25","p75")); t=t0+3600*np.arange(len(m))
    for day in (dt.date(2026,12,26),dt.date(2026,12,27),dt.date(2026,12,28),dt.date(2026,12,29)):
        a,b=local_day(s,day); g=np.where((t>=a)&(t<b))[0]
        if len(g)<23: continue
        for k,f in (("high",np.nanargmax),("lowe",np.nanargmin)):
            j=g[f(m[g])]; rows.append((s,day,k,m[j],p90[j]-p10[j],p75[j]-p25[j],(t[j]-1798264800)/3600))
R=pd.DataFrame(rows,columns="st d kind m w80 w50 lead".split()); R["sd"]=R.w80/2.563; R["sd50"]=R.w50/1.349
print(R.groupby(["kind","d"]).agg(n=("sd","size"),lead=("lead","mean"),sd=("sd","mean"),med=("sd","median"),lo=("sd",lambda x:x.quantile(.1)),hi=("sd",lambda x:x.quantile(.9)),sd50=("sd50","mean")).round(2).to_string())
for k in ("high","lowe"): x=R[(R.kind==k)&(R.d==dt.date(2026,12,27))].set_index("st").sd; print(k,x.sort_values().round(2).to_dict())
D=pd.read_pickle("day.pkl"); print("our sd at h=-12:",D[(D.h==-12)].groupby("kind").sd.describe()[["mean","10%","90%"]].round(2).to_dict() if False else D[D.h==-12].groupby("kind").sd.mean().round(2).to_dict())
