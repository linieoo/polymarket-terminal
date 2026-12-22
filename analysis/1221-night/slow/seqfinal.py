"""The numbers for the docs: v14 as it was, v16 family, at the signal and with cautious timing; plus the last-3-hours version in September-October"""
import noonseq as s, sys, pandas as pd, pickle
A=s.load(); C=dict(nbuy=10,gap_buy=300.,day_cap=1e9,y_take=0.,side_cap=1.); K={"v14":dict(gap_buy=300.),"v16":{**C,"cap":80.},"v16b":{**C,"usd":50.,"cap":200.},"v16c":{**C,"usd":100.,"cap":400.}}; o={}
for nm,k in K.items():
    for l in (0.,2.):
        R=s.show(f"{nm} {'cautious' if l else 'at the signal'}",A,late=l,**k); o[nm,l]=R; w=R.raw.groupby((R.index-1793000000)//604800).sum(); print("   weeks up",(w>0).sum(),"of",len(w),"deepest fall",round((R.raw.cumsum()-R.raw.cumsum().cummax()).min()),"total",round(R.raw.sum()),"free total",round((R.raw-.9*R.h).sum()))
pickle.dump(o,open("seqfinal.pkl","wb"))
