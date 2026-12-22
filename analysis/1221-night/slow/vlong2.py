"""Where does the last-hours effect begin? v5's rule by hours left, Nov-Dec"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from multi import buys; import vexit
A=pd.read_pickle("wslowA2.pkl"); A=A[A.kind.isin(["above","between"])&(A.left<=800)]; A["T"]=A["T"].astype(int)
for (a,b) in ((15,60),(60,120),(120,180),(180,240),(240,360),(360,540),(540,780)):
    for m in (.04,.06):
        P=buys(A,gap=600,nmax=5,l0=a,l1=b,q0=.3,q1=.95,m=m)
        if len(P)>=30: print(f"{a/60:4.1f}-{b/60:4.1f} h {100*m:.0f}c",vexit.ev([vexit.sell(A,P,0.,nxt=5,wait=10)]),flush=True)
