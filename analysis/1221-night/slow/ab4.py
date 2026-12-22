import sys; sys.path.insert(0,"/home/user/audit/slow")
import numpy as np, pandas as pd; from hedge import tab
B=pd.read_pickle("ab_T3.pkl"); L=[0,15,60,240,720,1440,2880,5760,20000]; Q=[0,.02,.05,.1,.2,.4,.6,.8,.9,.95,.98,1]
c=["trades","$k","q","fair","won","raw c","hedged c","hedged %","n","t"]
for nm,X in (("TAKER with the model: edge > 3c",B[B.edge>.03]),("TAKERS against the model: edge < -1c (makers' gain = minus this, before the fee)",B[B.edge<-.01])):
    print("==",nm,"| all:"); print(tab(np.where(X.q>0,"all",""),X)); print("by minutes left"); print(tab(pd.cut(X.left,L),X)); print("by price"); print(tab(pd.cut(X.q,Q),X)); print("Yes bought"); print(tab(X.yes,X)); print("half"); print(tab(np.where(X["T"]<1795600000,"Nov","Dec"),X))
print("== everybody by price"); print(tab(pd.cut(B.q,Q),B)); print("== favourites .90-.98 by model edge"); X=B[B.q.between(.9,.98)]; print(tab(pd.cut(X.edge,[-1,-.05,-.03,-.02,-.01,0,.01,.02,.03,1]),X)); print(tab([pd.cut(X.left,[0,60,240,1440,20000]),X.edge>.01],X))
