import sys; sys.path.insert(0,"/home/user/lead")
from run7 import *
A=pd.read_pickle("/home/user/spec/A.pkl"); A=A[A.c_f.notna()&A.c_f.between(.03,.95)]; cut=A.ts.quantile(.6); print("cut",pd.to_datetime(cut,unit="s"),len(A))
def tab(r,key,name):
    r=r.assign(k=key); g=r.groupby("k",observed=True); q=r.groupby(["k","ev"],observed=True).pn.sum().groupby(level=0,observed=True).agg(["mean","std","count"]); a=lambda d:100*d.groupby("k",observed=True).pn.sum()/d.groupby("k",observed=True).stake.sum()
    print("==",name); print(pd.DataFrame(dict(n=g.size(),wallets=g.w.nunique(),q=q["count"],they=100*g.own.sum()/g.stake.sum(),we=100*g.pn.sum()/g.stake.sum(),t=q["mean"]/q["std"]*q["count"]**.5,early=a(r[r.ts<=cut]),late=a(r[r.ts>cut]))).round(1).to_string())
B=A[A.ON>=10]; print("all with 10+ questions",len(B))
tab(B,pd.cut(B.tp,[-99,-2,-1,0,1,1.5,2,2.5,3,4,99]),"t of their dollars"); tab(B,pd.cut(B.to,[-99,-2,-1,0,1,1.5,2,2.5,3,4,99]),"t of their equal-stake result"); tab(B,pd.cut(B.tf,[-99,-2,-1,0,1,1.5,2,2.5,3,4,99]),"t of following them"); tab(B,pd.cut(B.mf,[-99,-4,-2,-1,0,1,2,3,5,99]),"mean $ of following per question"); tab(B,pd.cut(B.mo,[-99,-4,-2,-1,0,1,2,3,5,10,99]),"mean $ of their own per question at $20 a side")
for n in (3,5,10,20,40):
    x=A[(A.ON>=n)&(A.ON<n*2)]; tab(x,pd.cut(x.to,[-99,0,1,2,3,99]),f"{n} to {n*2-1} questions: t of their equal-stake result")
