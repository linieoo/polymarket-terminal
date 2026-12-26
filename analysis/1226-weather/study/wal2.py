from base import *
pd.set_option("display.width",250); pd.set_option("display.max_columns",40); pd.set_option("display.max_rows",200)
T=pd.read_pickle("trades.pkl"); FEE=.01
T["cost"]=T.c*T["size"]; T["pnl"]=(T.won-T.c)*T["size"]-FEE*T.c*(1-T.c)*T["size"]
T["h1"]=T.date<dt.date(2026,11,28)
T["hb"]=pd.cut(T.h,[-100,-36,-24,-12,-6,0,3,6,9,11,13,15,17,19,21,24,48]); T["pb"]=pd.cut(T.c,[0,.03,.1,.2,.4,.6,.8,.9,.96,.99,1])
def tab(x,nm):
    g=x.groupby(["hb","pb"],observed=True).agg(cost=("cost","sum"),pnl=("pnl","sum")); r=(100*g.pnl/g.cost).unstack().round(1); k=(g.cost/1e3).unstack().round(0)
    print("\n==",nm,"roi %"); print(r.to_string()); print("-- $k"); print(k.to_string())
for kd in ("high","lowe"):
    tab(T[T.kind==kd],kd+" all"); 
    for h in (True,False):
        x=T[(T.kind==kd)&(T.h1==h)]; g=x.groupby(["hb","pb"],observed=True).agg(cost=("cost","sum"),pnl=("pnl","sum")); print("\n",kd,"first half" if h else "second half"); print((100*g.pnl/g.cost).unstack().round(1).to_string())
g=T.groupby(["kind","bet",pd.cut(T.c,[0,.03,.1,.2,.4,.6,.8,.9,.96,.99,1])],observed=True).agg(cost=("cost","sum"),pnl=("pnl","sum")); print((100*g.pnl/g.cost).unstack().round(2).to_string()); print((g.cost/1e3).unstack().round(0).to_string())
