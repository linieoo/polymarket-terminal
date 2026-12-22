"""All slower markets together once more, one after the other with real sizes in and out (noonseq.run): $20 a buy, one order or five a side; at the signal with a price 3 s old, and cautious: only on the next trade 2+ s later if still good"""
import sys, os, pickle; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import noonseq as s
rd=lambda f:pd.read_pickle(f); U=lambda x:pd.Timestamp(x).timestamp(); usd=float(sys.argv[1]); side=float(sys.argv[2]); mode=sys.argv[3]
g=lambda f,i:rd(f)[i] if os.path.exists(f) else None; hc=pickle.load(open("hc.pkl","rb"))
W=dict(lo=4.,hi=50.,q0=.3,q1=.9,gap_buy=300.,sell_until=1.); F4=dict(lo=8.,hi=180.,q0=.3,q1=.9,gap_buy=300.,sell_until=2.); K=dict(lo=4.,hi=110.,q0=.3,q1=.95,gap_buy=300.,sell_until=1.); NO=dict(lo=15.,hi=175.,q0=.3,q1=.95,gap_buy=600.,sell_until=2.)
j={"signal":3,"late":3 if len(sys.argv)<5 else int(sys.argv[4])}[mode]; k={3:1,1:0}[j]
L=[("hourly windows","btc",g("oos-h-btc.pkl",j),W),("hourly windows","btc",hc[j],W),("hourly windows","eth",g("oos-h-eth.pkl",j),W),("hourly windows","eth",rd("w4-1h-eth.pkl"),W),("hourly windows","sol",g("win-h-sol.pkl",k),W),("hourly windows","sol",g("win-u-sol.pkl",k),W),("hourly windows","xrp",g("win-h-xrp.pkl",k),W),("hourly windows","xrp",g("win-u-xrp.pkl",k),W),
 ("4-hour windows","btc",g("win-f-btc.pkl",k),F4),("noon","btc",g("oos-n-btc.pkl",j),NO),("noon","eth",g("oos-n-eth.pkl",j),NO),("noon","b3",rd("B3h.pkl"),NO),("noon","sol",g("oos-n-sol.pkl",j),NO),("daily windows","btc",g("win-d-btc.pkl",k),{**NO,"q1":.9}),("daily windows","eth",g("win-d-eth.pkl",k),{**NO,"q1":.9}),("hourly strikes","btc",g("hs-btc.pkl",j),K),("hourly strikes","eth",g("hs-eth.pkl",j),K)]
o=[]
for kind,c,A,kw in L:
    if A is None or not len(A): continue
    A=A[(A.ts>=U("2026-09-17"))&(A.ts<U("2026-12-21"))].copy()
    if not len(A): continue
    A["coin"]=c; A["H"]=(A.ret-A.hret) if "hret" in A else 0.; A["dyes"]=0.; A["T"]=A["T"].astype(int) if "T" in A else A["end"].astype(int); A["yes"]=A.yes.astype(bool); A=A.sort_values("ts",kind="stable").reset_index(drop=True)
    R,n,u,held=s.run(A,coins=(c,),cap=1e9,day_cap=1e9,m_bid=1,y_lim=1.,y_take=0.,usd=usd,side_cap=side,late=2. if mode=="late" else 0.,**kw); R["kind"]=kind; R["coin"]=c; R["d"]=pd.to_datetime(R.index,unit="s").floor("D"); o.append(R); d=max(A["T"].nunique() and (A.ts.max()-A.ts.min())/86400,1); print(f"  {kind:15s} {c:4s} {n[0]/d:5.1f} buys ${u[0]/d:5.0f}/day raw {R.raw.sum()/d:+6.1f} free {(R.raw-.9*R.h).sum()/d:+6.1f} ({d:.0f} days)",flush=True); R.attrs={}
P=pd.concat(o); D=P.groupby("d").raw.sum(); D=D.reindex(pd.date_range("2026-09-17","2026-12-20"),fill_value=0.); f=(P.raw-.9*P.h).groupby(P.d).sum(); cs=D.cumsum(); print(f"{mode} ${usd:.0f} side {side:.0f}: raw {D.mean():+.1f}/day sd {D.std():.0f} up {100*(D>0).mean():.0f}% worst {D.min():.0f} deepest fall {(cs-cs.cummax()).min():.0f} weeks up {(D.resample('W').sum()>0).sum()} of {len(D.resample('W').sum())} total {D.sum():.0f} | free {f.sum()/len(D):+.1f}/day | by month",{str(m):round(v.mean()) for m,v in D.groupby(D.index.strftime('%b'),sort=False)}); print("   since 18 Nov",round(D["2026-11-18":].mean(),1),"a day, up",round(100*(D["2026-11-18":]>0).mean()),"%"); D.to_pickle(f"seqall-{mode}-{usd:.0f}-{side:.0f}-{j}.pkl")
