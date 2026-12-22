"""Either side under the fair price, 3 to 48 hours before noon (above/between, BTC+ETH, since 1 Nov, price 2 s old): held, sold into the bid at fair, limit sale at fair + 2c"""
import sys, io, contextlib; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
with contextlib.redirect_stdout(io.StringIO()): import vsim
from rest2 import out; from vsize import buys
A=vsim.A.copy(); A["T"]=A["T"].astype(int); A["yes"]=A.yes.astype(bool); days=(A.ts.max()-A.ts.min())/86400
def ln(P,x,h):
    w=20/P.q; d=pd.DataFrame(dict(T=P["T"],r=x*w,f=(x-.9*h)*w)); t=d.groupby("T").f.sum(); return f"{100*d.f.mean()/20:+5.1f}% (t {t.mean()/t.std()*len(t)**.5:+.1f}) ${d.f.sum()/days:+5.1f} raw {d.r.sum()/days:+5.1f}/day sd {d.groupby('T').r.sum().std():.0f}"
for lo,hi in ((180,360),(360,720),(720,1440),(1440,2880)):
    B=A[A.left<=hi]
    for m,q0,q1,nm in ((.03,.3,.95,"either 3c"),(.05,.3,.95,"either 5c"),(.03,.6,.95,"favourites 3c"),(.05,.05,.5,"underdogs 5c")):
        P=buys(B,gap=1800,nmax=5,l0=lo,l1=hi,q0=q0,q1=q1,m=m).copy()
        if len(P)<30: continue
        P["h"]=P.ret-P.hret; print(f"{lo//60:2d}-{hi//60:2d} h {nm:14s} {len(P)/days:4.1f} buys/day | held {ln(P,*out(B,P,'held'))} | into the bid {ln(P,*out(B,P,'taker'))} | limit +2c {ln(P,*out(B,P,'limit',.02))}",flush=True)
