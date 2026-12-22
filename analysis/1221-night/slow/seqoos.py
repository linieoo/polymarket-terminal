"""The better noon rule on markets it was not chosen on: September-October (last 3 hours only) and Solana"""
import noonseq as s, rest3, pandas as pd, numpy as np, sys
def get(f,i,coin):
    A=rest3.five(f,i).copy(); A["coin"]=coin; A["H"]=A.ret-A.hret; A["dyes"]=0.; A["T"]=A["T"].astype(int); A["yes"]=A.yes.astype(bool); A["wallet"]=""; return A[(A.left>=2)].sort_values("ts",kind="stable").reset_index(drop=True)
i=int(sys.argv[1]); d=pd.concat([get("oos-n-btc.pkl",i,"btc"),get("oos-n-eth.pkl",i,"eth")]).sort_values("ts",kind="stable").reset_index(drop=True); sol=get("oos-n-sol.pkl",i,"sol"); N=s.load(); N=N[N.left<=180].reset_index(drop=True)
for nm,A,c in (("Sep-Oct BTC+ETH",d,("btc","eth")),("Sep-Oct BTC",d,("btc",)),("Sep-Oct ETH",d,("eth",)),("SOL Oct-Dec",sol,("sol",)),("Nov-Dec, last 3 h",N,("btc","eth"))):
    A=A[A.coin.isin(c)].reset_index(drop=True)
    for n1,k1 in (("signal",{}),("next trade, still good",dict(late=2.))):
        for n0,k0 in (("side 1",dict(side_cap=1.,y_take=0.)),("side 5, exits +2c",dict(y_take=.02))): s.show(f"{nm}, {n0}, {n1}",A,cap=1e9,day_cap=1e9,coins=c,**k0,**k1)
