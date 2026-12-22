"""The noon rules (v14) trade by trade with one book of positions: real sizes in and out, limits per market side, per day and on the exposure. Tests the ways in and out honestly.
Each real taker trade is an event: he buys side y at q (size s), so an offer of y at q was there (we could have had it), and our own orders at a worse price would have been filled first."""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, os, warnings; warnings.filterwarnings("ignore")
def load(fn="B12j.pkl"):
    c="seq-"+fn
    if os.path.exists(c): return pd.read_pickle(c)
    import fix12, slowlib; from scipy.stats import t as TD
    A=pd.read_pickle(fn); A["T"]=A["T"].astype(int); A["yes"]=A.yes.astype(bool); A=A[(A.left>=2)&(A.left<=720)].sort_values("ts",kind="stable").reset_index(drop=True); M=slowlib.markets(); d=np.zeros(len(A))
    for coin in ("btc","eth"):
        Q,F,var,par=fix12.model(coin); k=(A.coin==coin).values; X=A[k]; m=M.reindex(X.market); lo,hi=m.lo.values.astype(float),m.hi.values.astype(float); ii=np.minimum(F.idx(X.ts.values.astype(float)),len(Q.L)-1); h=X.left.values; sd=np.sqrt(var(ii,h)); LS=fix12.LS; a=np.interp(np.log(h),np.log(LS),[p[0] for p in par]); nu=np.interp(np.log(h),np.log(LS),[p[1] for p in par]); S=X.S.values
        def p(s): up=lambda K:TD.sf(np.log(np.maximum(K,1e-9)/s)/sd*a,nu); return np.where(lo>0,up(lo),1.)-np.where(np.isfinite(hi),up(np.where(np.isfinite(hi),hi,1.)),0.)
        d[k]=(p(S*1.002)-p(S*.998))/.004*.01
    A["dyes"]=d; A["H"]=A.ret-A.hret; A=A[["market","T","ts","yes","q","f","won","size","left","coin","H","dyes","wallet"]]; A.to_pickle(c); return A
DEF=dict(usd=20.,m_buy=.04,m_bid=.05,y_lim=.02,y_take=.02,side_cap=5.,nbuy=5,gap_buy=600,gap_bid=60,cap=80.,day_cap=900.,lo=15.,hi=720.,q0=.2,q1=.95,share=1.,b0=.05,b1=.93,strict=.004,sell_until=2.,coins=("btc","eth"),late=0.,late_any=0)
def run(A,block=None,**kw):
    c={**DEF,**kw}; f=A.f.values; q=A.q.values; left=A.left.values; pm=1-q; fo=1-f; fee=c.get("fee",.01)*q*pm; ask=np.ceil((f+c["y_lim"])*100-1e-9)/100; bid=np.floor((fo-c["m_bid"])*100+1e-9)/100; inw=(left>=c["lo"])&(left<=c["hi"])
    e_sale=(q>=ask+c["strict"])&(ask<.99)&(left>=c["sell_until"]) if c["y_lim"]<1 else np.zeros(len(A),bool); e_bid=inw&(pm<=bid-c["strict"])&(bid>=c["b0"])&(bid<=c["b1"]) if c["m_bid"]<1 else np.zeros(len(A),bool); e_buy=inw&(f-q-fee>=c["m_buy"])&(q>=c["q0"])&(q<=c["q1"]); e_buy=e_buy if block is None else e_buy&~block; e_exit=(pm-fee-fo>=c["y_take"])&(left>=c["sell_until"])
    ok=np.isin(A.coin.values,c["coins"]); K=np.nonzero((e_sale|e_bid|e_buy|e_exit)&ok)[0]; mk,mu=pd.factorize(A.market.values); T=A["T"].values; ts=A.ts.values; yes=A.yes.values; sz=A["size"].values*c["share"]; H=A.H.values; D=A.dyes.values; won=A.won.values; co,_=pd.factorize(A.coin.values)
    if c["late"]:
        # an offer (or a bid) that was good at one trade is acted on at the next trade of the same kind, 2+ s later: buys only if it is still good, sales too (late_any=1: at whatever that trade paid)
        key=mk*2+yes; 
        def later(e,within=900.):
            seen={}; out=np.zeros(len(e),bool)
            for k in range(len(e)):
                x=key[k]; t0=seen.get(x)
                if t0 is not None and ts[k]>=t0+c["late"]:
                    out[k]=True
                if e[k]:
                    if t0 is None or ts[k]-t0>within: seen[x]=ts[k]
                elif t0 is not None and ts[k]>=t0+c["late"]: del seen[x]
            return out
        l_buy=later(e_buy); l_exit=later(e_exit); e_buy=e_buy&l_buy; e_exit=(l_exit&(left>=c["sell_until"])) if c["late_any"] else e_exit&l_exit
        K=np.nonzero((e_sale|e_bid|e_buy|e_exit)&ok)[0]
    pos={}; nb={}; lastb={}; lastbid={}; spent={}; expo=np.zeros(2); ex={}; raw={}; hed={}; n=np.zeros(4); usd=np.zeros(4); open_=0.; peak=0.; bym=[]
    curT=[None]
    for k in K:
        y=yes[k]; m=mk[k]; s=sz[k]; t=T[k]; g=co[k]; dy=D[k]*(1 if y else -1)
        # exposure bookkeeping: value at the last seen slope per market
        a=pos.get((m,y)); o=pos.get((m,not y))
        if e_sale[k] and a and a[0]>1e-6:
            x=min(a[0],s); cost=a[1]*x/a[0]; raw[t]=raw.get(t,0)+x*ask[k]-cost; hed[t]=hed.get(t,0)+(a[2]/a[0]-H[k])*x; a[2]-=a[2]*x/a[0]; a[0]-=x; a[1]-=cost; n[2]+=1; usd[2]+=cost; spent[(g,t)]-=cost; ex[(m,y)]=(a[0]*dy,g,t); continue
        if e_exit[k] and o and o[0]>1e-6:
            x=min(o[0],s); cost=o[1]*x/o[0]; raw[t]=raw.get(t,0)+x*(pm[k]-fee[k])-cost; hed[t]=hed.get(t,0)+(o[2]/o[0]+H[k])*x; o[2]-=o[2]*x/o[0]; o[0]-=x; o[1]-=cost; n[3]+=1; usd[3]+=cost; spent[(g,t)]-=cost; ex[(m,not y)]=(-o[0]*dy,g,t); continue
        for kind in (0,1):
            if kind==0:
                if not e_buy[k] or nb.get(m,0)>=c["nbuy"] or ts[k]<lastb.get(m,-1e12)+c["gap_buy"]: continue
                side,px,cost1=y,q[k],q[k]+fee[k]; room=c["usd"]
            else:
                side=not y
                if not e_bid[k] or ts[k]<lastbid.get((m,side),-1e12)+c["gap_bid"]: continue
                px=cost1=bid[k]; room=c["usd"]
            p=pos.get((m,side)); held=p[1] if p else 0.; room=min(room,c["usd"]*c["side_cap"]-held,c["day_cap"]-spent.get((g,t),0.))
            x=min(room/px,s)
            if x*px<1: continue
            net=sum(v[0] for v in ex.values() if v[1]==g and v[2]==t); dd=dy*(1 if side==y else -1)*x
            if abs(net+dd)>c["cap"] and abs(net+dd)>=abs(net): continue
            if p is None: p=pos[(m,side)]=[0.,0.,0.,t,won[k]*(side==y)+(1-won[k])*(side!=y),k]
            hh=H[k]*(1 if side==y else -1); p[0]+=x; p[1]+=x*cost1; p[2]+=hh*x; spent[(g,t)]=spent.get((g,t),0.)+x*cost1; ex[(m,side)]=(p[0]*dy*(1 if side==y else -1),g,t); n[kind]+=1; usd[kind]+=x*px
            bym.append((t,sum(v for (g1,t1),v in spent.items() if t1==t)))
            if kind==0: nb[m]=nb.get(m,0)+1; lastb[m]=ts[k]
            else: lastbid[(m,side)]=ts[k]
    held=0.
    for (m,side),p in pos.items():
        if p[0]>1e-6: raw[p[3]]=raw.get(p[3],0)+p[0]*p[4]-p[1]; hed[p[3]]=hed.get(p[3],0)+p[2]; held+=p[1]
    # hedge: H of a share is the hedge's result from the trade to the end, so subtract it
    TT=sorted(set(T.tolist())); R=pd.DataFrame({"raw":[raw.get(t,0.) for t in TT],"h":[hed.get(t,0.) for t in TT]},index=TT); R.attrs["peak"]=pd.DataFrame(bym,columns=["T","open"]).groupby("T").open.max(); return R,n,usd,held
def show(nm,A,**kw):
    R,n,usd,held=run(A,**kw); d=len(R); free=R.raw-.9*R.h*HS; r=R.raw; print(f"{nm:44s} {n[0]/d:4.1f} buys {n[1]/d:4.1f} bids ${(usd[0]+usd[1])/d:5.0f}/day | raw {r.mean():+6.1f} sd {r.std():4.0f} up {100*(r>0).mean():3.0f}% worst {r.min():6.0f} | free {free.mean():+6.1f} sd {free.std():4.0f} t {free.mean()/free.std()*d**.5:+.1f} = {100*free.sum()/max(usd[0]+usd[1],1):+.1f}% | out: limit {100*usd[2]/(usd[0]+usd[1]):.0f}% bid {100*usd[3]/(usd[0]+usd[1]):.0f}% end {100*held/(usd[0]+usd[1]):.0f}%",flush=True); return R
HS=1.
if __name__=="__main__":
    A=load(); print(len(A),A["T"].nunique(),"noons"); R=show("v14 as it runs",A); print("corr raw, hedge",np.corrcoef(R.raw,R.h)[0,1].round(2),"slope",np.polyfit(R.h,R.raw,1)[0].round(2))
