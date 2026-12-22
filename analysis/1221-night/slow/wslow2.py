"""What do the good slow traders do, and does copying them later pay?"""
import numpy as np, pandas as pd, sys
A=pd.read_pickle("wslowA.pkl"); S=pd.read_pickle("wslow.pkl"); A["lefth"]=(A["T"]-A.ts)/3600
G=S[(S.t0>1.7)].index; print("picked on November:",len(G))
def tb(X,g):
    a=X.groupby(g,observed=True).agg(n=("h","size"),usd=("usd","sum"),q=("q","mean"),h=("h","sum"),pnl=("pnl","sum")); a["roi%"]=100*a.h/a.usd; a["raw%"]=100*a.pnl/a.usd; d=X.assign(g=X[g] if isinstance(g,str) else g).groupby(["g","T"],observed=True).h.sum().reset_index().groupby("g",observed=True).h; a["t"]=d.apply(lambda v:v.mean()/v.std()*len(v)**.5); return a.round(2)
X=A[A.wallet.isin(G)&A.half]; print("== November's good wallets in December"); X=X.assign(lb=pd.cut(X.lefth,[0,.5,2,6,24,48,96,400]),qb=pd.cut(X.q,[0,.05,.2,.4,.6,.8,.95,1]),eb=pd.cut(X.edge,[-1,-.05,-.02,-.01,0,.01,.02,.05,1]))
for g in ("kind","coin","lb","qb","eb"): print(tb(X,g).to_string())
print("== one by one (December)"); W=["0xab155a20ff29debee4128e9dd1ea6ab8541c46e5","0x6fd089a1556cdda1ad5efef08f997a03c7c0a85b","0x17dbae6fecba1c02bd673887b3cd94b75529c1e8","0x530e6c4f8250a4247173efb981d46d3081d1cc11","0x55be7aa03ecfbe37aa5460db791205f7ac9ddca3","0x388537259dc9e693c1c9b96fdf07a63f6b7aca77","0xa6d16ec668c14ee2e9c126aa141f8013c8abbd47","0x726fd4fd2d3f3a48fcbd54d1cecdd933d207d8e7","0x74471b41d42905a5ca6ab276a3227baf8a1ceb22"]
for w in W:
    x=A[A.wallet==w]; f=lambda v,p:np.round(np.average(v,weights=x.usd),p); print(w[:10],"trades",len(x),"$%.0f"%x.usd.sum(),"roi %.1f%%"%(100*x.h.sum()/x.usd.sum()),"median $%.0f"%x.usd.median(),"| hours left 10/50/90:",x.lefth.quantile([.1,.5,.9]).round(1).tolist(),"| price 10/50/90:",x.q.quantile([.1,.5,.9]).round(2).tolist(),"| our edge mean %.3f"%f(x.edge,3),"| BUY share %.2f"%(x.side=="BUY").mean(),"| Yes %.2f"%x.yes.astype(float).mean(),"|",x.groupby(["kind","coin"]).usd.sum().round(-2).astype(int).to_dict())
