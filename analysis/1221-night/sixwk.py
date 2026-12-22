"""The safe rules at prices real takers paid, 1 Nov - 14 Dec (takers.py): 5m every third window, 15m all.   six.py [5m|15m]"""
import sys, glob, io; sys.path[:0]=["/home/user/audit/scripts","/home/user/polymarket-terminal/src"]; import numpy as np, pandas as pd, zstandard, cl90r as c, pickle
from polysim.strategy.fair import WRONG
from scipy.stats import t as TD
def wrong(z,left):
    left=np.clip(left,10,240); z=np.minimum(np.abs(z),6); tail=np.clip(TD.sf(z*np.sqrt(5/3)*1.,5),1e-6,.5) if 0 else np.clip(t5(z),1e-6,.5); a=np.log(tail/(1-tail)); u=np.log(left/60); e=np.maximum(0,60-left)/60; x=sum(k*v for k,v in zip(WRONG,(1.,a,a*u,a*u*u,z,z*u,z*z,u,u*u,e,z*e))); return 1/(1+np.exp(-x))
def t5(z): th=np.arctan(z/np.sqrt(3)); return .5-(th+np.sin(th)*np.cos(th)*(1+2/3*np.cos(th)**2))/np.pi
def load(tag,step):
    X=[]
    for f in sorted(glob.glob(f"/home/user/audit/d/takers/out/takers-{tag}-*.csv.zst")): X.append(pd.read_csv(io.BytesIO(zstandard.ZstdDecompressor().stream_reader(open(f,"rb")).read())))
    X=pd.concat(X); w=X.dropna(subset=["k"]).drop_duplicates("start").set_index("start")[["k","final"]]; X["K"]=X.start.map(w.k); X["fin"]=X.start.map(w.final); X=X[X.K.notna()&X.fin.notna()].copy(); X["left"]=X.start+step-X.ts; X["buyup"]=(X.outcome=="Up")==(X.side=="BUY"); X["q"]=np.where(X.side=="BUY",X.price,1-X.price); X["won"]=(X.buyup==(X.fin>=X.K)).astype(float); X["usd"]=X.q*X["size"]
    return X[(X.left>=8)&(X.left<=245)].reset_index(drop=True)
def state(end,L,floor=4e-5,err=.6):
    """as cl90r.state for any window end (seconds since S0), L seconds before: known are the tape to second i-2 and Binance to i-1"""
    i=end-L; e=end-2; r=L-2; sg=np.maximum(c.sig[i-2],floor); S=np.where(np.isnan(c.bn[i-1]),c.cl[i-2],c.bn[i-1]+c.gap[i-2]); far=r>60; done=np.clip(np.minimum(60-r,60)-1,0,None); A=(c.c0[e-60+done]-c.c0[e-60])/np.maximum(done,1); rest=60-done; m=np.where(far,S,(done*A+rest*S)/60); v=np.where(far,r-40.,rest**3/10800.); return m,np.sqrt((m*sg)**2*v+err*err)
def zpath(W,step,Ls):
    """W: starts, K -> z by second (rows windows, columns Ls)"""
    end=W.index.values.astype(np.int64)-c.S0+step; o=[]
    for L in Ls: m,sd=state(end,np.full(len(end),L)); o.append((m-W.K.values)/sd)
    return np.stack(o,1)
def prep(tag,step):
    X=load(tag,step); W=X.drop_duplicates("start").set_index("start")[["K","fin"]].sort_index(); end=W.index.values-c.S0+step; ok=(end-step-62>7200)&(end<c.n); bad=np.zeros(len(W),bool); bad[ok]=c.nb[end[ok]]-c.nb[end[ok]-step-62]>0; own=np.full(len(W),np.nan); own[ok]=c.tw[end[ok]-step]; W=W[ok&~bad]; Ls=np.arange(248,7,-1); Z=zpath(W,step,Ls); ny=pd.to_datetime(W.index+step-300,unit="s",utc=True).tz_convert("America/New_York"); mi=ny.hour*60+ny.minute; W["us"]=np.asarray((ny.weekday<5)&(mi>=570)&(mi<600)); return X[X.start.isin(W.index)].reset_index(drop=True),W,Z,Ls
def rule(X,W,Z,Ls,name,lag=1,wait=0,l0=10,l1=240,zs=(1.5,1.75,2.),tops=(.95,.98,.99),qmin=.85,edge=None,within=0,usopen=False):
    """first taker trade on the leader's side at a price the rule allowed `lag` seconds before; both then and `wait` seconds back the leader stood"""
    pos=pd.Series(np.arange(len(W)),W.index); r=pos.reindex(X.start).values; j=(248-X.left.values-lag); good=(j-wait>=0); jj=np.clip(j,0,len(Ls)-1); s=np.where(X.buyup,1.,-1.); z=s*Z[r,jj]; low=z.copy()
    for k in range(1,wait+1): low=np.minimum(low,s*Z[r,np.clip(j-k,0,None)])
    left=X.left.values+lag; q=X.q.values; z0=zs[0]; ok=good&(low>=z0)&(left>=l0)&(left<=l1)&(q>=qmin)&(q<=tops[-1])
    for a,t in zip(zs[1:],tops[:-1]): ok&=(q<=t)|(low>=a)
    if edge is not None: ok&=(1-wrong(low,left)-q-.05*q*(1-q)>=edge)
    if not usopen: ok&=~W.us.values[r]
    P=X[ok].assign(z=low[ok]).sort_values(["start","ts"],kind="stable").drop_duplicates("start"); return P
def show(P,name,nW,loss=.89):
    if len(P)<5: print(f"{name:40s} {len(P)} buys"); return
    f=.05*P.q*(1-P.q); ret=np.where(P.won>0,1-P.q-f,-loss*(P.q)-f)/P.q; h=np.asarray(P.start<np.median(P.start)); d=pd.Series(ret).groupby((P.start.values//86400)).mean(); n=len(P); need=(P.q+f).mean()
    print(f"{name:40s} {n:5d} ({100*n/nW:.0f}% of windows) price {P.q.mean():.4f} lost {int((P.won==0).sum()):3d} = {100*(P.won==0).mean():.2f}% | {100*ret.mean():+.2f}% a buy (t {ret.mean()/ret.std()*n**.5:+.1f}) halves {100*ret[h].mean():+.2f}/{100*ret[~h].mean():+.2f} | days up {(d>0).sum()}/{len(d)}")
if __name__=="__main__":
    tag=sys.argv[1] if len(sys.argv)>1 else "5m"; step={"5m":300,"15m":900}[tag]; X,W,Z,Ls=prep(tag,step); print(tag,len(W),"windows",len(X),"trades",pd.to_datetime(W.index.min(),unit="s"),pd.to_datetime(W.index.max(),unit="s"))
    for lag in (1,2):
        print("signal",lag,"s before the trade")
        G=dict(g1=dict(zs=(2.,),tops=(.99,),qmin=.90,l0=20,l1=120),g2=dict(zs=(2.,),tops=(.99,),qmin=.90),g6=dict(),g8=dict(tops=(.95,.98,.98)),g7=dict(tops=(.95,.98,.98),wait=3))
        for k,a in G.items(): show(rule(X,W,Z,Ls,k,lag=lag,**a),k,len(W))
        for e in (0,.005,.01,.015): show(rule(X,W,Z,Ls,"",lag=lag,tops=(.95,.98,.98),edge=e),f"g8 + value edge >= {e}",len(W))
        for e in (0,.005,.01): show(rule(X,W,Z,Ls,"",lag=lag,zs=(1.5,),tops=(.98,),edge=e),f"z>=1.5 any price to .98, edge >= {e}",len(W))
        show(rule(X,W,Z,Ls,"",lag=lag,tops=(.95,.98,.98),wait=3,edge=.005),"g7 + value edge >= .005",len(W))
    show(rule(X,W,Z,Ls,"",tops=(.95,.98,.98),usopen=True)[lambda P:W.us.reindex(P.start).values],"g8 in US-open windows",W.us.sum())
