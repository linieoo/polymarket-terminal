import sys; sys.path.insert(0,"/home/user/audit/slow"); import numpy as np, pandas as pd, botsim as b
D={k:pd.read_pickle(f"J-{k}.pkl") for k in ("above-btc","above-eth","between-btc","between-eth")}; A=pd.concat([D["above-btc"],D["above-eth"],D["between-btc"]]); 
def s(X,nm,**k): b.line(b.pick(X,**k),nm)
for nm,X in (("above btc",D["above-btc"]),("above eth",D["above-eth"]),("between btc",D["between-btc"]),("between eth",D["between-eth"]),("above b+e, between b",A)):
    for lo,hi,e in ((.6,.97,.02),(.6,.97,.03),(.6,.97,.05),(.05,.97,.03),(.05,.6,.03)): s(X,f"{nm} {lo}-{hi} e{e}",emin=e,qlo=lo,qhi=hi,gap=12.,maxn=2,ev_max=1000.,lmax=4320)
print("by hours left, all three, .6-.97, e>=.02")
for l0,l1 in ((10,60),(60,240),(240,720),(720,1440),(1440,2880),(2880,10080)): s(A,f"  {l0}-{l1} min",emin=.02,qlo=.6,qhi=.97,gap=12.,maxn=2,ev_max=1000.,lmin=l0,lmax=l1)
