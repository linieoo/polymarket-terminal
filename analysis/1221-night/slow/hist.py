"""Tests of the hourly rule (h3) and the last-two-hours rule (v4) on markets they were not made from (hist2.py downloads).   hist.py h btc | n btc eth sol xrp"""
import sys, glob, io, csv, json, os; sys.path[:0]=["/home/user/audit/hr","/home/user/audit/slow"]; import numpy as np, pandas as pd, zstandard, pickle, slowall, slowlib, mid4, warnings; warnings.filterwarnings("ignore")
from scipy.stats import t as TD; from scipy.optimize import minimize
slowall.START="2026-08-31"; LS=(10,20,30,45,60,90,120,180); LL=np.log(LS)
class Fix:
    """P(above K at T) in the last three hours: volatility with 5 and 15 minutes in it, t tails by horizon; fitted before 1 Nov 2026 (cut: earlier, to stay out of sample)"""
    def __init__(s,coin,cut=None):
        s.Q=mid4.lead(coin); F=s.F=s.Q.F; c=F.cut if cut is None else int((cut-F.t0)//60); s.a=[]; s.nu=[]
        if cut is not None: import lead1; s.refit(c)
        for l in LS:
            i=np.arange(43300,c-l,7); y=(F.lp[i+l]-F.lp[i])/np.sqrt(s.Q.var(i,np.full(len(i),float(l)))); r=minimize(lambda p:-np.mean(TD.logpdf(y*np.exp(p[0]),np.exp(p[1]))+p[0]),[.2,1.6],method="Nelder-Mead"); s.a.append(np.exp(r.x[0])); s.nu.append(np.exp(r.x[1]))
        s.X=slowall.Spot(coin)
    def refit(s,c):
        from lead1 import HS
        F=s.F; Q=s.Q; r2=np.r_[0,np.cumsum(np.diff(F.lp)**2)]; B=[]
        for h in HS:
            i=np.arange(43300,c-h,7); sv=F.cse[i+h]-F.cse[i]; rv=np.log((r2[i+h]-r2[i])/sv+Q.eps); A=np.c_[np.ones(len(i)),Q.L[i]]; b=np.linalg.lstsq(A,rv,rcond=None)[0]; b[0]+=np.log(np.mean((F.lp[i+h]-F.lp[i])**2/sv/np.exp(A@b))); B.append(b)
        Q.b=np.array(B)
    def up(s,t,T,K,S):
        i=np.minimum(s.F.idx(t),len(s.Q.L)-1); h=np.maximum((T-t)/60,1/6); z=np.log(np.maximum(K,1e-9)/S)/np.sqrt(s.Q.var(i,h)); a=np.interp(np.log(np.maximum(h,1)),LL,s.a); nu=np.interp(np.log(np.maximum(h,1)),LL,s.nu); return TD.sf(z*a,nu)
    def value(s,t,T,lo,hi,S): return (s.up(t,T,lo,S) if lo>0 else np.ones(len(t)))-(s.up(t,T,hi,S) if np.isfinite(hi) else 0.)
def join(G,M,T,lag):
    """M: market -> lo hi T win(1 yes); T: market ts yes(bool: this trade buys Yes) q size ; adds f, edge, ret, hret (direction-free)"""
    X=G.X; F=G.F; T=T[(T.ts>X.s0+100)].reset_index(drop=True); n=len(T); p=np.full(n,np.nan); h=np.zeros(n); S=X(T.ts.values-lag); S1h=X(T.ts.values-1); e=2e-4
    for m,ix in T.groupby("market").indices.items():
        r=M.loc[m]; End=float(r["T"]); t=T.ts.values[ix].astype(float); n0=int((t.min()-F.t0)//60)+1; n1=int((End-F.t0)//60); i=np.arange(n0,n1); tm=F.t0+i*60.; p[ix]=G.value(t,End,r.lo,r.hi,S[ix]); s0=S1h[ix]; last=X(End-1)
        dl=lambda tt,ss:(G.value(tt,End,r.lo,r.hi,ss*(1+e))-G.value(tt,End,r.lo,r.hi,ss*(1-e)))/(2*e*ss)
        if len(i)==0: h[ix]=dl(t,s0)*(last-s0); continue
        Sm=X(tm-1); g=np.r_[np.cumsum((dl(tm,Sm)*(np.r_[Sm[1:],last]-Sm))[::-1])[::-1],0.]; k=np.clip(((t-F.t0)//60).astype(int)+1-n0,0,len(g)-1); h[ix]=dl(t,s0)*(np.r_[Sm,last][k]-s0)+g[k]
    J=M.loc[T.market.values]; T["T"]=J["T"].values; win=J.win.values; T["left"]=(T["T"]-T.ts)/60; T["f"]=np.where(T.yes,p,1-p); T["won"]=np.where(T.yes,win,1-win); fee=.01*T.q*(1-T.q); T["edge"]=T.f-T.q-fee; T["ret"]=T.won-T.q-fee; T["hret"]=T.ret-np.where(T.yes,h,-h); return T
def pick(X,d):
    X=X.sort_values(["market","ts"]); 
    if d==0: return X.drop_duplicates("market")
    o=[]
    for _,g in X.groupby("market",sort=False):
        ts=g.ts.values; y=g.yes.values
        for i in range(len(g)):
            j=np.nonzero((ts>=ts[i]+d)&(ts<=ts[i]+d+300)&(y==y[i]))[0]
            if len(j): o.append(g.index[j[0]]); break
    return X.loc[o]
def ln(P,nm):
    if len(P)<15: return print(f"{nm:52s} {len(P)} buys")
    r=P.ret/P.q; h=P.hret/P.q; c=lambda x:(lambda g:g.mean()/g.std()*len(g)**.5)(x.groupby(P["T"]).sum()); a=P["T"]<P["T"].median(); mo=pd.to_datetime(P["T"],unit="s").dt.strftime("%b"); d=(P["T"].max()-P["T"].min())/86400+1; print(f"{nm:52s} {len(P):4d} ({len(P)/d:4.1f}/day) price {P.q.mean():.3f} fair {P.f.mean():.3f} won {P.won.mean():.3f} | raw {100*r.mean():+.1f}% (t {c(r):+.1f}) | direction-free {100*h.mean():+.1f}% (t {c(h):+.1f}) halves {100*h[a].mean():+.1f}/{100*h[~a].mean():+.1f} months",{k:round(100*v,1) for k,v in h.groupby(mo,sort=False).mean().items()})
def load(task,coin):
    M=[]; T=[]
    for f in sorted(glob.glob(f"/home/user/audit/d/hist2/out/{task}-{coin}-*.csv.zst")):
        nm={}; 
        for r in csv.reader(io.StringIO(zstandard.ZstdDecompressor().stream_reader(open(f,"rb")).read().decode())):
            if r[0]=="m": nm[r[1]]=r[4]; M.append((r[4],r[5],int(r[2]),int(r[3]),r[6],r[7]))
            else: T.append((nm[r[1]],int(r[2]),r[3],r[4],float(r[5]),float(r[6]),r[7]))
    return pd.DataFrame(M,columns=["market","question","t0","T","prices","volume"]).drop_duplicates("market").set_index("market"),pd.DataFrame(T,columns=["market","ts","outcome","side","price","size","wallet"])
