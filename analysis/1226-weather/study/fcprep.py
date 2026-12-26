from base import *
a=json.loads(Z("wx-fc-archive.json.zst")); MODS="best_match gfs_seamless ecmwf_ifs025 icon_seamless gem_seamless jma_seamless".split()
F={}
for s,x in a.items():
    h=x["hourly"]; t=h["time"]; A=np.full((len(MODS),4,len(t)),np.nan)
    for i,m in enumerate(MODS):
        for d in range(4):
            v=h.get("temperature_2m"+(f"_previous_day{d}" if d else "")+"_"+m)
            if v: A[i,d]=[np.nan if q is None else q for q in v]
    F[s]=dict(t0=t[0],n=len(t),A=A.astype("float32"),off=x["utc_offset_seconds"],elev=x["elevation"])
pickle=__import__("pickle"); pickle.dump((MODS,F),open("fc.pkl","wb"))
print({s:(v["t0"],v["n"]) for s,v in list(F.items())[:3]}); 
miss=np.array([[np.isnan(F[s]["A"][i,d]).mean() for d in range(4)] for s in F for i in range(6)]).reshape(len(F),6,4); print("missing share by model x lead"); print(pd.DataFrame(miss.mean(0),index=MODS).round(3))
# observed daily extremes, local days, tenths C
R=pd.read_pickle("reports.pkl"); us={}
for s,g in R.groupby("st"): c=((g.t//60)%60).value_counts(normalize=True); us[s]=set(c[c>.05].index)
R["routine"]=[(t=="METAR") or (t=="?" and (q//60)%60 in us[s]) for s,q,t in zip(R.st,R.t,R.typ)]
O=[]
for s,g in R[R.routine].groupby("st"):
    if s not in TZ: continue
    z=ZoneInfo(TZ[s]); loc=pd.to_datetime(g.t,unit="s",utc=True).dt.tz_convert(TZ[s]); g=g.assign(d=loc.dt.date,lh=loc.dt.hour+loc.dt.minute/60)
    q=g.groupby("d").agg(n=("v","size"),mx=("v","max"),mn=("v","min")); 
    i=g.groupby("d").v.idxmax(); q["hmx"]=g.loc[i.values].set_index("d").lh; i=g.groupby("d").v.idxmin(); q["hmn"]=g.loc[i.values].set_index("d").lh; q["st"]=s; O.append(q.reset_index())
O=pd.concat(O,ignore_index=True); O.to_pickle("obsday.pkl"); print(len(O), O.n.describe().round(1).to_dict()); print(O.groupby("st").agg(n=("n","median"),hmx=("hmx","median"),hmn=("hmn","median")).T.to_string()[:1500])
