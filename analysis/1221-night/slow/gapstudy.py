"""Every offer 3c+ under our fair price that the live bots saw tonight (a look every 0.25 s), bought 0.5 s later at the price then asked: what was it worth after 5 min (middle of the book, coin's own move out)? By what we knew when it appeared."""
import gzip, json, numpy as np, pandas as pd, tape, tapeadj, warnings; warnings.filterwarnings("ignore")
from tape import kind, fee, deltas, end_of
def load():
    tape.vols(); M=tape.load(); TM=max(A[-1,0] for A in M.values()); G=[r for r in map(json.loads,gzip.open(tape.D+"/live-slow.jsonl.gz","rt")) if r["type"]=="gap"]; U={k:tapeadj.adjust({k:v},1.)[k][:,2] for k,v in M.items()}; H={k:np.r_[0,np.cumsum(deltas(A[:,0],A[:,1],A[:,2],k)[:-1]*np.diff(np.log(A[:,1])))] for k,A in M.items()}; R=[]
    for g in G:
        k=g["slug"]
        if k not in M: continue
        co,kd=kind(k); A=M[k]; t=A[:,0]; t0=g["from"]; i=np.searchsorted(t,t0,side="right")-1
        if i<1 or t0-t[i]>12: continue
        a=g["after"]; 
        if len(a)<5 or a[0][2] is None: continue
        y=g["yes"]; sg=1 if y else -1; h=np.interp(np.array([t0,t0+5,t0+30,t0+300]),t,H[k]); us=(A[i,2]-U[k][i])*sg; e0=a[0]; fr=fee(co,kd); ask=e0[2]; row=dict(slug=k,coin=co,kind=kd,T=end_of(k),t=t0,yes=y,ask0=g["ask"],fair=g["fair"],edge=g["edge"],left=60*g["left_h"],usd=g["usd"],lasted=g["lasted"],looks=g["looks"],usual=us,fresh=g["edge"]-us,ask=ask,spread0=(e0[2]-e0[1]) if e0[1] else np.nan,fee=fr*ask*(1-ask))
        b0=A[max(i-1,0)]; row["coin5"]=sg*(H[k][i]-H[k][max(i-1,0)])
        for n,j in ((5,2),(30,3),(300,4)):
            f,b,s=a[j]; hh=sg*(h[{5:1,30:2,300:3}[n]]-h[0]); row[f"mid{n}"]=((b+s)/2-hh) if b is not None and s is not None else np.nan; row[f"bid{n}"]=(b-hh) if b is not None else np.nan; row[f"f{n}"]=f-hh
        z=A[-1,2]; done=end_of(k)<TM; row["res"]=((z if y else 1-z)-sg*(H[k][-1]-h[0])) if done else np.nan; row["raw"]=(z if y else 1-z) if done else np.nan; row["own5"]=row["f5"]-g["fair"]; row["own30"]=row["f30"]-g["fair"]
        R.append(row)
    return pd.DataFrame(R)
def s(x,g):
    x=x.astype(float); ok=np.isfinite(x); x=x[ok]; g=g[ok]
    if len(x)<10: return "      -          "
    w=x.groupby(g).agg(["sum","size"]); m=x.mean(); return f"{100*m:+5.2f}c (t {m/max(np.sqrt(((w['sum']-w['size']*m)**2).sum())/len(x),1e-9):+4.1f})"
def row(nm,P):
    c=P.ask+P.fee; print(f"  {nm:40s} {len(P):5d} | worth over cost: middle after 5 s {s(P.mid5-c,P['T'])} 5 min {s(P.mid300-c,P['T'])} | our price after 5 min {s(P.f300-c,P['T'])} | AT THE END {s(P.res-c,P['T'])}, with direction {100*(P.raw-c).mean():+5.1f}c | our price moved in 5 s {100*P.own5.mean():+.1f}c | spread {100*P.spread0.mean():.1f}c")
if __name__=="__main__":
    P=load(); P.to_pickle("far/gaps.pkl"); P["grp"]=np.where(P.kind.isin(["15m","5m"]),P.kind,"slower"); print(len(P),"offers",pd.to_datetime(P.t.min(),unit="s"),pd.to_datetime(P.t.max(),unit="s"))
    for k,g in P.groupby("grp"): row("all "+k,g)
    Q=P[(P.grp=="slower")&(P.ask>=.15)&(P.ask<=.95)&(P.left>=4)].copy(); Q["miss"]=Q.fair-Q.ask-Q.fee<.02; print("== slower markets, 15-95c, 4 min or more left"); row("all",Q); row("price ran away within half a second",Q[Q.miss]); Q=Q[~Q.miss]; row("the rest: bought",Q)
    for c,cuts in (("spread0",(0,.0101,.0201,.0401,1)),("fresh",(-1,0,.01,.02,.03,.05,1)),("usual",(-1,-.02,0,.02,.04,1)),("edge",(.03,.04,.06,.1,1)),("lasted",(-1,.3,1,3,10,60,1e5)),("coin5",(-1,-.01,-.003,.003,.01,1)),("ask",(.15,.3,.5,.7,.95)),("left",(4,15,30,60,120,200)),("usd",(0,5,20,100,1e6))):
        print(" by",c)
        for a,b in zip(cuts[:-1],cuts[1:]): g=Q[(Q[c]>=a)&(Q[c]<b)]; row(f"  {a:g} to {b:g}",g) if len(g)>=10 else None
