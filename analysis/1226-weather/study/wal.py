from base import *
pd.set_option("display.width",250); pd.set_option("display.max_columns",40); pd.set_option("display.max_rows",200)
T=pd.read_pickle("trades.pkl"); FEE=.01
T["cost"]=T.c*T["size"]; T["fee"]=FEE*T.c*(1-T.c)*T["size"]; T["pnl"]=(T.won-T.c)*T["size"]-T.fee
print("all takers: $%.0f staked, pnl %.0f = %.2f%% (fee %.0f)"%(T.cost.sum(),T.pnl.sum(),100*T.pnl.sum()/T.cost.sum(),T.fee.sum()))
# by price paid
b=[0,.01,.02,.03,.05,.08,.12,.2,.3,.4,.5,.6,.7,.8,.88,.92,.95,.97,.98,.99,1]
T["bin"]=pd.cut(T.c,b)
g=T.groupby("bin",observed=True).agg(n=("c","size"),cost=("cost","sum"),pnl=("pnl","sum"),c=("c","mean"),won=("won","mean")); g["roi%"]=100*g.pnl/g.cost; g["edge_c"]=100*(g.won-g.c); print(g.round(3))
half=T.date<dt.date(2026,11,28); T["h1"]=half
g=T.groupby(["bin","h1"],observed=True).agg(cost=("cost","sum"),pnl=("pnl","sum"),c=("c","mean"),won=("won","mean")); g["roi%"]=100*g.pnl/g.cost; print(g["roi%"].unstack().round(2))
