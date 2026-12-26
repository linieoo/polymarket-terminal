from base import *
pd.set_option("display.width",260); pd.set_option("display.max_columns",40)
# every report since 17 December with the moment it reached aviationweather.gov; does it make a range impossible (dead)?
m=[json.loads(l) for l in Z("wx-metar.jsonl.zst").splitlines()]; rows=[]
for s,t,rec,seen,tv,typ,raw in m:
    v,x=temp(raw)
    if v is None or not rec: continue
    r=dt.datetime.fromisoformat(rec.replace("Z","+00:00")).timestamp(); rows.append((s,t,r,seen,v,typ))
M=pd.DataFrame(rows,columns="st t rec seen v typ".split()).drop_duplicates(["st","t"]).sort_values(["st","t"]); 
M["late"]=(M.rec-M.t)/60; print("receipt after the report's own time, minutes, by station:"); print(M[M.typ=="METAR"].groupby("st").late.describe(percentiles=[.1,.5,.9])[["count","10%","50%","90%"]].round(1).T.to_string())
M.to_pickle("live_metar.pkl")
