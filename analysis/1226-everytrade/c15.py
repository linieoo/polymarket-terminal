import numpy as np, pandas as pd
from cells import E, show
pd.set_option("display.width",250)
E["fendl"]=E.fend-(E.endc-E.latec); E["f5l"]=E.f5-(E.endc-E.latec)
C=["m1","f1","m5","f5","fend","endc","f5l","fendl","latec"]
X=E[(E.kind=="15m")&(E.edge>=.05)&(E.edge<.25)&(E.ask>=.5)&(E.ask<=.95)&(E.left>=1.5)].copy()
show(X,["coin"],"15m, side ahead, 5c+: by coin",C); show(X,["day"],"by day",C); X["l"]=pd.cut(X.left,[1,3,5,8,11,15]); show(X,["l"],"by minutes left",C); X["e"]=pd.cut(X.edge,[.04,.06,.08,.12,.25]); show(X,["e"],"by gap",C); X["a"]=pd.cut(X.ask,[.49,.6,.7,.8,.9,.95]); show(X,["a"],"by price",C); X["u"]=pd.cut(X.usd,[0,10,20,40,80,200,1e6]); show(X,["u"],"by dollars on offer",C)
Y=E[(E.kind=="15m")&(E.edge>=.03)&(E.edge<.05)&(E.ask>=.5)&(E.ask<=.95)&(E.left>=1.5)]; show(Y,["coin"],"3-5c",C)
Y=E[(E.kind=="15m")&(E.edge>=.05)&(E.edge<.25)&(E.ask<.5)&(E.ask>=.05)&(E.left>=1.5)]; show(Y,["coin"],"side behind 5c+",C)
Y=E[(E.kind=="5m")&(E.edge>=.05)&(E.edge<.25)&(E.ask>=.5)&(E.left>=1)]; show(Y,["coin"],"5m side ahead 5c+",C)
