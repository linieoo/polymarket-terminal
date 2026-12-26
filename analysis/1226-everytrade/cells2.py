import numpy as np, pandas as pd, time
from cells import E, show
pd.set_option("display.width",250)
E["fendl"]=E.fend-(E.endc-E.latec); E["f15l"]=E.f15-(E.endc-E.latec); E["f5l"]=E.f5-(E.endc-E.latec)
C=["f5","f15","f30","fend","endc","f5l","f15l","fendl","latec"]
for m in (.03,.04,.05):
    X=E[(E.edge>=m)&(E.edge<.2)&E.ask.between(.05,.95)&(E.left>=5)&E.kind.isin(["15m","1h","4h"])]
    print("share of chances still there 5 s later:",X.groupby(["kind","ahead"]).stays.mean().round(2).to_dict()); show(X[X.stays],["kind","ahead"],f"{100*m:g}c+, still there one look (5 s) later; ...l = bought at that later price",C)
X=E[(E.edge>=.04)&(E.edge<.2)&E.ask.between(.05,.95)&E.kind.isin(["1h","4h"])&(E.ahead=="ahead")].copy()
X["l"]=pd.cut(X.left,[0,5,15,30,50,65,120,245]); show(X,["l"],"1h/4h ahead 4c+: by minutes left",C); show(X,["coin"],"by coin",C); show(X,["day"],"by day",C); X["a"]=pd.cut(X.ask,[.5,.6,.7,.8,.9,.95]); show(X,["a"],"by price",C); X["sp"]=pd.cut(X.ask-X.bid,[0,.011,.021,.04,.5]); show(X,["sp"],"by spread",C)
