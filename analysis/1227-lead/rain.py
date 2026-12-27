"""rain: the same city and day on both exchanges"""
import json,gzip,time,numpy as np,pandas as pd,re,datetime as dt,warnings; warnings.filterwarnings("ignore")
from load import lines
X=[x for x in json.load(gzip.open("pairs1.json.gz","rt")) if x["g"]=="rain"]; K={z["k"]:z for z in lines("min1/kalshi.jsonl.gz")}; P={z["slug"]:z for z in lines("min1/poly.jsonl.gz")}
TZ={"New Orleans":-6,"Houston":-6,"Atlanta":-5,"Seattle":-8,"Los Angeles":-8,"Miami":-5,"San Francisco":-8,"Philadelphia":-5,"Denver":-7,"Boston":-5,"Dallas":-6,"New York City":-5,"Chicago":-6,"Austin":-6,"Washington DC":-5,"Las Vegas":-8}
rows=[]; res=[]
for x in X:
    k=K[x["k"]]; Q=np.array([[r[0],r[1],np.nan if r[2] is None else r[2],np.nan if r[3] is None else r[3]] for r in k["q"]],float); day=dt.datetime.strptime(x["k"][-7:],"%y%b%d")
    for a,b in zip(x["p"],P[x["slug"]]["p"]):
        c=(a["l"] or "").split(",")[0].replace("New York","New York City").replace("City City","City"); i=next((i for i,m in enumerate(k["m"]) if m[1]==c),None)
        if i is None: skipped=globals().setdefault("SK",{}); skipped[c]=skipped.get(c,0)+1; continue
        won=float(json.loads(a["r"])[0]); res.append((x["k"],c,won,k["m"][i][2],a["v"],k["m"][i][6])); z=Q[Q[:,1]==i]; tt=k["t0"]+60*z[:,0]; t0=(day-dt.datetime(1970,1,1)).total_seconds()-3600*TZ.get(c,-6)
        for ts,y,s,yes,w in b["tr"]:
            j=np.searchsorted(tt,ts-60,side="right")-1
            if j<0: continue
            rows.append((x["k"],c,ts,(ts-t0)/3600,y,s,yes,w,z[j,2]/100,z[j,3]/100,won))
R=pd.DataFrame(res,columns="k city won kres pv kv".split()); print(len(R),"city days; results alike:",((R.won==1)==(R.kres=="yes")).mean().round(3),"| differ:",R[(R.won==1)!=(R.kres=="yes")][["k","city","won","kres"]].values.tolist()); print("volume a market: Polymarket $",R.pv.median(),"Kalshi",R.kv.median(),"contracts | rained",R.won.mean().round(2),R.groupby("city").won.mean().round(2).to_dict())
T=pd.DataFrame(rows,columns="k city ts h y size yes w kb ka won1".split()); T["c"]=np.where(T.yes==1,T.y,1-T.y); T["won"]=np.where(T.yes==1,T.won1,1-T.won1); m=(T.kb+T.ka)/2; T["f"]=np.where(T.yes==1,m,1-m); T["wide"]=T.ka-T.kb; T["fee"]=.01*T.c*(1-T.c); T["e"]=T.f-T.c-T.fee; T["pnl"]=T.won-T.c-T.fee; T["usd"]=T.c*T["size"]; T.to_pickle("rain.pkl")
G=T[(T.c>.02)&(T.c<.98)&(T.wide<=.1)]; print(len(T),"trades,",len(G),"between 2 and 98c with a Kalshi price;",round(G.usd.sum()),"dollars in",T.k.nunique(),"days")
def line(x):
    if len(x)<8: return f"{len(x)} buys"
    d=x.groupby("k").pnl.sum(); return f"{len(x):4d} buys (${x.usd.median():.0f} each, ${x.usd.sum():.0f} in all), paid {x.c.mean():.2f}, said {x.f.mean():.2f}, won {x.won.mean():.2f}, {100*x.pnl.mean():+5.1f}c a share (t by day {d.sum()/np.sqrt((d**2).sum()):+.1f}), {100*(x.pnl/x.c).mean():+.0f}% at equal bets"
print("all",line(G)); one=lambda x:x.sort_values("ts").drop_duplicates(["k","city","yes"])
for e in (-.02,0,.01,.02,.04,.06,.1): x=G[(G.e>=e)]; print(f"  from {100*e:+.0f}c: {line(x)}\n        first one a side: {line(one(x))}")
print("gap by hours after midnight (local):"); 
for a,b in ((-24,-12),(-12,0),(0,6),(6,12),(12,18),(18,24),(24,48)): x=G[(G.h>=a)&(G.h<b)]; print(f"   {a:3d} to {b:3d} h: {line(x)} | from 2c first: {line(one(x[x.e>=.02]))}")
print("cities without a partner",globals().get("SK"),"| Kalshi only",sorted({m[1] for k in K.values() if k["k"].startswith("KXRAIN") for m in k["m"]}-set(R.city)))
