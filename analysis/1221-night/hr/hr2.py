"""The safe rule on hourly, 4-hour and daily BTC Up/Down windows since 1 Nov, at prices real takers paid. z as in the live model, from exact Chainlink seconds."""
import sys, io, json, glob; sys.path.insert(0,"/home/user/audit/scripts"); import numpy as np, pandas as pd, zstandard
import cl90r as c
D="/home/user/audit/d/updown/out/"
rd=lambda f: io.BytesIO(zstandard.ZstdDecompressor().stream_reader(open(f,"rb")).read())
def markets():
    M=pd.DataFrame([json.loads(l) for l in rd(D+"updown-markets.jsonl.zst").read().decode().splitlines() if l.strip()]); return M
def zfor(E,K,L):
    """z at L (array) seconds before the end E"""
    e=int(E)-c.S0-2; i=int(E)-c.S0-L; r=L-2.; sg=np.maximum(c.sig[i-2],4e-5); S=np.where(np.isnan(c.bn[i-1]),c.cl[i-2],c.bn[i-1]+c.gap[i-2]); done=np.clip(60-r,0,60)-1; done=np.maximum(done,0).astype(int)
    A=(c.c0[e-60+done]-c.c0[e-60])/np.maximum(done,1); rest=60-done; m=np.where(r>60,S,(done*A+rest*S)/60); v=np.where(r>60,r-40.,rest**3/10800.); s=m*sg*np.sqrt(v); return (m-K)/np.sqrt(s*s+.36),m-K
def build(kind,coin="btc",maxleft=1800):
    M=markets(); M=M[(M.kind==kind)&(M.coin==coin)].dropna(subset=["k","final"]).copy(); M["K"]=M.k.astype(float); M["F"]=M.final.astype(float); M["end"]=M.start+M.step; M=M.drop_duplicates("start").set_index("start"); M["up"]=M.F>=M.K
    T=pd.read_csv(rd(D+f"updown-{kind}-{coin}.csv.zst")); T=T.join(M[["end","K","F","up"]],on="start").dropna(subset=["K"]); T["left"]=T.end-T.ts; T=T[(T.left>=3)&(T.left<=maxleft)&(T.end-c.S0<c.n-5)]
    z=np.full(len(T),np.nan); mv=z.copy(); 
    for s,ix in T.groupby("start").indices.items():
        r=T.iloc[ix[0]]; L=T.left.values[ix].astype(int)+1; L=np.maximum(L,3); z[ix],mv[ix]=zfor(r.end,r.K,L)      # what was known a second before the trade
    T["buyup"]=(T.outcome=="Up")==(T.side=="BUY"); T["q"]=np.where(T.side=="BUY",T.price,1-T.price); T["z"]=np.where(T.buyup,z,-z); T["mv"]=np.where(T.buyup,mv,-mv); T["won"]=(T.buyup==T.up).astype(float); T["ret"]=T.won-T.q-.01*T.q*(1-T.q); T["usd"]=T.q*T["size"]; return M,T
if __name__=="__main__":
    for kind in sys.argv[1:]:
        M,T=build(kind); T.to_pickle(f"/home/user/audit/hr/T-{kind}.pkl"); q=M[(M.end-c.S0<c.n-5)&(M.index-c.S0>100)]; tw=c.tw[(q.index.values-c.S0).astype(int)]; tf=c.tw[(q.end.values-c.S0).astype(int)]
        print(kind,len(M),"windows",len(q),"with chainlink; official K minus our TWAP: median",np.nanmedian(q.K-tw).round(3),"p99",np.nanpercentile(np.abs(q.K-tw),99).round(2),"final",np.nanpercentile(np.abs(q.F-tf),99).round(2),"| trades in the last 30 min",len(T),"usd",int(T.usd.sum()))
        for l0,l1 in ((10,240),(240,600),(600,1800)):
            b=T[(T.left>=l0)&(T.left<l1)&T.z.notna()]; print(f" {l0}-{l1} s left"); print(b.groupby(pd.cut(b.z,[-50,-2,-1,0,.5,1,1.5,2,2.5,3,5,100]),observed=True).apply(lambda v:pd.Series({"trades":len(v),"markets":v.start.nunique(),"usd":v.usd.sum(),"q":np.average(v.q,weights=v["size"]),"won":np.average(v.won,weights=v["size"]),"mk won":v.groupby("start").won.mean().mean(),"ret c":100*np.average(v.ret,weights=v["size"])}),include_groups=False).round(3).to_string())
