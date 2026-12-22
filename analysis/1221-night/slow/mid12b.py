"""The rule and the resting orders with the new 12-hour fair price, by hours left, months and coins"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from rest2 import out,fills; from vsize import buys
A=pd.read_pickle("B12h.pkl"); A["T"]=A["T"].astype(int); A["yes"]=A.yes.astype(bool); days=(A.ts.max()-A.ts.min())/86400
def st(P,x,h,w):
    d=pd.DataFrame(dict(T=P["T"].values,r=x*w,f=(x-.9*h)*w,u=P.q.values*w)); t=d.groupby("T").f.sum(); return f"{100*d.f.sum()/d.u.sum():+5.1f}% (t {t.mean()/t.std()*len(t)**.5:+.1f}) ${d.f.sum()/days:+5.1f} raw {d.r.sum()/days:+5.1f}/day sd {d.groupby('T').r.sum().std():.0f}"
def run(A,lo,hi,kind,m,ex):
    B=A[A.left<=hi]
    if kind=="take": P=buys(B,gap=1800 if lo>=180 else 600,nmax=5,l0=lo,l1=hi,q0=.2,q1=.95,m=m).copy(); P["h"]=P.ret-P.hret; w=(np.minimum(20,P["size"]*P.q)/P.q).values
    else: P=fills(B,m,lo,l1=hi,gap=300 if lo>=180 else 60); w=(P.u/P.q).values
    x,h=out(B,P,*ex); return P,x,h,w
if __name__=="__main__":
    for lo,hi in ((15,180),(180,360),(360,720)):
        for kind,ms in (("take",(.03,.04,.06)),("rest",(.04,.06))):
            for m in ms:
                o=[]
                for en,ex in {"into the bid":("taker",0.),"limit +2c":("limit",.02),"limit +3c":("limit",.03)}.items(): P,x,h,w=run(A,lo,hi,kind,m,ex); o.append(f"{en} {st(P,x,h,w)}")
                print(f"{lo/60:4.1f}-{hi/60:2.0f} h {kind} {100*m:.0f}c {len(P)/days:4.1f}/day | "+" | ".join(o),flush=True)
    print("3-12 h, take 4c, limit +2c, by month and coin")
    P,x,h,w=run(A,180,720,"take",.04,("limit",.02)); mo=pd.to_datetime(P["T"].values,unit="s").strftime("%b"); c=P.coin.values
    for nm,k in {"Nov":mo=="Nov","Dec":mo=="Dec","BTC":c=="btc","ETH":c=="eth","above":(P.kind=="above").values,"between":(P.kind=="between").values,"favourites":P.q.values>=.5,"underdogs":P.q.values<.5}.items(): print(f"  {nm:10s} {k.sum():4d} buys {st(P[k],x[k],h[k],w[k])}")
