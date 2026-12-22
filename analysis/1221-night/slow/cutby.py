"""Where does the calm rule earn, and where only the fastest? Every position of the sequence simulator with its result, by time left, price, gap, hour, weekday, coin.
cutby.py COIN LAM M -> cutby-COIN.pkl (both modes)"""
import sys, pickle, numpy as np, pandas as pd, adjb, warnings; warnings.filterwarnings("ignore")
c0=sys.argv[1]; lam=float(sys.argv[2]); M0=float(sys.argv[3])/100; YT=-.01; USD=20.
def busy(A,W=300,skip=0):
    """number of trades in this market in the W seconds before each trade"""
    m,_=pd.factorize(A.market.values); o=np.lexsort((A.ts.values,m)); ts=A.ts.values[o].astype(float); mm=m[o]; t0=ts.min(); key=mm*1e7+(ts-t0); a=np.maximum(np.searchsorted(key,key-W),np.searchsorted(mm,mm)); b=np.maximum(np.searchsorted(key,key-skip,side="left"),a); out=np.empty(len(A)); out[o]=b-a; return out
def later(mk,yes,ts,e,late,within=900.):
    seen={}; out=np.zeros(len(e),bool)
    for k in range(len(e)):
        x=(mk[k],yes[k]); t0=seen.get(x)
        if t0 is not None and ts[k]>=t0+late: out[k]=True
        if e[k]:
            if t0 is None or ts[k]-t0>within: seen[x]=ts[k]
        elif t0 is not None and ts[k]>=t0+late: del seen[x]
    return out
out=[]
for kind,cc,A,kw in pickle.load(open(f"seqtabd-{c0}.pkl","rb")):
    b=np.nan_to_num(adjb.base(A,300.)); nn=busy(A); f=A.f.values-lam*b; q=A.q.values; fee=.01*q*(1-q); left=A.left.values; pm=1-q
    for mode,late in (("signal",0.),("late",2.)):
        eb=(f-q-fee>=M0)&(left>=kw["lo"])&(left<=kw["hi"])&(q>=kw["q0"])&(q<=kw["q1"]); ex=(pm-fee-(1-f)>=YT)&(left>=kw["sell_until"]); mk,y,t=A.market.values,A.yes.values,A.ts.values
        if late: eb&=later(mk,y,t,eb,late); ex&=later(mk,y,t,ex,late)
        k=eb|ex; B=A[k]; B=B.assign(nn=nn[k],f=f[k],b=b[k],eb=eb[k],ex=ex[k]).sort_values("ts",kind="stable"); M,ts,yes,qq,sz,won,T,ff,bb,E,X,L,dy,NN=[B[x].values for x in ("market","ts","yes","q","size","won","T","f","b","eb","ex","left","dyes","nn")]
        pos={}; last={}; nb={}; P=[]
        for i in range(len(ts)):
            m,yy=M[i],bool(yes[i]); fe=.01*qq[i]*(1-qq[i])
            if X[i]:
                o=pos.get((m,not yy))
                if o and o[0]>1e-6:
                    x=min(o[0],sz[i]); g=x*(1-qq[i]-fe); c_=o[1]*x/o[0]; o[0]-=x; o[1]-=c_; o[2]["pl"]+=g-c_-o[3]*x+c_; o[2]["sold"]+=x; o[2]["tout"]=ts[i]; continue
            if not E[i] or nb.get(m,0)>=10 or ts[i]<last.get(m,-1e12)+kw["gap_buy"]: continue
            p=pos.get((m,yy)); room=USD-(p[1] if p else 0.); x=min(room/qq[i],sz[i])
            if x*qq[i]<1: continue
            c_=x*(qq[i]+fe); w=bool(won[i]); r=dict(kind=kind,coin=cc,mode=mode,market=m,ts=ts[i],T=T[i],left=L[i],q=qq[i],gap=ff[i]-qq[i]-fe,base=bb[i],nn=NN[i],usd=x*qq[i],pl=x*w-c_,sold=0.,shares=x,tout=T[i],won=w,dy=dy[i]*(1 if yy else -1)); P.append(r)
            if p is None or p[0]<=1e-6: pos[m,yy]=[x,c_,r,float(w)]
            else: p[0]+=x; p[1]+=c_; # later parts of the same order go to the first one's account
            if p is not None and p[0]>1e-6 and p[2] is not r: p[2]["pl"]+=0.
            last[m]=ts[i]; nb[m]=nb.get(m,0)+1
        out.append(pd.DataFrame(P))
O=pd.concat(out); O.to_pickle(f"cutby-{c0}.pkl"); print(c0,len(O),O.groupby("mode").pl.sum().round(0).to_dict(),flush=True)
