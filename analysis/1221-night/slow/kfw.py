"""Kalshi's second opinion in the hourly Up/Down windows"""
import sys,pickle; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, hist, warnings; warnings.filterwarnings("ignore")
from oos import CUT; import kfast
c=sys.argv[1]; P=pd.read_pickle(f"kf-{c}.pkl"); G=hist.Fix(c,CUT[c]); L=pickle.load(open("hc.pkl","rb")) if c=="btc" else None; S=((1,L[1]),(3,L[3])) if c=="btc" else ((3,pd.read_pickle("w4-1h-eth.pkl")),)
for lag,A in S:
    A=A.copy(); A["H"]=(np.round(A["T"]/3600)*3600).astype(int); A=A[A.H.isin(P)]; A["fk"],A["a"],A["b"],A["n"]=kfast.fk(A,P,G,lag,"H"); kfast.report(A,f"{c} hourly windows, prices {lag} s old","H",l0=4,l1=50)
