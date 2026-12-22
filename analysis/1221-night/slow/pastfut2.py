"""The calm rules on takers' trades since 18 November with SHARE of the futures' lead in our price (tables from pastfut.py). pastfut2.py COINS [min trades]"""
import sys, calm2, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
C=sys.argv[1].split(","); R=dict(new=1,q0=.15,q1=.95,lag="f"); S={"v17":dict(lam=0,quiet=.04,busy=.04,yt=-.01),"v28":dict(lam=0,quiet=.02,busy=.02,yt=0),"v19":dict(lam=.5,quiet=.03,busy=.03,yt=-.01),"v22":dict(lam=.5,quiet=.02,busy=.02,yt=-.01),"v25":dict(lam=1,quiet=.02,busy=.02,yt=0)}
def go(a):
    n,mo,be,c=a; o={**R,**S[n],**mo,"fut":be}; r=calm2.one((c,o)); return a,r
MO=(("first",{}),("late",{"late":1}),("against",{"opp":.01}),("against+late",{"opp":.01,"late":1}))
if __name__=="__main__":
    J=[(n,mo,be,c) for n in S for _,mo in MO for be in (0.,.5,1.) for c in C]
    with ProcessPoolExecutor(4) as ex: Z=list(ex.map(go,J,chunksize=4))
    print("coins",C,"| $ a day since 18 November (swing) = % of the money: our price alone | half of the futures' lead | all of it")
    for n in S:
        for nm,mo in MO:
            o=[]
            for be in (0.,.5,1.):
                r=[x for a,x in Z if a[0]==n and a[1]==mo and a[2]==be]; D=sum(x[0] for x in r)["2026-11-18":]; put=sum(x[1] for x in r); nb=sum(x[2] for x in r); o.append(f"{nb/33:4.0f} buys {D.mean():+6.1f} ({D.std():3.0f}) = {100*D.sum()/put:+5.1f}%, worst {D.min():5.0f}")
            print(f"{n:4s} {nm:13s} "+" | ".join(o),flush=True)
