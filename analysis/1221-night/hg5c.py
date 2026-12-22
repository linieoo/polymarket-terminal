import sys; sys.path[:0]=["/tmp","/home/user/audit/work"]; import numpy as np, pandas as pd, hg5
T=pd.read_pickle("/tmp/hg5b.pkl"); T=T[T.z<40].reset_index(drop=True); lab=pd.cut(T.z,[.5,1,1.5,2,2.5,40]).astype(str)
def one(st):
    hg5.C.clear(); W=hg5.win; hg5.win=lambda s,step=st:W(s,step); h=hg5.add(T,T.ts.values*1000+1000,T.up.values); hg5.win=W; return h
for st in (1,5,10,30,100,200):
    h=one(st); r=[]; X=T.pb.between(.8,.99)
    for k in sorted(lab.unique()):
        m=(X&(lab==k)&np.isfinite(h)).values; g=T[m]; d=T.win.values[m]-h[m]; w=g.w.values; b=pd.Series(d*w).groupby(g.start.values).sum(); r.append(f"{k}: {100*(d*w).sum()/w.sum():+.2f} (t {b.mean()/b.std()*len(b)**.5:+.1f}) sd {d.std():.2f}")
    print(f"hedge step {st/10} s |"," | ".join(r))
g=T[T.pb.between(.8,.99)]; print("raw",{k:round(100*np.average(g.win[lab[g.index]==k],weights=g.w[lab[g.index]==k]),2) for k in sorted(lab.unique())})
