import sys; sys.path[:0]=["/tmp","/home/user/audit/work"]; import numpy as np, pandas as pd, hg5, time
t0=time.time(); T=pd.read_pickle("/tmp/edge_T.pkl"); T=T[(T.pb>=.6)&(T.z>.5)&T.left.between(5,280)].reset_index(drop=True); T["w"]=np.minimum(T["size"],500/T.pb)
h=hg5.add(T,T.ts.values*1000+1000,T.up.values); T["hr"]=T.win-h; T=T[np.isfinite(T.hr)]; print(len(T),"trades",T.start.nunique(),"windows; sd raw",T.win.std().round(3),"hedged",T.hr.std().round(3),round(time.time()-t0,1),"s"); T[["ts","start","up","pb","size","w","left","win","hr","pm","z","edge","wallet"]].to_pickle("/tmp/hg5b.pkl")
def tab(X,by):
    r=[]
    for k,g in X.groupby(by,observed=True):
        a=(g.win*g.w).groupby(g.start).sum(); b=(g.hr*g.w).groupby(g.start).sum(); n=(g.w).groupby(g.start).sum(); t=lambda v:v.mean()/v.std()*len(v)**.5 if len(v)>3 else 0; r.append((k,len(g),len(a),round((g.pb*g.w).sum()/1e3),round(np.average(g.pb,weights=g.w),3),round(100*np.average(g.edge,weights=g.w),2),round(100*a.sum()/g.w.sum(),2),round(t(a),1),round(100*b.sum()/g.w.sum(),2),round(t(b),1)))
    print(pd.DataFrame(r,columns=["bin","trades","win","$k","price","model edge","raw c","t","hedged c","t_h"]).to_string(index=False))
B=[.6,.7,.8,.85,.9,.95,.98,.99,1]; Z=[.5,1,1.5,2,2.5,3,4,6,40]
print("by z, price .80-.99"); X=T[T.pb.between(.8,.99)]; tab(X,pd.cut(X.z,Z)); print("by price, z>=2"); X=T[T.z>=2]; tab(X,pd.cut(X.pb,B)); print("by price, z 1.5-2"); X=T[T.z.between(1.5,2)]; tab(X,pd.cut(X.pb,B)); print("by price, z 1-1.5"); X=T[T.z.between(1,1.5)]; tab(X,pd.cut(X.pb,B))
print("model edge, price .6-.99"); X=T[T.pb<=.99]; tab(X,pd.cut(X.edge,[-1,-.1,-.05,-.03,-.02,-.01,0,.01,.02,.03,.05,.1,1])); print("edge>=1c, price .8-.98 by seconds left"); X=T[(T.edge>=.01)&T.pb.between(.8,.98)]; tab(X,pd.cut(X.left,[0,20,40,60,90,120,180,240,300]))
