from base import *
# how long after its time stamp does a routine report reach aviationweather.gov (its own receipt time), and when do the winners act?
rows=[]
for l in Z("wx-metar.jsonl.zst").splitlines():
    s,t,rec,seen,tv,typ,raw=json.loads(l); rows.append((s,t,rec,seen,typ))
M=pd.DataFrame(rows,columns="st t rec seen typ".split()); print(M.head(3).to_string()); 
M["rec"]=np.array([dt.datetime.fromisoformat(str(x).replace("Z","+00:00")).timestamp() if isinstance(x,str) and "T" in x else np.nan for x in M.rec],float)
M["lag"]=(M.rec-M.t)/60; M["our"]=(M.seen-M.t)/60; g=M[(M.typ=="METAR")&M.lag.between(-5,60)]
print("receipt lag, minutes: median by station"); q=g.groupby("st").lag.quantile([.1,.5,.9]).unstack().round(1); print(q.T.to_string()); print("all: 10%% %.1f 50%% %.1f 90%% %.1f; seen by our collector (looks every 5 min) %.1f"%(*g.lag.quantile([.1,.5,.9]),g.our.median()))
g[["st","t","rec","seen"]].to_pickle("reclag.pkl")
