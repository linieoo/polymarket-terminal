"""Two years of days: favourites on both sides of the price at the same distance (direction cancels). Is the hedge itself free of a systematic gain?"""
import sys; sys.path.insert(0,"/home/user/audit/slow"); import numpy as np, pandas as pd, fair
F=fair.Fair("BTCUSDT"); n=len(F.ts); rows=[]
ends=np.arange(int(F.t0//86400+45)*86400+17*3600,int(F.ts[-1]),86400)
for hrs in (1,3,8,24):
    for d in (.5,1,1.5,2):
        hs=[];cs=[]
        for T in ends:
            i0=int((T-hrs*3600-F.t0)//60); i=np.arange(i0,i0+hrs*60); t=F.t0+i*60.; S=np.exp(F.lp[i]); S1=np.exp(F.lp[i+1]); TT=np.full(len(t),float(T)); V=np.sqrt(F.var(np.array([i0]),np.array([hrs*60.])))[0]; e=2e-4; H=0;C=0
            for sg in (1,-1):
                K=S[0]*np.exp(sg*d*V); dl=(F.above(t,TT,K,S*(1+e))-F.above(t,TT,K,S*(1-e)))/(2*e*S); h=(dl*(S1-S)).sum(); p=F.above(t[:1],TT[:1],K,S[:1])[0]; w=float(np.exp(F.lp[i0+hrs*60])>K); H+=-sg*h; C+=-sg*(w-p)          # favourite = No for the upper strike, Yes for the lower
            hs.append(H/2);cs.append(C/2)
        hs=np.array(hs);cs=np.array(cs); m=ends>=1793491200; f=lambda v:f"{100*v.mean():+.2f}c (t {v.mean()/v.std()*len(v)**.5:+.1f})"; rows.append((f"{hrs}h",d,len(ends),f(cs),f(hs),f(cs-hs),f(cs[m]),f(hs[m]),f((cs-hs)[m])))
print(pd.DataFrame(rows,columns=["held","distance sd","days","won-fair","hedge gain","hedged","Nov-Dec won-fair","Nov-Dec hedge","Nov-Dec hedged"]).to_string(index=False))
