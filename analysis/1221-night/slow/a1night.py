"""Was the older bots' night luck?  Every BTC 5-minute position of the pushed paper runs, with the coin's own move taken out (normal curve, last hour's volatility, average of the last minute).  a1night.py [bot ...]"""
import gzip,json,glob,sys,collections,numpy as np,pandas as pd
from scipy.stats import norm as ND
D="/home/user/audit/d/live"; Z=json.load(gzip.open("/home/user/audit/d/hist2/out/tonight-2026-12-22T0300.json.gz","rt")); s=dict(Z["sec"] if not isinstance(Z["sec"],dict) else Z["sec"].items())["btc"]
T=np.array(sorted(map(int,s))); P=np.array([s[str(t)] for t in T],float); g=np.arange(T[0],T[-1]+1); S=P[np.searchsorted(T,g,side="right")-1]; L=np.log(S); r2=np.r_[0,np.diff(L)]**2; cs=np.r_[0,np.cumsum(r2)]; cp=np.r_[0,np.cumsum(S)]
at=lambda t:int(np.clip(t-g[0],0,len(g)-1)); r5=np.r_[np.zeros(5),L[5:]-L[:-5]]**2; c5=np.r_[0,np.cumsum(r5)]
def vol(i): j=max(0,i-3600); return np.sqrt((c5[i+1]-c5[j])/max(1,i+1-j)/5)
def path(t0,t1,start,end):
    """gain of an Up share from the coin's own moves between two moments, and the fair price at the first"""
    K=(cp[at(start)]-cp[at(start-60)])/60; tot=0.; f0=None
    for t in range(int(t0),int(t1)):
        i=at(t); left=end-t; sd=vol(i)*np.sqrt(max(left-40,15) if left>60 else max(left/3,3)); w=1. if left>60 else left/60
        a=S[i] if left>60 else ((cp[i+1]-cp[at(end-60)])+S[i]*(left-1))/60
        d=np.log(a/K)/sd/max(w,.05) if left<=60 else np.log(a/K)/sd
        if f0 is None: f0=ND.cdf(d)
        tot+=ND.pdf(d)/sd*(L[i+1]-L[i]) if i+1<len(L) else 0.
    return tot,(f0 if f0 is not None else np.nan)
want=set(sys.argv[1:]); R=[]; close=0; miss=collections.defaultdict(lambda:[0,0.])
for f in sorted(glob.glob(D+"/live-2026*.jsonl.gz")):
    if "health" in f: continue
    F=collections.defaultdict(list); st={}; ser={}
    for l in gzip.open(f,"rt"):
        r=json.loads(l)
        if r["type"]=="bot_run": ser[r["bot_id"]]=r["params"].get("series")
        elif r["type"]=="fill": F[r["bot_id"],r["asset"]].append((r["ts"]/1000,1 if r["side"]=="BUY" else -1,r["price_u"]/1e6,r["size_u"]/1e6,float(r.get("fee") or 0),r["liquidity"]))
        elif r["type"]=="settlement": st[r["bot_id"],r["asset"]]=(r["winner"],r["ts"]/1000)
    for (b,a),v in F.items():
        if (b,a) not in st or ser.get(b)!="5m" or want and b not in want: continue
        won,ts=st[b,a]; end=int(ts//300*300); start=end-300
        if start-60<g[0] or end>g[-1] or min(x[0] for x in v)<start-1:
            m=miss[b,"before" if start-60<g[0] else "after" if end>g[-1] else "longer than 5 minutes"]; m[0]+=1; m[1]+=sum(-s_*p*n-fe for _,s_,p,n,fe,_ in v)+(sum(s_*n for _,s_,p,n,_,_ in v) if won else 0.); continue
        d_=np.log((cp[at(end)]-cp[at(end-60)])/(cp[at(start)]-cp[at(start-60)]))*1e4; up=d_>=0; side=1 if won==up else -1
        if abs(d_)<1.5:  # too close to call from Binance's price: the side whose fair price fits what was paid
            fs=[(path(t,t+1,start,end)[1],p) for t,s_,p,n,_,_ in v if s_>0]; side=1 if sum(abs(f0-p) for f0,p in fs)<=sum(abs(1-f0-p) for f0,p in fs) else -1; close+=1
        plain=sum(-s_*p*n-fe for _,s_,p,n,fe,_ in v)+(sum(s_*n for _,s_,p,n,_,_ in v) if won else 0.); put=sum(p*n for _,s_,p,n,_,_ in v if s_>0); h=0.; q=[]
        for t,s_,p,n,_,_ in v:
            x,f0=path(t,end,start,end); h+=side*s_*n*x
            if s_>0: q.append((f0 if side>0 else 1-f0)-p)
        move=abs(np.log(S[at(end)]/S[at(start)]))*1e4; R.append((b,end,plain,plain-h,put,np.mean(q),move,len(v)))
R=pd.DataFrame(R,columns=["bot","end","plain","free","put","gap","move","n"]); R.to_pickle("/tmp/a1night.pkl")
def e(d,c): w=d.groupby("end")[c].sum(); u=d.groupby("end").put.sum(); q=w.sum()/u.sum(); return f"{w.sum():+5.0f} = {100*q:+5.1f}% ±{100*np.sqrt(((w-q*u)**2).sum())/u.sum():4.1f}"
print(f"{'bot':7s} windows   put    plain                 without the coin's direction")
for b,d in sorted(R.groupby("bot"),key=lambda x:-x[1].plain.sum()): print(f"{b:7s} {d.end.nunique():4d} ${d.put.sum():6.0f}  {e(d,'plain')}  | {e(d,'free')} | our normal-curve price less the price paid {100*np.average(d.gap,weights=d.put):+.1f}c")
print("windows too close to call",close); print({k:(v[0],round(v[1])) for k,v in miss.items() if k[0] in ("a1","a1fav","a1fx","a1fv8","s1","g8b","h3b")})
