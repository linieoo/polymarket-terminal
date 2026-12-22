"""Tests rules on every offer in the live tape of the slow bots (books-<day>.jsonl.gz: our fair price, bid, ask of all markets in their last 3 hours, every 5 s).
tape.py [EDGE]     direction-free = the coin's own move (delta from the tape x move) taken out"""
from scipy.stats import norm as ND; import os, sys, glob, gzip, json, re, collections, numpy as np, pandas as pd
D="/home/user/audit/d/live"
def lines():
    for f in sorted(glob.glob(D+"/"+os.environ.get("TAPE","live-slow-books-")+"*.jsonl.gz")):
        try:
            for l in gzip.open(f,"rt"):
                try: yield json.loads(l)[:3]  # a 4th element since 22 Dec: the lead of the futures, {coin: basis points}
                except ValueError: pass
        except (EOFError,OSError): pass
def kind(s):
    m=re.match(r"(btc|eth|sol|xrp)-updown-(\w+)-",s)
    if m: return m[1],m[2]
    c={"bitcoin":"btc","ethereum":"eth","solana":"sol","xrp":"xrp"}[re.search(r"bitcoin|ethereum|solana|xrp",s)[0]]; return c,"strikes" if s.endswith("-et") else "daily" if "up-or-down" in s else "noon"
def load():
    M=collections.defaultdict(list)
    for t,sp,mk in lines():
        for k,(f,b,bu,a,au) in mk.items(): M[k].append((t,sp[kind(k)[0]],f,b if b is not None else np.nan,bu,a if a is not None else np.nan,au))
    return {k:np.array(sorted(v),float) for k,v in M.items() if len(v)>20}
MON={m:i+1 for i,m in enumerate("january february march april may june july august september october november december".split())}
def end_of(k):
    m=re.match(r"\w+-updown-(\w+)-(\d+)",k)
    if m: return int(m[2])+{"5m":300,"15m":900,"1h":3600,"4h":14400,"1d":86400}[m[1]]
    m=re.search(r"on-(\w+)-(\d+)-(\d{4})(?:-(\d+)(am|pm)-et)?",k); h=12 if m[4] is None else int(m[4])%12+(12 if m[5]=="pm" else 0); return pd.Timestamp(int(m[3]),MON[m[1]],int(m[2]),h,tz="America/New_York").timestamp()
VOL={}
def deltas(t,S,f,k):
    """gain of a Yes share per unit of ln(price), from what was known then: normal curve, volatility of the last hour"""
    co=kind(k)[0]; vt,vs=VOL[co]; h=np.maximum(end_of(k)-40-t,20.); sd=vs[np.clip(np.searchsorted(vt,t)-1,0,len(vs)-1)]*np.sqrt(h); d=ND.ppf(np.clip(f,.003,.997)); return ND.pdf(d)/sd
def vols():
    P={}
    for t,sp,mk in lines():
        for c0,p in sp.items():
            if p: P.setdefault(c0,[]).append((t,p))
    for c0,v in P.items():
        v=np.array(sorted(v)); r=np.r_[0,np.diff(np.log(v[:,1]))]; dt=np.r_[5,np.diff(v[:,0])]; r2=pd.Series(np.where(dt<60,r*r,0)); T=pd.Series(np.where(dt<60,dt,0)); n=720; VOL[c0]=(v[:,0],np.sqrt((r2.rolling(n,min_periods=60).sum()/T.rolling(n,min_periods=60).sum()).bfill().values))
def c(x,s):
    x=np.asarray(x,float); s=np.asarray(s); ok=np.isfinite(x); x=x[ok]; s=s[ok]
    if len(x)<8: return f"{'-':>13s}"
    w=pd.DataFrame(dict(x=x,s=s)).groupby("s").x.agg(["sum","size"]); m=x.mean(); return f"{100*m:+5.1f}c ({m/max(1e-9,np.sqrt(((w['sum']-w['size']*m)**2).sum())/len(x)):+4.1f})"
FEE={"15m":lambda co:.05 if co=="btc" else .01}
def fee(co,kd): return .05 if (co,kd)==("btc","15m") else .01
def run(M,m,wait=0,q0=.2,q1=.9,gap=60,nmax=5,minl=60):
    out=[]
    for k,A in M.items():
        co,kd=kind(k); fr=fee(co,kd); t,S,f,b,bu,a,au=A.T; dl=deltas(t,S,f,k); hed=np.r_[0,np.cumsum(dl[:-1]*np.diff(np.log(S)))]; end=t[-1]
        for yes in (1,0):
            ask,usd=(a,au) if yes else (1-b,bu/np.maximum(b,1e-3)*(1-b)); bid=b if yes else 1-a; fv=f if yes else 1-f; sg=1 if yes else -1; fe=fr*ask*(1-ask); ed=fv-ask-fe; ok=ed>=.03; last=-1e9; n=0; r=0
            for i in range(len(t)):
                r=(r+1 if i and t[i]-t[i-1]<=12 else 1) if ok[i] else 0
                if not(ed[i]>=m and r>wait and q0<=ask[i]<=q1 and n<nmax and t[i]>=last+gap and end-t[i]>=minl): continue
                last=t[i]; n+=1; p=ask[i]+fe[i]; o={}
                for h in (5,60,300):
                    j=np.searchsorted(t,t[i]+h); o[h]=((bid[j]+ask[j])/2-p-sg*(hed[j]-hed[i])) if j<len(t) and t[j]-t[i]<h+30 else np.nan
                z=np.nonzero((np.arange(len(t))>i)&(bid-fr*bid*(1-bid)>=fv))[0]; z=z[z+1<len(t)]; j=z[0]+1 if len(z) else len(t)-1; v=bid[j]-fr*bid[j]*(1-bid[j]) if len(z) else fv[j]
                if not np.isfinite(v): v=fv[j]
                out.append((k,co,kd,yes,t[i],ask[i],ed[i],usd[i],o[5],o[60],o[300],v-p,v-p-sg*(hed[j]-hed[i]),len(z)>0,(t[j]-t[i])/60))
    return pd.DataFrame(out,columns=["slug","coin","kind","yes","t","ask","edge","usd","m5","m60","m300","pnl","free","sold","hold"])
def slope(M,h):
    R=[]
    for k,A in M.items():
        co,kd=kind(k); t,S,f,b,bu,a,au=A.T; dl=deltas(t,S,f,k); hed=np.r_[0,np.cumsum(dl[:-1]*np.diff(np.log(S)))]; mid=np.where(a-b<=.06,(a+b)/2,np.nan); j=np.searchsorted(t,t+h); i=np.nonzero(j<len(t))[0]; j=j[i]; ok=np.isfinite(mid[i])&np.isfinite(mid[j])&(mid[i]>.08)&(mid[i]<.92)&(t[j]-t[i]<h+30); i=i[ok][::6]; j=j[ok][::6]
        R.append(pd.DataFrame(dict(s=k,co=co,kd=kd,x=f[i]-mid[i],y=mid[j]-mid[i]-(hed[j]-hed[i]))))
    R=pd.concat(R); o=[]
    for g,v in R.groupby(["kd","co"]):
        if len(v)<100: continue
        x,y=v.x.values,v.y.values; b=(x*y).sum()/(x*x).sum(); u=pd.Series(x*(y-b*x)).groupby(v.s.values).sum(); o.append(f"{g[1]} {g[0]} {b:+.2f}±{np.sqrt((u**2).sum())/(x*x).sum():.2f} (gap sd {100*x.std():.1f}c, {v.s.nunique()})")
    print(f"the market's middle moves this part of our gap within {h} s: "+" | ".join(o),flush=True)
if __name__=="__main__":
    vols(); M=load(); T=np.concatenate([a[:,0] for a in M.values()]); print("markets",len(M),"from",pd.to_datetime(T.min(),unit="s"),"to",pd.to_datetime(T.max(),unit="s")); 
    for h in (5,60,300,900): slope(M,h)
    for m in [float(x)/100 for x in sys.argv[1:]] or [.04]:
        for w in (0,1,3):
            P=run(M,m,w); print(f"== {100*m:.0f}c or more, cheap for {5*w}+ s: {len(P)} buys")
            for (kd,co),g in P.groupby(["kind","coin"]):
                print(f"   {kd:8s} {co}: {len(g):4d} buys in {g.slug.nunique():3d} markets, ${g.usd.median():5.0f} there, gap {100*g.edge.mean():.0f}c | middle after 5/60/300 s minus paid {c(g.m5,g.slug)} {c(g.m60,g.slug)} {c(g.m300,g.slug)} | sold at fair: raw {c(g.pnl,g.slug)} direction-free {c(g.free,g.slug)}, sold {g.sold.mean():.0%} after {g.hold.median():.0f} min")
            for nm,j in (("favourites",P.ask>=.5),("underdogs",P.ask<.5)): g=P[j]; print(f"   {nm:12s} {len(g)} direction-free {c(g.free,g.slug)}, middle after 60 s {c(g.m60,g.slug)}")
