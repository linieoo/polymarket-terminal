import numpy as np, pandas as pd, json, sys
T=pd.read_pickle("T.pkl"); b=1797670800
F=pd.read_pickle("F5.pkl"); F["sec"]=(F.ts//1000).astype(int); F=F.drop_duplicates(["start","sec"]).sort_values(["start","sec"])
w=2173; d=T[(T.wallet==w)&(T.ser=="5m")]
first=d.sort_values("ts").groupby("start").agg(ts=("ts","first"),price=("price","first"),outcome=("outcome","first"),pnl=("pnl","sum"))
F["su"]=np.where(F.mid>=.5,1,-1); F["askd"]=np.where(F.mid>=.5,F.a1p,1-F.b1p); F["bidd"]=np.where(F.mid>=.5,F.b1p,1-F.a1p)
F["zd"]=F.zv*F.su; F["dist"]=(F.lead-F.K)*F.su; F["won"]=(F.up==(F.su>0)).astype(int)
F["askprev"]=F.groupby("start").askd.shift(1)
g=F.groupby("start")
for k in (5,10,20,30,60): F[f"dm{k}"]=(F.lead-g.lead.shift(k))*F.su
for k in (5,10,20,30): F[f"da{k}"]=F.askd-g.askd.shift(k)
C=F[(F.secs_left<=60)&(F.secs_left>=8)&(F.askd>=.945)&(F.askd<=.9905)]
C=C[(C.start>=d.start.min())&(C.start<=d.start.max())]
c=C.groupby("start").first()
c["traded"]=c.index.isin(first.index)
c["r"]=c.won/c.askd-1-.05*(1-c.askd)
print("candidates",len(c),"traded",c.traded.sum(),"of",len(first))
print(c.groupby("traded").agg(n=("won","size"),lost=("won",lambda x:(1-x).sum()),ask=("askd","mean"),r=("r","mean"),left=("secs_left","mean"),z=("zd","mean"),dist=("dist","mean"),s60=("s60","mean"),s300=("s300","mean")).round(5).to_string())
# time-of-day / activity
c["h"]=(c.index//3600).astype(int); 
act=c.groupby("h").traded.mean(); print("hours with any trade", (act>0).sum(),"of",len(act))
ch=c[c.h.isin(act[act>0].index)]
print("in active hours:"); print(ch.groupby("traded").agg(n=("won","size"),lost=("won",lambda x:(1-x).sum()),ask=("askd","mean"),r=("r","mean"),left=("secs_left","mean"),z=("zd","mean"),dist=("dist","mean"),s60=("s60","mean"),dm10=("dm10","mean"),dm30=("dm30","mean"),da5=("da5","mean"),bid=("bidd","mean")).round(5).to_string())
import lightgbm as lgb
fe=["askd","bidd","secs_left","zd","dist","s60","s300","dm5","dm10","dm20","dm30","dm60","da5","da10","da20","da30","a1s","b1s","v3"]
from sklearn.model_selection import cross_val_score
from sklearn.tree import DecisionTreeClassifier, export_text
X=ch[fe].fillna(0); y=ch.traded.astype(int)
t=DecisionTreeClassifier(max_depth=3,min_samples_leaf=15).fit(X,y); print(export_text(t,feature_names=fe)); print("auc",cross_val_score(DecisionTreeClassifier(max_depth=3,min_samples_leaf=15),X,y,cv=5,scoring="roc_auc").mean().round(3))
c.to_pickle("c2173.pkl")
