"""Out-of-sample: the hourly rule on the old Binance-settled hourly series (1 Sep - 17 Nov) and the last-two-hours rule on above/between of Sep-Oct (BTC, ETH) and SOL/XRP (Oct-Dec).
Tables refitted on minutes before 1 Sep 2026 (SOL/XRP: before 1 Oct).   oos.py h btc | n btc|eth|sol|xrp"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import json, re, numpy as np, pandas as pd, hist, slope, slowlib, warnings; warnings.filterwarnings("ignore")
import datetime as dt
CUT={"btc":1788220800,"eth":1788220800,"sol":1790812800,"xrp":1790812800}   # 1 Sep / 1 Oct 2026
def winner(p):
    try: a=[float(x) for x in json.loads(p)]
    except Exception: return np.nan
    return 1. if a==[1.,0.] else 0. if a==[0.,1.] else np.nan
def avg(A5,l0,l1,q0,q1,m,b=None,mx=.15,kinds=None):
    """one buy per market for each price age (0,1,2,3,5 s), averaged"""
    P=pd.concat([hist.pick(A[(A.edge>=m)&(A.edge<mx)&(A.q>=q0)&(A.q<=q1)&(A.left>=l0)&(A.left<=l1)&(A["size"]*A.q>=5)],0) for A in A5])
    if len(P)<40: return f"{len(P)/len(A5):.0f} buys"
    x=(P.ret-P.hret)/P.q; y=P.ret/P.q; X=np.c_[np.ones(len(x)),x]; bb=np.linalg.lstsq(X,y,rcond=None)[0][1]; P["hs"]=y-bb*x; w=P.groupby("market").agg(hs=("hs","mean"),n=("hs","size"),T=("T","first"),r=("ret","mean"),q=("q","mean")); e=w.groupby("T").apply(lambda v:pd.Series(dict(s=(v.hs*v.n).sum(),n=v.n.sum()))); m0=e.s.sum()/e.n.sum(); t=m0/(np.sqrt(((e.s-e.n*m0)**2).sum())/e.n.sum()); k=e.index<np.median(e.index); mo=pd.to_datetime(e.index,unit="s").strftime("%b"); days=(e.index.max()-e.index.min())/86400+1; n5=len(P)/len(A5)
    return f"{n5:4.0f} buys ({n5/days:.1f}/day) q {P.q.mean():.2f} won {P.won.mean():.3f} | raw {100*y.mean():+.1f}% | hedge slope {bb:.2f} | direction-free {100*m0:+.1f}% (t {t:+.1f}) halves {100*e.s[k].sum()/e.n[k].sum():+.1f}/{100*e.s[~k].sum()/e.n[~k].sum():+.1f} "+str({a:round(100*g.s.sum()/g.n.sum(),1) for a,g in e.groupby(mo,sort=False)})
def hourly(coin,cut=True):
    M,T=hist.load("h",coin); G=hist.Fix(coin,CUT[coin] if cut else None); M=M[M["T"]>M.t0]; M["win"]=M.prices.map(winner); st=M["T"]-3600; M["lo"]=G.X(st-1); M["hi"]=np.inf; ok=M.win.notna()&(st>G.X.s0+100)&(M["T"]<=G.X.end); agree=((G.X(M["T"]-1)>=M.lo)==(M.win>0))[ok]; print(coin,"old hourly windows",ok.sum(),"winner agrees with our Binance seconds",round(agree.mean(),4),"trades",len(T),"$",round((T.price*T["size"]).sum()))
    M=M[ok]; T=T[T.market.isin(M.index)]; T=T.assign(yes=(T.outcome=="Up")==(T.side=="BUY"),q=np.where(T.side=="BUY",T.price,1-T.price)).join(M[["T"]],on="market"); T=T[(T.ts<T["T"]-200)&(T.ts>T["T"]-3400)]; return G,M,T[["market","ts","yes","q","size"]]
def strikes(coin,cut=True):
    M,T=hist.load("n",coin); G=hist.Fix(coin,CUT[coin] if cut else None); rows={}
    for s,r in M.iterrows():
        l=(r.question or "").lower(); k=slowlib.money(r.question or ""); lo=hi=np.nan
        if "between" in l and len(k)>=2: lo,hi=k[0],k[1]
        elif "less than" in l or "below" in l: lo,hi=0.,k[0]
        elif ("above" in l or "greater than" in l) and k: lo,hi=k[0],np.inf
        rows[s]=(lo,hi)
    M["lo"]=[rows[s][0] for s in M.index]; M["hi"]=[rows[s][1] for s in M.index]; M["win"]=M.prices.map(winner); ok=M.lo.notna()&M.win.notna()&(M["T"]<=G.X.end)&(M["T"]>G.X.s0+20000); S=G.X(M["T"]+59); agree=(((S>M.lo)&(S<=M.hi))==(M.win>0))[ok]; print(coin,"strike markets",ok.sum(),"of",len(M),"winner agrees",round(agree.mean(),4),"trades",len(T),"$",round((T.price*T["size"]).sum()))
    M=M[ok]; T=T[T.market.isin(M.index)]; T=T.assign(yes=(T.outcome=="Yes")==(T.side=="BUY"),q=np.where(T.side=="BUY",T.price,1-T.price)).join(M[["T"]],on="market"); T=T[(T.ts<T["T"]-120)&(T.ts>T["T"]-10800)]; return G,M,T[["market","ts","yes","q","size"]]
if __name__=="__main__":
    task,coin=sys.argv[1:3]; G,M,T=(hourly if task=="h" else strikes)(coin); M["T"]=M["T"].astype(int); A5=[hist.join(G,M[["lo","hi","T","win"]],T,lag) for lag in (0,1,2,3,5)]; A5=[a.assign(**{"T":a["T"].astype(int)}) for a in A5]; pd.to_pickle(A5,f"oos-{task}-{coin}.pkl")
    if task=="h":
        for m in (.02,.03): 
            for l1 in (50,40,30): print(f"7-{l1} min, .5-.98, edge {m}:",avg(A5,7,l1,.5,.98,m))
        print("4-7 min:",avg(A5,3.5,7,.5,.98,.02)); print("underdogs 7-40 5c:",avg(A5,7,40,.1,.5,.05))
    else:
        for m in (.01,.02,.03): print(f"15-120 min, .6-.98, edge {m}:",avg(A5,15,120,.6,.98,m))
        print("15-180, .5-.98, 2c:",avg(A5,15,180,.5,.98,.02)); print("underdogs .05-.5 5c",avg(A5,15,120,.05,.5,.05))
        for nm,f in (("above",lambda s:"above" in s),("between etc",lambda s:"above" not in s)): B=[a[[f(s) for s in a.market]] for a in A5]; print(nm,avg(B,15,120,.6,.98,.02))
