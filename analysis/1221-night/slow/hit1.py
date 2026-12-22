import sys; sys.path.insert(0,"/home/user/audit/slow"); import pandas as pd, numpy as np; from hedge import tab; import slowlib as s
M=s.markets(); T=pd.concat([pd.read_pickle(f"J-hit-{c}.pkl") for c in ("btc","eth")]); T["day"]=pd.to_datetime(T["T"],unit="s").dt.date; L=((T["T"]-T["t0"])/3600).values
T["len"]=np.where(L<30,"day",np.where(L<24*9,"week","month")); T["py"]=np.where(T.yes,T.q,1-T.q)
for nm,X in (("buys Yes",T[T.yes]),("buys No",T[~T.yes])):
    print(nm,"by the price of Yes"); print(tab(pd.cut(X.py,[0,.02,.05,.1,.2,.4,.6,.8,.95,1]),X,by="day"))
for l,X in T.groupby("len"):
    print(l,X.market.nunique(),"markets"); print(tab(np.where(X.yes,"Yes ","No ")+pd.Series(np.where(X.up==1,"reach","dip"),index=X.index).astype(str),X,by="day"))
