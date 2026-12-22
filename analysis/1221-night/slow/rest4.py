"""Resting bids under our fair price in the noon strikes, by time left (all trades since 1 Nov, price 2 s old)"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()): import vsim
from rest2 import fills,out,line
A=vsim.A.copy(); print(len(A),A.columns.tolist()[:30]); A["left"]=A.left.astype(float); print(A.left.describe().round(0).to_dict())
A["T"]=A["T"].astype(int); days=(A.ts.max()-A.ts.min())/86400
for lo,hi in ((15,180),(180,720),(720,1440),(1440,4320),(4320,10080)):
    B=A[(A.left<=hi)]
    for m in (.03,.05,.07):
        P=fills(B,m,lo,l1=hi)
        if len(P)<30: continue
        print(f"{lo/60:5.1f}-{hi/60:3.0f} h {100*m:.0f}c held {line(P,*out(B,P,'held'),days)} | at fair {line(P,*out(B,P,'taker'),days)[23:]} | limit fair {line(P,*out(B,P,'limit'),days)[23:]} | +3c {line(P,*out(B,P,'limit',.03),days)[23:]}",flush=True)
