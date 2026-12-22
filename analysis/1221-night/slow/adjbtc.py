"""Bitcoin's 5- and 15-minute windows (fee .05): the calm rule with our price, and with the usual gap taken out; takers' trades. adjbtc.py 5|15 FIRST LAST"""
import sys,glob; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, hist, fix15, w15, adjb, warnings; warnings.filterwarnings("ignore")
m=int(sys.argv[1]); a,b=sys.argv[2:4]; tag=f"{m}m"; F=[f for f in sorted(glob.glob(f"/home/user/audit/d/takers/out/takers-{tag}-*.csv.zst")) if a<=f[-16:-8]<=b]; G=fix15.Fix15("btc",cut="2026-11-25") if m==15 else fix15.Fix15("btc",cut="2026-11-25",step=300,lefts=[1.5,2,3,4,4.9]); w15.hist.Fix=lambda *x,**k:G; L=w15.load("btc",tag=tag,step=60*m,files=F,lags=(1,3))
adjb.T1=pd.Timestamp("2026-12-07").timestamp()  # two halves instead of before/since the new exchange
B=dict(gap_buy=60.,q0=.15,q1=.95,y_take=-.01,side_cap=1.,nbuy=10,cap=1e9,day_cap=1e9,m_bid=1,y_lim=1.,sell_until=.5,lo=1. if m==5 else 1.5,hi=5. if m==5 else 13.,coins=("btc",),perday=1440/m,fee=.05)
for age,A in ((1,L[0]),(3,L[1])):
    A=A.sort_values("ts",kind="stable").reset_index(drop=True); A["coin"]="btc"; A["dyes"]=0.; A["H"]=0.; A["yes"]=A.yes.astype(bool); A["T"]=A["T"].astype(int); z=np.nan_to_num(adjb.base(A,300)); f=A.f.values
    for late in ((0.,2.) if age==1 else (0.,)):
        for lam,mm in ((0.,.03),(0.,.04),(1.,.02),(1.,.03),(1.,.04)): print(f"btc {tag} price {age} s old{', 2 s late' if late else '          '} less {lam:.1f} usual, {100*mm:.0f}c | {adjb.line(A,f-lam*z,late,B,m_buy=mm)}",flush=True)
