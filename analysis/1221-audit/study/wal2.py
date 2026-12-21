import numpy as np, pandas as pd, json
T=pd.read_pickle("T.pkl"); ids={v:k for k,v in json.load(open("/home/user/audit/d/audit2/wallet-ids.json")).items()}
T["day"]=pd.to_datetime(T.ts,unit="s").dt.floor("D")
b=1797670800
T["per"]=np.where(T.start<b,1,2)
print(T.groupby("per").agg(n=("pnl","size"),w=("slug","nunique"),pnl=("pnl","sum"),cost=("cost","sum")))
g=T.groupby(["wallet","slug","per"]).agg(pnl=("pnl","sum"),cost=("cost","sum"),n=("pnl","size"),gross=("gross","sum")).reset_index()
def st(d):
    x=d.groupby("wallet").agg(w=("pnl","size"),pnl=("pnl","sum"),cost=("cost","sum"),n=("n","sum"),m=("pnl","mean"),s=("pnl","std"),gross=("gross","sum"))
    x["t"]=x.m/x.s*np.sqrt(x.w); x["roi"]=x.pnl/x.cost
    return x
A=st(g[g.per==1]); B=st(g[g.per==2]); C=A.join(B,lsuffix="1",rsuffix="2",how="inner")
C=C[(C.w1>=60)&(C.w2>=60)]
print("wallets active in both", len(C)); 
print("rank corr of t:", C[["t1","t2"]].corr("spearman").iloc[0,1], "roi:", C[["roi1","roi2"]].corr("spearman").iloc[0,1])
for q in (2,1,0,-1,-2,-9):
    m=(C.t1>q)&(C.t1<=(q+1 if q>-9 else -2)) if q<2 else C.t1>2
    d=C[m]; print(q, len(d), "P1 pnl",round(d.pnl1.sum()),"P2 pnl",round(d.pnl2.sum()),"P2 roi",round(d.pnl2.sum()/max(1,d.cost2.sum())*100,2),"% t2 mean",round(d.t2.mean(),2), "share positive",round((d.pnl2>0).mean(),2))
C["tt"]=(C.pnl1+C.pnl2)
allst=st(g); 
top=allst[allst.w>=100].sort_values("t",ascending=False).head(25)
top["t1"]=A.t.reindex(top.index); top["t2"]=B.t.reindex(top.index); top["addr"]=[ids[i][:10] for i in top.index]
pd.set_option("display.width",250); print(top[["w","n","cost","pnl","roi","t","t1","t2","addr"]].round(3).to_string())
print("expected max t among", (allst.w>=100).sum(), "wallets by chance ~", round(np.sqrt(2*np.log((allst.w>=100).sum())),2))
