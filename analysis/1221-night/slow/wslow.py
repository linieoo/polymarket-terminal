"""Who is good at "above"/"between"? Takers' results with Bitcoin's direction taken out, per wallet; does it repeat from November to December?"""
import numpy as np, pandas as pd
A=pd.concat([pd.read_pickle(f"J-{k}-{c}.pkl") for k in ("above","between") for c in ("btc","eth")],ignore_index=True); A=A[A.hret.notna()&(A.q>.01)&(A.q<.995)&~A.dead.astype(bool)]
A["usd"]=A.q*A["size"]; A["pnl"]=A.ret*A["size"]; A["h"]=A.hret*A["size"]; A["day"]=(A["T"]//86400).astype(int); A["half"]=A["T"]>1795478400  # 24 Nov
print(len(A),"trades",A.wallet.nunique(),"wallets $",round(A.usd.sum()/1e6,1),"M | all takers raw %.2f%% direction-free %.2f%%"%(100*A.pnl.sum()/A.usd.sum(),100*A.h.sum()/A.usd.sum()))
g=A.groupby(["wallet","half"]); D=A.groupby(["wallet","half","day"]).agg(h=("h","sum"),usd=("usd","sum"),n=("h","size")).reset_index()
def st(x): return pd.Series(dict(h=x.h.sum(),usd=x.usd.sum(),n=x.n.sum(),days=len(x),t=x.h.mean()/x.h.std()*len(x)**.5 if len(x)>2 and x.h.std()>0 else np.nan))
keep=D.groupby(["wallet","half"]).agg(days=("day","size"),usd=("usd","sum")).query("days>=8 and usd>=1000").index; S=D.set_index(["wallet","half"]).loc[lambda d:d.index.isin(keep)].reset_index().groupby(["wallet","half"]).apply(st).unstack("half"); S.columns=[f"{a}{int(b)}" for a,b in S.columns]
S["roi0"]=S.h0/S.usd0; S["roi1"]=S.h1/S.usd1; B=S.dropna(subset=["t0","t1"]); print("wallets with 8+ days and $1,000+ in both halves:",len(B),"| rank correlation of t:",round(B.t0.corr(B.t1,method="spearman"),2),"of return:",round(B.roi0.corr(B.roi1,method="spearman"),2))
for lo,hi in ((-99,-1),(-1,0),(0,1),(1,1.7),(1.7,99)): x=B[(B.t0>lo)&(B.t0<=hi)]; print(f"  t in the first half {lo}..{hi}: {len(x)} wallets, second half {100*x.h1.sum()/x.usd1.sum():+.2f}% on ${x.usd1.sum():,.0f}, share up {np.mean(x.h1>0):.2f}")
print(B[(B.t0>1.2)&(B.t1>1.2)].sort_values("t1",ascending=False)[["h0","usd0","n0","days0","t0","h1","usd1","n1","days1","t1"]].round(1).head(15).to_string())
S.to_pickle("wslow.pkl"); A.to_pickle("wslowA.pkl")
