"""Resting offers in the hourly strikes: our quote stands d under/over the fair price made from an old Bitcoin price; filled when a taker paid at least a cent more than our quote (sure) or as much (tie)"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
c=sys.argv[1]; A5=pd.read_pickle(f"hs-{c}.pkl")
def run(A,d,sure,l0=4,l1=110,usd=20,gap=60):
    P=np.ceil((A.f+d)*100-1e-9)/100; ok=(A.q>=P+(.01 if sure else 0)-1e-9)&(A.left>=l0)&(A.left<=l1)&(P<=.95)&(P>=.05); X=A[ok].copy(); X["our"]=1-P[ok]; X["won2"]=1-X.won; H=(X.ret-X.hret); X["r"]=X.won2-X.our; X["h"]=-H; X["sh"]=np.minimum(X["size"],usd/X.our)
    X=X.sort_values(["market","ts"]); X["b"]=X.ts//gap; X=X.drop_duplicates(["market","yes","b"]); X["y"]=X.r/X.our; x=X.h/X.our; b=np.linalg.lstsq(np.c_[np.ones(len(x)),x],X.y,rcond=None)[0][1]; X["free"]=X.y-b*x; u=X.sh*X.our; w=X.assign(fu=X.free*u,u=u).groupby("T")[["fu","u"]].sum(); m=w.fu.sum()/w.u.sum(); t=m/(np.sqrt(((w.fu-w.u*m)**2).sum())/w.u.sum()); days=(A["T"].max()-A["T"].min())/86400
    return f"{len(X)/days:4.0f} fills ${u.sum()/days:5.0f}/day free {100*m:+.1f}% (t {t:+.1f}) raw {100*(X.y*u).sum()/u.sum():+.1f}% = ${w.fu.sum()/days:+.0f}/day"
for d in (.02,.03,.04,.06):
    for a,i in ((1,1),(2,2),(3,3),(5,4)): print(f"{100*d:.0f}c, quote {a} s old: sure",run(A5[i],d,True),"| tie",run(A5[i],d,False))
