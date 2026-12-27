import sys; sys.path.insert(0,"/home/user/ad/analysis/1227-follow")
import numpy as np,pandas as pd,spectest as Z
A=pd.read_pickle("/home/user/lead/all.pkl"); A=A[A.won.notna()].copy(); u=A.groupby("slug").agg(cat=("g","first"),start=("ts","min"),end=("end","first")).reset_index(); u["ev"]=range(len(u)); u["done"]=u.end+3*86400; u["fam"]=u.cat
A["ev"]=A.slug.map(u.set_index("slug").ev); A["mk"]=A.groupby("ev").l.transform(lambda s:s.astype("category").cat.codes); A["side"]=1-A.yes; A["usd"]=A["size"]*A.c; A["w"]=A.w.astype("category").cat.codes
T=A[["ev","mk","side","c","usd","ts","w","won","fee"]]; S=Z.skill(T,u)
for c in ("netflix","billboard","rotten","gas","rain","ships"):
    g=S[S.ev.isin(u[u.cat==c].ev)]
    for W in (1,5,30): print(Z.line(f"{c:9s} {W:3d} min",Z.follow(g[(g.n>=5)&(g.tp>1.5)],T,W),u))
