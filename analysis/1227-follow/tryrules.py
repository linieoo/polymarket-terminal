import sys; sys.path.insert(0,"/home/user/ad/analysis/1227-follow")
import numpy as np,pandas as pd,spectest as Z,specrules as R,time
A=pd.read_pickle("/home/user/lead/all.pkl"); A=A[A.won.notna()].copy(); u=A.groupby("slug").agg(cat=("g","first"),start=("ts","min"),end=("end","first")).reset_index(); u["ev"]=range(len(u)); u["done"]=u.end+3*86400; u["fam"]=u.cat
A["ev"]=A.slug.map(u.set_index("slug").ev); A["mk"]=A.groupby("ev").l.transform(lambda s:s.astype("category").cat.codes); A["side"]=1-A.yes; A["usd"]=A["size"]*A.c; A["w"]=A.w.astype("category").cat.codes; A["bought"]=1
T=A[["ev","mk","side","c","usd","ts","w","won","fee","bought"]]; t0=time.time(); O=R.orders(T); print(len(T),"trades",len(O),"orders",round(time.time()-t0,1),"s"); F=R.fresh(O,20); print(F.head(3).to_string())
D=R.drift(T,O[O.usd>=200]); print(R.tell("after orders of $200+, 30 min later",R.money(D,30))); print(R.tell("the other side",R.money(D,30,"other")))
G=D.merge(F[["w","ev","mk","side","t0","k","before","age"]],on=["w","ev","mk","side","t0"]); print(R.tell("new wallets $200+",R.money(G[G.k==0],5)))
P=R.plain(T,u); print(P.groupby(["h"]).agg(n=("pn","size"),st=("st","sum"),pn=("pn","sum")).assign(pct=lambda d:100*d.pn/d.st).round(1).to_string())
print(R.persist(T,u).to_string()); s=Z.skill(T,u); g=s[(s.n>=5)&(s.tp>1.5)&s.ev.isin(u[u.cat=="netflix"].ev)].w.unique()[:8]; print(R.style(T,u,g,kind="netflix").round(2).to_string())
