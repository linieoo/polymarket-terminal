from base import *
import gzip
# short-lead accuracy at the two airports of the probe: WeatherNext 3 against the others (stitched newest runs), hourly, 16 Nov on
R=pd.read_pickle("reports.pkl"); MODS,F=pickle.load(open("fc.pkl","rb")); pb=lambda i:json.loads(gzip.open(f"/home/user/wx/raw/probe/probe-{i}.json.gz").read())
def series(i,key="temperature_2m"):
    out=[]
    for x,s in zip(pb(i),("KLGA","RJTT")):
        t=pd.to_datetime(pd.Series(x["hourly"]["time"]),utc=True).astype("int64").values; t=(t//10**9 if t.max()>10**15 else t); out.append((s,dict((int(a),v) for a,v in zip(t,x["hourly"][key]) if v is not None)))
    return dict(out)
def epoch(iso): return int(dt.datetime.fromisoformat(iso).replace(tzinfo=dt.timezone.utc).timestamp())
def ser(i,key="temperature_2m"): return {s:{epoch(a):v for a,v in zip(x["hourly"]["time"],x["hourly"][key]) if v is not None} for x,s in zip(pb(i),("KLGA","RJTT"))}
W=ser(10); EM=ser(16); W2=ser(18); E1=ser(17,"temperature_2m_previous_day1")
for s in ("KLGA","RJTT"):
    g=R[(R.st==s)&(R.t>=1794834000)&R.typ.isin(["METAR","?"])]; ob={}
    for t,v in zip(g.t,g.v): 
        h=int(round(t/3600)*3600); 
        if abs(t-h)<=700 and (h not in ob or abs(t-h)<ob[h][1]): ob[h]=(v/10,abs(t-h))
    f=F[s]; u0=epoch(f["t0"])-f["off"]; cand={"WN3":W[s],"ECMWF ens mean":EM[s],"WN2 mean":W2[s]}
    for i,m in enumerate(MODS): cand[m]={u0+3600*k:float(v) for k,v in enumerate(f["A"][i,0]) if np.isfinite(v)}
    T0=sorted(set(ob)&set.intersection(*[set(c) for c in cand.values()])); print(s,"hours compared",len(T0),dt.datetime.fromtimestamp(T0[0],dt.timezone.utc),dt.datetime.fromtimestamp(T0[-1],dt.timezone.utc))
    for m,c in cand.items():
        e=np.array([ob[t][0]-c[t] for t in T0]); hr=(np.array(T0)//3600)%24; b=pd.Series(e).groupby(hr).transform("mean").values; print(f"   {m:22s} mean abs error {np.abs(e).mean():.2f}, bias {e.mean():+.2f}, without each hour's bias {np.abs(e-b).mean():.2f}")
