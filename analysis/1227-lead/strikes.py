"""gas price and approval: Kalshi's strikes turned into the chance of Polymarket's ranges"""
import json,gzip,time,numpy as np,pandas as pd,re,warnings; warnings.filterwarnings("ignore")
from load import lines
X=[x for x in json.load(gzip.open("pairs1.json.gz","rt")) if x["g"] in("gas","approval")]; K={z["k"]:z for z in lines("min1/kalshi.jsonl.gz")}; P={z["slug"]:z for z in lines("min1/poly.jsonl.gz")}; T=[]; bad=0; res=[]
def rng(l):
    """Polymarket's range as (over this, up to this) on the number's own grid"""
    n=[float(v) for v in re.findall(r"\d+\.?\d*",l)]
    if l.startswith("<"): return -9e9,n[0]
    if l.endswith("+"): return n[0],9e9
    return (n[0],n[1]) if len(n)>1 else (n[0],n[0])
for x in X:
    k=K[x["k"]]; Q=np.array([[r[0],r[1],np.nan if r[2] is None else r[2],np.nan if r[3] is None else r[3]] for r in k["q"]],float); gas=x["g"]=="gas"; n=len(k["m"]); tick=.001 if gas else .1
    S={i:(Q[Q[:,1]==i][:,0]*60+k["t0"],Q[Q[:,1]==i][:,2:]/100) for i in range(n)}
    def book(ts):
        o=np.full((n,2),np.nan)
        for i,(t,v) in S.items():
            j=np.searchsorted(t,ts,side="right")-1
            if j>=0: o[i]=v[j]
        return o
    for a,b in zip(x["p"],P[x["slug"]]["p"]):
        try: lo,hi=rng(a["l"].replace("$","").replace(" ",""))
        except Exception: bad+=1; continue
        won=float(json.loads(a["r"])[0]) if a["r"] else np.nan; tw=[]
        for ts,y,s,yes,w in b["tr"]:
            o=book(ts-60); m=o.mean(1); wd=o[:,1]-o[:,0]
            if gas:      # above strike s: P(range) = P(> lo - a tick) - P(> hi)
                st=np.array([z[4] for z in k["m"]],float); g=np.isfinite(m); 
                if g.sum()<3: continue
                f=lambda v:1. if v<-1e8 else 0. if v>1e8 else np.interp(v,st[g],np.minimum.accumulate(m[g]),left=np.nan,right=np.nan)
                p=f(lo-.0001)-f(hi if hi>1e8 or a["l"].startswith("<") is False else hi-.0001); wide=np.nanmax(wd)
            else:
                p=0.; ok=True; tot=np.nansum(m)
                for i,z in enumerate(k["m"]):
                    fl,cp=z[4],z[5]; L=fl if z[3]=="between" else cp-.1 if z[3]=="less" else fl+.1      # the outer ones count as one step beyond
                    if np.isfinite(m[i]) and L>=lo-1e-6 and (L<=hi+1e-6 if not a["l"].startswith("<") else L<hi-1e-6): p+=m[i]
                p/=tot if tot>.5 else np.nan; wide=np.nansum(wd)/2
            T.append((x["g"],x["k"],x["slug"],a["l"],ts,(x["end"]-ts)/3600,y,s,yes,p,wide,won))
T=pd.DataFrame(T,columns="g k slug l ts left y size yes p wide won1".split()); T=T[T.p.notna()]; T["c"]=np.where(T.yes==1,T.y,1-T.y); T["f"]=np.where(T.yes==1,T.p,1-T.p); T["won"]=np.where(T.yes==1,T.won1,1-T.won1); T["fee"]=np.where(T.g=="gas",.05,.01)*T.c*(1-T.c); T["e"]=T.f-T.c-T.fee; T["pnl"]=T.won-T.c-T.fee; T["usd"]=T.c*T["size"]; G=T[(T.c>.02)&(T.c<.98)]; print("ranges unread",bad)
def line(x):
    if len(x)<8: return f"{len(x)} buys"
    d=x.groupby("k").pnl.sum(); return f"{len(x):4d} buys (${x.usd.median():.0f} each, ${x.usd.sum():.0f}), paid {x.c.mean():.2f}, said {x.f.mean():.2f}, won {x.won.mean():.2f}, {100*x.pnl.mean():+5.1f}c (t by day {d.sum()/np.sqrt((d**2).sum()):+.1f}), {100*(x.pnl/x.c).mean():+.0f}%"
one=lambda x:x.sort_values("ts").drop_duplicates(["slug","l","yes"])
for g,z in G.groupby("g"):
    print(g,z.k.nunique(),"events; log score",{"Kalshi":round(float(-np.log(np.clip(np.where(z.won==1,z.f,1-z.f),.01,1)).mean()),3),"price paid":round(float(-np.log(np.clip(np.where(z.won==1,z.c,1-z.c),.01,1)).mean()),3)}); print("  all",line(z))
    for e in (0,.02,.04,.08): x=z[z.e>=e]; print(f"  from {100*e:.0f}c {line(x)}\n      first one a side {line(one(x))}")
print("\n=== gas only while Kalshi trades (until 04:59 UTC of the day)")
import datetime as dt
g=G[G.g=="gas"].copy(); g["close"]=[(dt.datetime.strptime(k[-7:],"%y%b%d")-dt.datetime(1970,1,1)).total_seconds()+4*3600+59*60 for k in g.k]; z=g[g.ts<g.close]; z.to_pickle("gas.pkl"); a=g[g.ts>=g.close]
print("log score",{"Kalshi":round(float(-np.log(np.clip(np.where(z.won==1,z.f,1-z.f),.01,1)).mean()),3),"price paid":round(float(-np.log(np.clip(np.where(z.won==1,z.c,1-z.c),.01,1)).mean()),3)}); print("  all before",line(z)); print("  after Kalshi's close",line(a))
for e in (0,.01,.02,.03,.04,.06,.08,.12): x=z[z.e>=e]; print(f"  from {100*e:.0f}c {line(x)}\n      first one a side {line(one(x))}")
