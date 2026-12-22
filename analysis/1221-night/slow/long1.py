import sys; sys.path.insert(0,"/home/user/audit/slow"); import pandas as pd, numpy as np; from hedge import tab
T=pd.concat([pd.read_pickle(f"J-{k}.pkl") for k in ("above-btc","above-eth","between-btc","between-eth")]); T["day"]=pd.to_datetime(T["T"],unit="s").dt.date; X=T[(T.left>2880)&(T.left<=10080)]
print("2-7 days left, by edge"); print(tab(pd.cut(X.edge,[-1,-.1,-.05,-.03,-.02,-.01,0,.01,.02,.03,.05,.1,1]),X,by="day"))
print("2-7 days left, all trades by price paid"); print(tab(pd.cut(X.q,[0,.02,.05,.1,.2,.4,.6,.8,.9,.95,.98,1]),X,by="day"))
Y=X[X.edge>=.01]; print("edge>=1c by price"); print(tab(pd.cut(Y.q,[0,.05,.1,.2,.4,.6,.7,.8,.9,.95,.98,1]),Y,by="day")); print("edge>=1c by kind"); print(tab([Y.coin,Y.kind,Y.yes],Y,by="day"))
Y=X[(X.edge>=.02)&(X.q>=.6)&(X.q<=.97)]; w=pd.to_datetime(Y["T"],unit="s").dt.strftime("%m-%U"); print("edge>=2c, .6-.97 by week"); print(tab(w,Y,by="day"))
