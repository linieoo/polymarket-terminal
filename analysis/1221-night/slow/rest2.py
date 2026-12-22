"""Resting bids under our fair price: only fills where the taker went at least one tick through our price (nobody can have been in front of us), and three ways out: held, taker sale at fair, limit sale at fair + y or better."""
import sys, pickle; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, vexit, warnings; warnings.filterwarnings("ignore")
from restport import S, g, hc, rd
def fills(A,m,l0,strict=.005,cap=20.,nmax=10,gap=60,l1=1e9):
    B=np.floor((1-A.f.values-m)*100+1e-9)/100; pm=1-A.q.values; ok=(pm<=B-strict+1e-9)&(B>=.05)&(B<=.93)&(A.left.values>=l0)&(A.left.values<=l1)&(A["size"].values*pm>=1); F=A[ok].copy(); F["b"]=B[ok]; F["side"]=~F.yes.values.astype(bool); F["h1"]=-(F.ret-F.hret); F["w1"]=1-F.won; F["f1"]=1-F.f
    F=F.sort_values(["market","side","ts"],kind="stable"); mk=(F.market.astype(str)+F.side.astype(str)).values; ts=F.ts.values; u=np.minimum(F["size"].values,cap/F.b.values)*F.b.values; keep=np.zeros(len(F),bool); use=np.zeros(len(F)); cur=None
    for i in range(len(F)):
        if mk[i]!=cur: cur,t0,room,n=mk[i],-1e12,cap,0
        if ts[i]>=t0+gap and n<nmax: room=cap; t0=ts[i]; n+=1; new=True
        elif ts[i]>=t0+gap: continue
        if room>=1: use[i]=min(u[i],room); room-=use[i]; keep[i]=use[i]>0
    F["u"]=use; F=F[keep]; return pd.DataFrame(dict(market=F.market,T=F["T"],ts=F.ts,yes=F.side,q=F.b,f=F.f1,won=F.w1,ret=F.w1-F.b,h=F.h1,left=F.left,u=F.u))
def out(A,P,how,y=0.,wait=1,minl=1.):
    """pnl a share, hedge a share"""
    if how=="held": return P.ret.values,P.h.values
    G=A.sort_values(["market","ts"],kind="stable"); mk=G.market.values; s=np.r_[0,np.nonzero(mk[1:]!=mk[:-1])[0]+1,len(mk)]; loc={mk[a]:(a,b) for a,b in zip(s[:-1],s[1:])}; ts=G.ts.values; yes=G.yes.values.astype(bool); q=G.q.values; f=G.f.values; H=(G.ret-G.hret).values; left=G.left.values; sz=(G["size"]*G.q).values; ask=np.ceil((f+y)*100-1e-9)/100; pm=1-q; fee=.01*pm*(1-pm); r1=np.empty(len(P)); h1=np.empty(len(P))
    for k,r in enumerate(P.itertuples()):
        a,b=loc[r.market]; i=slice(a+np.searchsorted(ts[a:b],r.ts+wait),b); same=yes[i]==r.yes; L=left[i]>=minl
        if how=="limit": hit=np.nonzero(same&L&(q[i]>=ask[i]+.004)&(ask[i]<.99))[0]; k0=i.start+hit[0] if len(hit) else -1; px=ask[k0] if k0>=0 else 0; hh=-H[k0] if k0>=0 else 0
        else:
            hit=np.nonzero(~same&L&(pm[i]-fee[i]>=1-f[i]+y))[0]
            if len(hit): nx=np.nonzero(~same&(ts[i]>=ts[i.start+hit[0]]+2))[0]; k0=i.start+nx[0] if len(nx) else -1
            else: k0=-1
            px=pm[k0]-fee[k0] if k0>=0 else 0; hh=H[k0] if k0>=0 else 0
        if k0<0: r1[k],h1[k]=r.ret,r.h
        else: r1[k]=px-r.q; h1[k]=r.h+hh
    return r1,h1
def line(P,x,h,days):
    w=P.u/P.q; d=pd.DataFrame(dict(T=P["T"],r=x*w,f=(x-.9*h)*w,u=P.u)); t=d.groupby("T").f.sum(); return f"{len(P)/days:5.1f} fills ${P.u.sum()/days:5.0f}/day {100*d.f.sum()/w.sum():+5.1f}c (t {t.mean()/t.std()*len(t)**.5:+.1f}) ${d.f.sum()/days:+6.1f}/day raw {d.r.sum()/days:+6.1f}"
if __name__=="__main__":
    for nm,A in S.items():
        l0=1.5 if "15m" in nm else 4; days=(A["T"].max()-A["T"].min())/86400+1
        for m in (.05,.07):
            P=fills(A,m,l0)
            if len(P)<20: continue
            print(f"{nm:11s} {100*m:.0f}c held {line(P,*out(A,P,'held'),days)} | at fair {line(P,*out(A,P,'taker'),days)[23:]} | limit fair {line(P,*out(A,P,'limit'),days)[23:]} | +3c {line(P,*out(A,P,'limit',.03),days)[23:]}",flush=True)
