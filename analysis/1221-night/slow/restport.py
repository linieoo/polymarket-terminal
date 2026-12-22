"""All resting-bid markets together, day by day since 18 November (1 s old price where we have it)"""
import sys, pickle; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, vexit, warnings; warnings.filterwarnings("ignore")
from vsize import buys
rd=pd.read_pickle; hc=pickle.load(open("hc.pkl","rb")); g=lambda f,i:rd(f)[i]
S={"BTC strikes":g("hs-btc.pkl",1),"ETH strikes":g("hs-eth.pkl",1),"noon":rd("B3h.pkl"),"noon SOL":g("oos-n-sol.pkl",1),"BTC hourly":hc[1],"SOL hourly":g("win-u-sol.pkl",0),"ETH daily":g("win-d-eth.pkl",0),"SOL 15m":g("w15b-sol.pkl",0),"XRP 15m":g("w15b-xrp.pkl",0),"ETH 15m":g("w15b-eth.pkl",0)}
def fills(A,m,l0,cap=20.,nmax=10,gap=60):
    B=np.floor((1-A.f-m)*100+1e-9)/100; F=A.copy(); F["mk"]=A.market.astype(str)+A.yes.astype(str); F["yes"]=~A.yes.astype(bool); F["h"]=-(A.ret-A.hret); F["f"]=1-A.f; F["won"]=1-A.won; ok=(1-A.q<=B+1e-9)&(B>=.05)&(B<=.93)&(A.left>=l0); F["q"]=B; F["edge"]=.2; F["ret"]=F.won-F.q; F["hret"]=F.ret-F.h; F=F[ok]; F["m0"]=F.market; F["market"]=F.mk; P=buys(F,gap=gap,nmax=nmax,l0=l0,l1=1e9,q0=.05,q1=.93,m=.1); P["market"]=P.m0; P["u"]=np.minimum(P["size"]*P.q,cap); return P
for m in (.04,.05,.06,.07,.08) if __name__=="__main__" else ():
    for ex in ("held","sold at fair"):
        T=[]
        for nm,A in S.items():
            l0=1.5 if "15m" in nm else 4; P=fills(A,m,l0)
            if len(P)<5: continue
            if ex=="held": r=pd.DataFrame(dict(ts=P.ts,T=P["T"],pnl=P.ret,h=P.h,q=P.q))
            else: r=vexit.sell(A,P,0.,nxt=2,minl=1.); r["pnl"]+=.01*r.q*(1-r.q)
            r["u"]=P.u.values; r["nm"]=nm; T.append(r)
        T=pd.concat(T); T=T[(T.ts>=pd.Timestamp("2026-11-18").timestamp())&(T.ts<pd.Timestamp("2026-12-21").timestamp())]; T["$"]=T.u*T.pnl/T.q; T["f$"]=T.u*(T.pnl-.9*T.h)/T.q; T["d"]=T.ts//86400; D=T.groupby("d")["$"].sum(); F=T.groupby("d")["f$"].sum(); k=T.groupby("nm")["f$"].sum()/33; late=F[F.index>=pd.Timestamp("2026-12-15").timestamp()//86400]
        print(f"{100*m:.0f}c {ex:12s}: {len(T)/33:.0f} fills, ${T.u.sum()/33:.0f} a day, raw ${D.sum()/33:+.0f} (sd {D.std():.0f}, up {100*(D>0).mean():.0f}%, worst {D.min():.0f}), direction-free ${F.sum()/33:+.0f} (t {F.mean()/F.std()*len(F)**.5:.1f}), since 15 Dec ${late.mean():+.0f} | "+", ".join(f"{a} {b:+.0f}" for a,b in k.items()),flush=True)
