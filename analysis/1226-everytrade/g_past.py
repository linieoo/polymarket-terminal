"""g rule on past windows (prices real takers paid): what margin over the table's chance is needed.  python g_past.py [5m|15m]"""
import sys, numpy as np, pandas as pd, time, pickle, os
sys.path[:0]=["/home/user/ad/analysis/1221-night","/home/user/audit/scripts"]; sys.argv=[sys.argv[0]]+sys.argv[1:]
import sixwk as s
tag=sys.argv[1] if len(sys.argv)>1 else "5m"; step={"5m":300,"15m":900}[tag]; t0=time.time(); X,W,Z,Ls=s.prep(tag,step); print(tag,len(W),"windows",len(X),"trades",pd.to_datetime(W.index.min(),unit="s"),pd.to_datetime(W.index.max(),unit="s"),round(time.time()-t0),"s",flush=True)
P0={}
for lag in (1,2):
    print("signal",lag,"s before the trade")
    b=dict(tops=(.95,.98,.98))
    for e in (None,.0,.005,.01,.015,.02,.025,.03,.04,.05): s.show(s.rule(X,W,Z,Ls,"",lag=lag,edge=e,**b),f"g8, margin >= {e}",len(W))
    for e in (.015,.02,.03,.04): s.show(s.rule(X,W,Z,Ls,"",lag=lag,zs=(1.,),tops=(.98,),qmin=.6,edge=e),f"z>=1, 60-98c, margin >= {e}",len(W))
    for e in (.015,.02,.03,.04): s.show(s.rule(X,W,Z,Ls,"",lag=lag,zs=(.5,),tops=(.98,),qmin=.5,edge=e),f"z>=0.5, 50-98c, margin >= {e}",len(W))
