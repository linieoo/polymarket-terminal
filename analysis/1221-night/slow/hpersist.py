"""Hourly, either side: does it help to ask that the bargain was already there with a 5 s old price?"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from multi import OLD,NEW,buys; from hexit4 import ev; import vexit
B=dict(gap=300,nmax=5,l0=4,l1=50,q0=.3,q1=.9)
def sel(S,m,m5,mx5=9.):
    A=S[1].copy(); assert len(A)==len(S[4]) and (A.ts.values==S[4].ts.values).all(); ok=(S[4].edge.values>=m5)&(S[4].edge.values<mx5); A["edge"]=np.where(ok,A.edge,-1.); return buys(A,**B,m=m)
for nm,(m,m5,mx) in {"5c now":(.05,-9,9),"5c now, 5 s ago under 1c (fresh jump)":(.05,-9,.01),"5c now, 5 s ago 1-3c":(.05,.01,.03),"5c now and 3c 5 s ago":(.05,.03,9),"5c now and 5c 5 s ago":(.05,.05,9),"4c now and 4c 5 s ago":(.04,.04,9),"3c now and 3c 5 s ago":(.03,.03,9)}.items():
    print(f"{nm:40s} OLD",ev([vexit.sell(OLD[1],sel(OLD,m,m5,mx),0.,nxt=2,minl=1.)]),"| NEW",ev([vexit.sell(NEW[1],sel(NEW,m,m5,mx),0.,nxt=2,minl=1.)]),flush=True)
print("price-age 5 s decides, the trade comes 5 s later at whatever is still 3c+ then:")
