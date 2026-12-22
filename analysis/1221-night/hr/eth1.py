"""ETH hourly windows as an independent check: z from Binance ETH seconds (its own minute average at the start as the price to beat), official winners, real takers' prices."""
import sys, glob, os; sys.path.insert(0,"/home/user/audit/hr"); import numpy as np, pandas as pd, datetime as dt, hr2, hr3
def series(d):
    P=[p for p in sorted(glob.glob(d+"/2026-1[1-2]-*.npy")) if os.path.basename(p)>="2026-11-16"]; s0=int(dt.datetime.fromisoformat(os.path.basename(P[0])[:10]+"T00:00:00+00:00").timestamp()); x=np.concatenate([np.load(p) for p in P]).astype(float); i=np.where(np.isnan(x),0,np.arange(len(x))); return s0,x[np.maximum.accumulate(i)]
def model(x):
    n=len(x); lx=np.log(x)
    def rv(k,w): d=np.zeros(n); d[k:]=np.nan_to_num((lx[k:]-lx[:-k])**2/k); c=np.cumsum(d); o=np.full(n,np.nan); o[w:]=(c[w:]-c[:-w])/w; return np.maximum(o,1e-13)
    return np.exp(.5*(-3.22+.24*np.log(rv(10,60))+.30*np.log(rv(10,300))+.26*np.log(rv(10,5400)))),np.r_[0,np.cumsum(x)]      # 10 s returns also for the first term: Binance's 1 s returns are not smoothed
def table(coin,scale=1.,err=.6/45000,verbose=True):
    s0,x=series("/home/user/audit/d/"+("bin1s_eth" if coin=="eth" else "bin1s")); sig,c0=model(x); M=hr2.markets(); M=M[(M.kind=="1h")&(M.coin==coin)].dropna(subset=["k","final"]).drop_duplicates("start").set_index("start"); M["K"]=M.k.astype(float); M["F"]=M.final.astype(float); M["up"]=M.F>=M.K; M["end"]=M.index+3600
    M=M[(M.index-s0>7000)&(M.end-s0<len(x)-5)]; tw=lambda t:(c0[t-s0]-c0[t-s0-60])/60; a=tw(M.index.values.astype(int)); b=tw(M.end.values.astype(int)); mv=np.log(M.F/M.K).values; mb=np.log(b/a); print(coin,len(M),"windows; official move minus Binance move: sd %.2e, 99%% %.2e; sign differs %.2f%%"%((mv-mb).std(),np.percentile(abs(mv-mb),99),100*np.mean((mb>=0)!=M.up.values))); M["Kb"]=a
    T=pd.read_csv(hr2.rd(hr2.D+f"updown-1h-{coin}.csv.zst")).join(M[["end","K","Kb","F","up"]],on="start").dropna(subset=["K"]); T["left"]=T.end-T.ts; T=T[(T.left>=3)&(T.left<=1800)].copy()
    def z(E,K,L):
        e=int(E)-s0; i=e-L; r=L*1.; S=x[i-1]; s=np.maximum(sig[i-1],4e-5)*scale; done=np.clip(60-r,0,60).astype(int); A=(c0[e-60+done]-c0[e-60])/np.maximum(done,1); rest=60-done; m=np.where(r>60,S,(done*A+rest*S)/60); v=np.where(r>60,r-40.,rest**3/10800.); return (m-K)/(m*np.sqrt(s*s*v+err*err))
    Lg=np.array([200,120,60,30]); Z=np.array([z(E,K,Lg) for E,K in zip(M.end.values,M.Kb.values)]); fz=np.array([ (np.log(b[i])-0) for i in range(len(b))]); 
    zz=np.full(len(T),np.nan)
    for s,ix in T.groupby("start").indices.items(): r=T.iloc[ix[0]]; zz[ix]=z(r.end,r.Kb,T.left.values[ix].astype(int)+1)
    T["buyup"]=(T.outcome=="Up")==(T.side=="BUY"); T["q"]=np.where(T.side=="BUY",T.price,1-T.price); T["z"]=np.where(T.buyup,zz,-zz); T["won"]=(T.buyup==T.up).astype(float); T["ret"]=T.won-T.q-.01*T.q*(1-T.q); T["usd"]=T.q*T["size"]
    for j,L in enumerate(Lg): az=np.abs(Z[:,j]); lead=(Z[:,j]>0)==M.up.values; print(f"  {L}s left: leader wrong by z:"," ".join(f"{lo}-{hi}: {100*(1-lead[(az>=lo)&(az<hi)].mean()):.1f}% ({((az>=lo)&(az<hi)).sum()})" for lo,hi in ((.5,1),(1,1.5),(1.5,2),(2,3),(3,99))))
    return M,T
if __name__=="__main__":
    for coin in ("btc","eth"):
        M,T=table(coin); T.to_pickle(f"/home/user/audit/hr/TB-1h-{coin}.pkl"); b=T[(T.left>=10)&(T.left<=240)&T.z.notna()]
        print(b.groupby(pd.cut(b.z,[-50,-2,-1,0,.5,1,1.5,2,2.5,3,5,100]),observed=True).apply(lambda v:pd.Series({"trades":len(v),"markets":v.start.nunique(),"usd":v.usd.sum(),"q":np.average(v.q,weights=v["size"]),"won":np.average(v.won,weights=v["size"]),"mk won":v.groupby("start").won.mean().mean(),"ret c":100*np.average(v.ret,weights=v["size"])}),include_groups=False).round(3).to_string())
        a=np.abs(T.z.values); p=hr3.pw(a,T.left.values); T["pc"]=np.where(T.z>0,1-p,p); ny=pd.to_datetime(T.end,unit="s",utc=True).dt.tz_convert("America/New_York"); T["nyh"]=ny.dt.hour; T=T[T.z.notna()]
        for m,z0,q0,q1 in ((0,.5,.5,.98),(.01,.5,.5,.98),(.02,.5,.5,.98),(-1,1.5,.85,.98)): hr3.line(hr3.pick(T,m,z0=z0,q0=q0,q1=q1),f"{coin} z>={z0} price {q0}-{q1} edge>={m}")
