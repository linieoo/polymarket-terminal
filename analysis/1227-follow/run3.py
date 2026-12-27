import sys,time; sys.path.insert(0,"/home/user/ad/analysis/1227-follow")
import numpy as np,pandas as pd,spectest as Z
DAY=86400.
T=pd.read_pickle("/home/user/spec/trades.pkl"); EV=pd.read_pickle("/home/user/spec/events.pkl"); T=T[(T.usd>.01)&T.c.between(.001,.999)]
S=pd.read_pickle("/home/user/spec/S.pkl"); cat=S.ev.map(EV.set_index("ev").cat)
def follow(S,T,wait,stake=20.,most=200.,lo=.03,hi=.95,within=1.):
    """like Z.follow, but only trades of OTHER wallets count as an offer for us; wait in minutes"""
    f=S[(S.c>=lo)&(S.c<=hi)].sort_values("ts").drop_duplicates(["ev","mk","side"])[["ev","mk","side","ts","c","won","fee","w","g"]].copy(); f["at"]=f.ts+60.*wait; f=f.sort_values("at")
    t=T[T.ev.isin(f.ev.unique())][["ev","mk","side","ts","c","fee","w"]].copy(); t=t.merge(f[["ev","mk","side","w"]].rename(columns=dict(w="w0")),on=["ev","mk","side"]); t=t[t.w!=t.w0].drop(columns=["w","w0"]); t["ts"]=t.ts.astype("float64"); t=t.sort_values("ts")
    r=pd.merge_asof(f,t,left_on="at",right_on="ts",by=["ev","mk","side"],direction="forward",tolerance=within*DAY,suffixes=("","_f"),allow_exact_matches=True); r["lag"]=r.ts_f-r.ts; r=r[r.c_f.notna()&(r.c_f>=lo)&(r.c_f<=hi)].copy(); r["stake"]=np.minimum(stake,most*r.c_f); r["pn"]=r.stake*(r.won-r.c_f-r.fee_f)/r.c_f; r["own"]=np.minimum(stake,most*r.c)*(r.won-r.c-r.fee)/r.c; return r
if __name__=="__main__":
    G=S[(S.n>=20)&(S.tp>2.5)&(S.P>300)]; cg=cat[G.index]
    for k in ("tv","mentions","world","politics","elections","economy","rankings","tweets","charts","films"):
        g=G[cg==k]; print("---",k)
        for W in (1/60,.5,1,2,5,15,60,240,1440):
            r=follow(g,T,W); q=r.groupby("ev").pn.sum(); print(f"  after {W*60:7.0f} s (really {r.lag.median()/60:6.1f} min): {len(r):5d} buys, they {r.c.mean():.3f} we {r.c_f.mean():.3f}, they {100*r.own.sum()/r.stake.sum():+5.1f}% we {100*r.pn.sum()/r.stake.sum():+5.1f}%, t {q.mean()/q.std()*len(q)**.5:+.1f}")
