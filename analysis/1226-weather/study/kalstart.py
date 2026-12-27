"""start file of the bots that follow Kalshi: by how much its result differed from the airport's reports on every day since 20 Oct (degrees C) -> kalshi.json; prints mean and scatter per series.  kalstart.py OUT.json"""
import io,contextlib,sys,json; OUT=sys.argv[1]; sys.argv=["x"]
with contextlib.redirect_stdout(io.StringIO()): from dayeval import *
sys.path.insert(0,"/home/user/polymarket-terminal/src")
from polysim.kalshi import SERIES
R=pd.read_pickle("reports.pkl"); RG={s:(g.t.values,g.v.values/10.) for s,g in R.sort_values("t").groupby("st")}
K=pd.read_pickle("kalshi_h.pkl"); V=K.drop_duplicates(["st","kind","d"]).set_index(["st","kind","d"]).val
E0=meta[meta.date>=dt.date(2026,10,20)]; T0={(m.st,m.date):(m.t0,m.t1) for m in E0.itertuples()}; out={}
for (st,high),ser in SERIES.items():
    kind="high" if high else "lowe"; x={}
    for (s,k,d),v in V.items():
        if s!=st or k!=kind or not np.isfinite(v): continue
        a=dt.datetime(d.year,d.month,d.day)
        t0=T0.get((st,d)); 
        if t0 is None:
            tz={"KATL":5,"KMIA":5,"KLGA":5,"KAUS":6,"KDAL":6,"KHOU":6,"KORD":6,"KDEN":7,"KLAX":8,"KSEA":8,"KSFO":8}[st]-(1 if d<dt.date(2026,11,1) else 0); u=(a-dt.datetime(1970,1,1)).total_seconds()+3600*tz; t0=(u,u+86400)
        g=RG[st]; i,j=np.searchsorted(g[0],t0[0]),np.searchsorted(g[0],t0[1]); y=g[1][i:j]
        if j-i<20: continue
        x[str(d)]=round((v-32)/1.8-(y.max() if high else y.min()),2)
    out[ser]=dict(sorted(x.items())); z=np.clip(np.array(list(x.values())),-3,3); print(ser,st,kind,len(z),"days, mean %.2f scatter %.2f, last days"%(z.mean(),z.std(ddof=1)),list(out[ser].items())[-3:],"over 1.5:",[(k,v) for k,v in out[ser].items() if abs(v)>1.5][:5])
json.dump(out,open(OUT,"w"),separators=(",",":"))
