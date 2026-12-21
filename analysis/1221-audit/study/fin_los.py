import pickle,sys,glob,os,pandas as pd,numpy as np; sys.path.insert(0,"/home/user/audit/work"); import bandtape as bt
ps=sorted(glob.glob("/tmp/fin/*.pkl")); P={os.path.basename(p)[:-4]:pickle.load(open(p,"rb")) for p in ps}
bias={"20261215-13","20261215-16","20261215-21","20261216-00"}
for k in ("g2","g6","g8","g7"):
    L=pd.concat([q[k].assign(tape=t) for t,q in P.items() if len(q[k])]); L=L[L.pnl<-.01]
    L["utc"]=pd.to_datetime(L.start,unit="s").dt.strftime("%d %H:%M"); print(k); print(L[["utc","tape","side","ask","px","z","left","cash","xleft","pnl"]].round(3).to_string(index=False))
n=sum(1 for t,q in P.items() if t not in bias for v in q["n"].values() if not v[1])
for k in ("g1","g2","g6","g8","g8b","g7","g8 $1000"):
    X=pd.concat([q[k] for t,q in P.items() if t not in bias and len(q[k])]); bt.summ(X,k+" (no picked hours)",n); r=X.pnl/X.cost; w=r.values
    rng=np.random.default_rng(1); b=[ (X.pnl.values[i].sum()/X.cost.values[i].sum()) for i in (rng.integers(0,len(X),len(X)) for _ in range(4000))]; print("   t %.1f, 90%% range %+.2f%% .. %+.2f%%, chance <= 0: %.2f"%(w.mean()/w.std()*len(w)**.5,100*np.quantile(b,.05),100*np.quantile(b,.95),np.mean(np.array(b)<=0)))
