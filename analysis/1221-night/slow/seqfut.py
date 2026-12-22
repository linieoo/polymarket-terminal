"""The calm rule with a fair price that also uses the futures price (spot moved by B of the futures' gap), plain profit. seqfut.py COIN 5|15 BETA"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, fix15, futlead, noonseq as s, warnings; warnings.filterwarnings("ignore")
c=sys.argv[1]; m_=int(sys.argv[2]); be=float(sys.argv[3]); STEP=60*m_; G=fix15.Fix15(c,cut="2026-11-27",step=300,lefts=[1.5,2,3,4,4.9]) if m_==5 else fix15.Fix15(c)
X,t0,S,F,d=futlead.load(c); T0=t0[0]
if m_==5: L=pd.read_pickle(f"w5-{c}.pkl"); A=L[1]
else: A=pd.read_pickle(f"w15b-{c}.pkl")[0]
A=A[(A.ts>=T0+600)&(A.ts<t0[-1]-5)].sort_values("ts",kind="stable").reset_index(drop=True); A["coin"]=c; A["dyes"]=0.; A["H"]=0.; A["yes"]=A.yes.astype(bool); A["T"]=A["T"].astype(int); Av=lambda t:np.mean([X(t-j) for j in range(1,61)],axis=0); mk=np.unique(A.market); lo=pd.Series(Av(mk),index=mk).reindex(A.market).values; ts=A.ts.values.astype(float); T=A.market.values+STEP-40.
def fair(lag,b,at=None):
    tt=ts-lag if at is None else at; j=(tt-T0).astype(int); Ss=np.exp(S[j]+b*d[j]); p=G.up(np.maximum(ts,tt),T,lo,Ss); return np.where(A.yes,p,1-p)
f={(l,b):fair(l,b) for l in (1,3) for b in (0.,be)}; T1=pd.Timestamp("2026-12-14 15:00").timestamp(); days=lambda X_:X_.market.nunique()/(86400/STEP)
# which fair price is closer to what happened, on all trades (one per market, side and second)
u=~A.duplicated(["market","ts"]); 
for l in (1,3):
    o=[]
    for b in (0.,be): p=np.clip(f[(l,b)],.005,.995); o.append(-(A.won*np.log(p)+(1-A.won)*np.log(1-p)))
    q=np.clip(A.q.values,.005,.995); lm=-(A.won*np.log(q)+(1-A.won)*np.log(1-q)); g=pd.DataFrame({"a":o[0]-o[1],"m":o[1]-lm,"k":A.market})[u].groupby("k").mean(); print(c,m_,"min, price",l,"s old: log loss spot only",round(o[0][u].mean(),4),"with futures",round(o[1][u].mean(),4),"market",round(lm[u].mean(),4),"| futures better by",f"{g.a.mean():+.4f} (t {g.a.mean()/g.a.std()*len(g)**.5:+.1f})")
B=dict(gap_buy=60.,q0=.15,q1=.95,y_take=-.01,side_cap=1.,nbuy=10,cap=1e9,day_cap=1e9,m_bid=1,y_lim=1.,sell_until=.5,lo=1. if m_==5 else 1.5,hi=5. if m_==5 else 13.,coins=(c,))
def show(nm,fb,block=None,late=0.,**k):
    o=[]
    for new in (0,1):
        z=((A.ts>=T1) if new else (A.ts<T1)).values
        if z.sum()<2000: o.append("-"); continue
        Y=A[z].reset_index(drop=True); Y["f"]=fb[z]; R,n,usd,held=s.run(Y,block=None if block is None else block[z],late=late,**{**B,**k}); dd=days(Y); r=R.raw; g=r.groupby(R.index//86400).sum(); o.append(f"{n[0]/dd:4.0f} buys ${usd[0]/dd:5.0f}/day PLAIN {r.sum()/dd:+6.1f} (t {r.mean()/r.std()*len(r)**.5:+.1f}) = {100*r.sum()/max(usd[0],1):+5.1f}%, days up {(g>0).sum():2d}/{len(g):2d}")
    print(f"{c} {m_} min {nm:44s} | before {o[0]} | since {o[1]}",flush=True)
fee=.01*A.q.values*(1-A.q.values); q=A.q.values
for l in (1,3): show(f"spot, {l} s old",f[(l,0.)]); show(f"with futures, {l} s old",f[(l,be)])
show("spot, next trade 2+ s later",f[(1,0.)],late=2.); show("with futures, next trade 2+ s later",f[(1,be)],late=2.)
show("spot, but futures disagree (under 4c with them)",f[(1,0.)],block=(f[(1,be)]-q-fee>=.04)); show("with futures, 6c",f[(1,be)],m_buy=.06); show("with futures, hold",f[(1,be)],y_take=9.)
# what our price does after the signal, with and without the futures
for b in (0.,be):
    e=f[(1,b)]-q-fee; k=(e>=.04)&(q>=.15)&(q<=.95)&(A.left.values>=1.2)&u.values; f0=fair(0,b); w=lambda x:(lambda g:f"{100*x[k].mean():+5.2f} (t {g['sum'].sum()/((g['sum']**2).sum())**.5:+.1f})")(pd.DataFrame({"x":x[k],"k":A.market.values[k]}).groupby("k").x.agg(["sum"])); print("  beta",b,"signals",int(k.sum()),"paid",round(q[k].mean(),3),"our price right after",round(f0[k].mean(),3),"| later minus right after:"," ".join(f"{x} s {w(fair(0,b,np.minimum(ts+x,T-10))-f0)}" for x in (2,5,20,60)),"| won minus right after",w(A.won.values-f0),"| won minus paid",w(A.won.values-q-fee),flush=True)
