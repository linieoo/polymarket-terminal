"""the gas price: three ways to read Polymarket's ranges out of Kalshi's strikes"""
import json,gzip,numpy as np,pandas as pd,re,datetime as dt
from scipy.stats import norm
from load import lines
X=[x for x in json.load(gzip.open("pairs1.json.gz","rt")) if x["g"]=="gas"]; K={z["k"]:z for z in lines("min1/kalshi.jsonl.gz")}; P={z["slug"]:z for z in lines("min1/poly.jsonl.gz")}
def rng(l):
    n=[float(v) for v in re.findall(r"\d+\.\d+",l)]
    return (-np.inf,n[0]-.0005) if l.startswith("<") else (n[0]-.0005,np.inf) if l.endswith("+") else (n[0]-.0005,round(n[1]-.0009,3)+.0005)      # half a tick beside the numbers
def above(th,st,m,how):
    """P(value over the threshold) from the strikes "above st" (value from st + a tick on)"""
    if th==-np.inf: return 1.
    if th==np.inf: return 0.
    t=st+.0005; m=np.minimum.accumulate(m)
    if how=="straight": return float(np.interp(th,t,m))
    z=norm.ppf(np.clip(m,.004,.996)); return float(norm.cdf(np.interp(th,t,z)))
rows=[]
for x in X:
    k=K[x["k"]]; n=len(k["m"]); st=np.array([z[4] for z in k["m"]]); Q=np.array([[r[0],r[1],np.nan if r[2] is None else r[2],np.nan if r[3] is None else r[3]] for r in k["q"]],float); S={i:(Q[Q[:,1]==i][:,0]*60+k["t0"],Q[Q[:,1]==i][:,2:]/100) for i in range(n)}; close=(dt.datetime.strptime(x["k"][-7:],"%y%b%d")-dt.datetime(1970,1,1)).total_seconds()+4*3600+59*60
    for a,b in zip(x["p"],P[x["slug"]]["p"]):
        lo,hi=rng(a["l"].replace("$","")); won=float(json.loads(a["r"])[0])
        for ts,y,s,yes,w in b["tr"]:
            if ts>=close: continue
            o=np.full((n,2),np.nan)
            for i,(t,v) in S.items():
                j=np.searchsorted(t,ts-60,side="right")-1
                if j>=0: o[i]=v[j]
            m=np.nanmean(o,1); g=np.isfinite(m)
            if g.sum()<5: continue
            old=np.interp(lo+.0004,st[g],np.minimum.accumulate(m[g])) if lo>-9 else 1.; old-=np.interp(hi+.0004,st[g],np.minimum.accumulate(m[g])) if hi<9 else 0.
            f={h:above(lo,st[g],m[g],h)-above(hi,st[g],m[g],h) for h in("straight","normal")}; rows.append((x["k"],a["l"],ts,y,s,yes,won,old,f["straight"],f["normal"],close-ts,np.nanmax(o[:,1]-o[:,0])))
T=pd.DataFrame(rows,columns="k l ts y size yes won1 old straight normal left wide".split()); T["c"]=np.where(T.yes==1,T.y,1-T.y); T["won"]=np.where(T.yes==1,T.won1,1-T.won1); T["fee"]=.05*T.c*(1-T.c); T["pnl"]=T.won-T.c-T.fee; T.to_pickle("gas3.pkl"); days=T.k.nunique()
ls=lambda p:round(float(-np.log(np.clip(np.where(T.won1==1,p,1-p),.005,1)).mean()),4); print("log score of every trade's outcome:",{"price paid":ls(T.y),**{h:ls(T[h]) for h in("old","straight","normal")}})
U=T.drop_duplicates(["k","l"]).copy()
def cap(y,usd=20):
    y=y.sort_values("ts"); y=y.assign(u=y["size"]*y.c); cum=y.groupby(["k","l","yes"]).u.cumsum(); y["take"]=np.clip(usd-(cum-y.u),0,y.u); y=y[y["take"]>0]; y["pn"]=y["take"]/y.c*y.pnl; return y
for h in("old","straight","normal"):
    f=np.where(T.yes==1,T[h],1-T[h]); e=f-T.c-T.fee
    for m in (.02,.03,.04,.06,.08):
        b=cap(T[(e>=m)&(T.c>.02)&(T.c<.98)]); d=b.groupby("k").pn.sum().reindex(T.k.unique()).fillna(0); print(f"{h:9s} from {100*m:.0f}c: {len(b):4d} buys, ${b['take'].sum()/days:5.1f} a day, profit ${d.mean():+6.1f} a day ({100*b.pn.sum()/b['take'].sum():+.0f}%), t {d.mean()/d.std()*days**.5:+.1f}, up {(d>0).sum()}/{days}")
