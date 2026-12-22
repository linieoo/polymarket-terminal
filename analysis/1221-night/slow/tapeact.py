"""Every live offer of the night with the market's own trades next to it: is an offer worth more where people trade? And our usual gap measured on trades (as in the tests on past trades) instead of on the middle of the book (as the live bots do).
tapeact.py tonight-*.json.gz"""
import sys, gzip, json, numpy as np, pandas as pd, tape, tapeseq, tapeadj, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
from tape import kind, fee, deltas, end_of
LIM=tapeseq.LIM; SHORT=("5m","15m")
def trades(files):
    T={}
    for f in files:
        for m in json.load(gzip.open(f,"rt"))["markets"]:
            x=sorted((float(ts),(out in("Yes","Up"))==(side=="BUY"),float(p) if side=="BUY" else 1-float(p),float(z)) for ts,out,side,p,z,w in m["trades"]); T[m["slug"]]=np.array([(a,b,c,d) for a,b,c,d in x],float).reshape(-1,4)
    return T
def features(M,T,a,b):
    """per market and look: usual gap by the middle, by the last 5 minutes' trades (0 with fewer than 3), trades in 5 min and 1 min, age of the last trade"""
    D={}
    for k,A in M.items():
        if k not in T: continue
        t,S,f,bi,bu,asn,au=A.T; ok=(t>=a+300)&(t<=b-60); X=T[k]; ts,y,q=X[:,0],X[:,1].astype(bool),X[:,2]
        if len(ts): j=np.clip(np.searchsorted(t,ts,side="right")-1,0,len(t)-1); near=np.abs(ts-t[j])<15; g=np.where(near,f[j]-np.where(y,q,1-q),0.); cs=np.r_[0,np.cumsum(g)]; cn=np.r_[0,np.cumsum(near)]
        else: cs=cn=np.zeros(1)
        lo=np.searchsorted(ts,t-300); hi=np.maximum(np.searchsorted(ts,t-3,side="right"),lo); n=cn[hi]-cn[lo]; ut=np.where(n>=3,(cs[hi]-cs[lo])/np.maximum(n,1),0.); now=np.searchsorted(ts,t,side="right"); n5=now-lo; n1=now-np.searchsorted(ts,t-60); age=np.where(now>0,t-ts[np.maximum(now-1,0)] if len(ts) else 1e9,1e9); um=f-tapeadj.adjust({k:A},1.)[k][:,2]; D[k]=dict(ok=ok,ut=ut,um=um,n5=n5,n1=n1,age=age)
    return D
def sim(M,D,o):
    """The calm rule with one record a buy. o: use (plain|mid|trades), lam, m, x, late, usd, n5/n1 (fewest trades), age (oldest last trade), sp (widest spread)"""
    out=[]; m,x,usd,late=o.get("m",.02),o.get("x",0.),o.get("usd",20.),o.get("late",0)
    for k,d in D.items():
        co,kd=kind(k)
        if (kd in SHORT)!=bool(o.get("short")): continue
        A=M[k]; lo,hi=LIM[kd]; fr=fee(co,kd); t,S,f0,b,bu,a,au=A.T; u=d["um"] if o.get("use")=="mid" else d["ut"] if o.get("use")=="trades" else 0.; f=np.clip(f0-o.get("lam",1.)*u,.001,.999); dl=deltas(t,S,f0,k); hed=np.r_[0,np.cumsum(dl[:-1]*np.diff(np.log(S)))]; T=end_of(k); left=(T-t)/60; done=t[-1]>=T-70 or T<=END; allow=d["ok"]&(d["n5"]>=o.get("n5",0))&(d["n1"]>=o.get("n1",0))&(d["age"]<=o.get("age",1e12))&(a-b<=o.get("sp",9.)+1e-9)
        for y in (1,0):
            sg=1 if y else -1; ask,ua,bid,ub,fv=(a,au,b,bu,f) if y else (1-b,bu/np.maximum(b,1e-3)*(1-b),1-a,au/np.maximum(a,1e-3)*(1-a),1-f); e=fv-ask-fr*ask*(1-ask); en=(e>=m)&allow&(left>=lo)&(left<=hi)&(ask>=.15)&(ask<=.95)&(ua>=1); ex=(bid-fr*bid*(1-bid)>=fv+x)&(left>=1)&(bid>0)&d["ok"]; gapok=np.r_[False,np.diff(t)<=40]
            if late: en=en&gapok&np.r_[False,en[:-1]]; ex=ex&gapok&np.r_[False,ex[:-1]]
            pos=[0.,0.,0.]; last=-1e9; n=0; rec=None
            for i in np.nonzero(en|ex)[0]:
                if pos[0]>1e-6 and ex[i]:
                    s=min(pos[0],ub[i]/bid[i]); c=pos[1]*s/pos[0]; h=pos[2]*s/pos[0]; g=s*(bid[i]-fr*bid[i]*(1-bid[i]))-c; rec[8]+=g; rec[9]+=g-(sg*s*hed[i]-h); pos=[pos[0]-s,pos[1]-c,pos[2]-h]; continue
                if not en[i] or n>=10 or t[i]<last+(60 if kd in SHORT else 300): continue
                z=min(usd-pos[1],ua[i])
                if z<1 or z/ask[i]<5: continue
                s=z/ask[i]; pos=[pos[0]+s,pos[1]+s*(ask[i]+fr*ask[i]*(1-ask[i])),pos[2]+sg*s*hed[i]]; last=t[i]; n+=1; rec=[k,co,kd,T,t[i],y,ask[i],z,0.,0.,d["n5"][i],d["n1"][i],d["age"][i],a[i]-b[i],e[i]]; out.append(rec)
            if pos[0]>1e-6: e1=tapeseq.ENDS.get(k,f0[-1]); v=e1 if y else 1-e1; g=pos[0]*v-pos[1]; rec[8]+=g; rec[9]+=g-(sg*pos[0]*hed[-1]-pos[2])
    return pd.DataFrame(out,columns=["slug","coin","kind","T","t","yes","ask","put","raw","free","n5","n1","age","spread","e"])
def show(nm,P):
    if len(P)<5: return print(f"  {nm:58s} {len(P)} buys")
    g=P.groupby("T").free.sum(); q=P.groupby("T").put.sum(); r=P.free.sum()/P.put.sum(); se=np.sqrt(((g-r*q)**2).sum())/P.put.sum(); print(f"  {nm:58s} {len(P):4d} buys ${P.put.sum():6.0f} plain {P.raw.sum():+6.0f} | no direction {P.free.sum():+6.1f} = {100*r:+5.1f}% ± {100*se:.1f}",flush=True)
if __name__=="__main__":
    tape.vols(); M=tape.load(); END=max(A[-1,0] for A in M.values())-5; TR=trades(sys.argv[1:]); a=min(x[0,0] for x in TR.values() if len(x)); b=max(x[-1,0] for x in TR.values() if len(x)); D=features(M,TR,a,b); print(len(D),"markets on both, trades",pd.to_datetime(a,unit="s"),"-",pd.to_datetime(b,unit="s"),"tape to",pd.to_datetime(END,unit="s"))
    J=[(nm,dict(o,late=l)) for l in (0,1) for nm,o in (("v17: our price, 4c",dict(m=.04,x=-.01)),("our price, 2c",dict(m=.02,x=0.)),("v25 live: less the usual gap to the middle, 2c",dict(use="mid",m=.02)),("v25 as tested: less the usual gap to the trades, 2c",dict(use="trades",m=.02)),("half of it (trades), 2c",dict(use="trades",lam=.5,m=.02,x=-.01)),("half of it (middle), 2c = v22",dict(use="mid",lam=.5,m=.02,x=-.01)))]
    R={}
    with ProcessPoolExecutor(4) as ex:
        for (nm,o),P in zip(J,ex.map(sim,*zip(*[(M,D,o) for _,o in J]))): R[nm,o["late"]]=P
    for (nm,l),P in R.items(): show(nm+(" | 5 s later" if l else ""),P)
    for nm in ("our price, 2c","v25 live: less the usual gap to the middle, 2c","v25 as tested: less the usual gap to the trades, 2c"):
        P=R[nm,0]; print("==",nm)
        for c,cuts in (("n5",(0,1,3,10,30,1e9)),("age",(0,5,15,60,300,1e13)),("spread",(0,.011,.021,.041,.081,1))):
            for u,v in zip(cuts[:-1],cuts[1:]): show(f"   {c} {u:g} to {v:g}",P[(P[c]>=u)&(P[c]<v)])
