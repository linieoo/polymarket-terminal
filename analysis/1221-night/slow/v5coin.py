"""v5 on one coin's saved table: python3 v5coin.py sol|xrp"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from multi import buys; import vexit
for c in sys.argv[1:]:
    A=pd.read_pickle(f"oos-n-{c}.pkl"); K=dict(q0=.3,q1=.95,m=.04,gap=600,nmax=5,l0=15,l1=175)
    for nm,k,d,nx in (("v5 sell",K,0.,2),("v5 hold",K,9,0),("v5 5c",{**K,"m":.05},0.,2),("v4 hold",dict(q0=.6,q1=.98,m=.02,gap=0,nmax=1,l0=15,l1=120),9,0),("v5 favs",{**K,"q0":.5},0.,2),("v5 dogs",{**K,"q1":.499},0.,2)): print(c,f"{nm:8s} age 1-3 s:",vexit.ev([vexit.sell(A[i],buys(A[i],**k),d,nxt=nx) for i in (1,3)]),flush=True)
    print(c,"v5 sell  age 5 s:  ",vexit.ev([vexit.sell(A[4],buys(A[4],**K),0.,nxt=2)]))
