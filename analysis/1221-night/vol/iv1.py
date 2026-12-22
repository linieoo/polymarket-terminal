"""Hourly strikes: split our gap to the traded price into the market's general volatility level (all strikes of the hour) and what is special to this strike. Which part is real?  iv1.py btc|eth [lag index]"""
import sys; sys.path[:0]=["/home/user/audit/slow"]; import numpy as np, pandas as pd, hist, warnings; warnings.filterwarnings("ignore")
from scipy.stats import t as TD
coin=sys.argv[1]; k=int(sys.argv[2]) if len(sys.argv)>2 else 3; J=pd.read_pickle(f"/home/user/audit/slow/hs-{coin}.pkl")[k]; J=J[(J.left>=2)&(J.q>.03)&(J.q<.97)].sort_values("ts").reset_index(drop=True)
import pickle; G=hist.Fix(coin,pd.Timestamp("2026-11-01").timestamp()); nu=np.interp(np.log(np.maximum(J.left,1)),hist.LL,G.nu); py=np.where(J.yes,J.f,1-J.f); py=np.clip(py,1e-4,1-1e-4); za=TD.isf(py,nu); hs=.01; pm=np.where(J.yes,J.q-hs,1-J.q+hs); gr=np.exp(np.linspace(-.7,.7,29)); PG=np.stack([TD.sf(za/g,nu) for g in gr],1); E=(PG-pm[:,None])**2*np.minimum(J["size"].values*J.q.values,50.)[:,None]/20
lam=np.ones(len(J)); cnt=np.zeros(len(J)); ts=J.ts.values; prior=(np.log(gr)**2)*.004
for T,ix in J.groupby("T").indices.items():
    t=ts[ix]; e=E[ix]; cs=np.vstack([np.zeros(len(gr)),np.cumsum(e,0)]); a=np.searchsorted(t,t-1800); b=np.searchsorted(t,t-2); tot=cs[np.maximum(b,a)]-cs[a]+prior; lam[ix]=gr[tot.argmin(1)]; cnt[ix]=np.maximum(b-a,0)
J["lam"]=lam; J["cnt"]=cnt; pl=TD.sf(za/lam,nu); J["fm"]=np.where(J.yes,pl,1-pl); J.to_pickle(f"iv-{coin}.pkl")
fee=.01*J.q*(1-J.q); y=J.ret-.9*(J.ret-J.hret)+fee; J["y"]=y; J["g"]=J.f-J.q; J["gl"]=J.f-J.fm; J["gs"]=J.fm-J.q
def reg(d,cols,lab):
    X=np.c_[np.ones(len(d)),d[cols].values]; A=X.T@X; be=np.linalg.solve(A,X.T@d.y.values); e=d.y.values-X@be; S=pd.DataFrame(X*e[:,None]).groupby(d["T"].values).sum().values; V=np.linalg.inv(A)@(S.T@S)@np.linalg.inv(A); print(f"{lab:26s} {len(d):6d}: "+", ".join(f"{c} {b:+.2f} (se {s:.2f})" for c,b,s in zip(["flat"]+cols,be,np.sqrt(np.diag(V)))))
J=J[(J.left>=4)&(J.q>=.05)&(J.q<=.95)]; print(coin,"implied level: median",round(np.median(J.lam[J.cnt>=5]),2),"10-90%",np.round(np.quantile(J.lam[J.cnt>=5],[.1,.9]),2),"trades behind it, median",np.median(J.cnt))
for lab,d in (("all",J),("4-30 min",J[J.left<30]),("30-60",J[(J.left>=30)&(J.left<60)]),("60+",J[J.left>=60]),("10+ trades behind",J[J.cnt>=10])):
    reg(d,["g"],lab); reg(d,["gl","gs"],"")
J["week"]=pd.to_datetime(J.ts,unit="s").dt.strftime("%m-%W"); print("implied level by week",J[J.cnt>=5].groupby("week").lam.median().round(2).to_dict())
