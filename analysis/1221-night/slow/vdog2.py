"""Both sides 4c under fair in the last two hours, one buy or several, held or sold at fair; all four sets"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from vdog import O,N; from multi import buys; import vexit
def run(k,d,nx,l=(15,120)):
    R=[]
    for c in ("btc","eth"):
        for S in ([O[c][i] for i in (1,3)],N[c]*2): R.append([vexit.sell(A,buys(A,l0=l[0],l1=l[1],**k),d,nxt=nx).assign(coin=c) for A in S])
    P=[pd.concat([r[j] for r in R]) for j in (0,1)]; return vexit.ev(P),[vexit.ev(r).split("free")[1].split("|")[0].strip() for r in R]
if __name__=="__main__":
    b=dict(q0=.3,q1=.95,m=.04); f=dict(q0=.6,q1=.98,m=.02)
    for nm,k,d,nx,l in (("both 4c, 1 buy, hold",dict(gap=0,nmax=1,**b),9,0,(15,120)),("both 4c, 1 buy, sell",dict(gap=0,nmax=1,**b),0,2,(15,120)),("both 4c, 10 min x5, sell",dict(gap=600,nmax=5,**b),0,2,(15,120)),("both 4c, 5 min x10, sell",dict(gap=300,nmax=10,**b),0,2,(15,120)),("both 4c, 10 min x5, sell +1c",dict(gap=600,nmax=5,**b),.01,2,(15,120)),("both 3c, 10 min x5, sell",dict(gap=600,nmax=5,**{**b,"m":.03}),0,2,(15,120)),("both 4c, 5-120 min, sell",dict(gap=600,nmax=5,**b),0,2,(5,120)),("both 4c, 15-175 min, sell",dict(gap=600,nmax=5,**b),0,2,(15,175)),("fav 2c, 1 buy, hold",dict(gap=0,nmax=1,**f),9,0,(15,120)),("fav 2c, 1 buy, sell",dict(gap=0,nmax=1,**f),0,2,(15,120))):
        a,r=run(k,d,nx,l); print(f"{nm:30s}",a,"| free by set",r,flush=True)
