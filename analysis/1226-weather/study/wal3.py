from base import *
pd.set_option("display.width",280); pd.set_option("display.max_columns",40); pd.set_option("display.max_rows",300)
T=pd.read_pickle("trades.pkl"); FEE=.01
T["cost"]=T.c.astype(float)*T["size"]; T["pnl"]=(T.won-T.c.astype(float))*T["size"]-FEE*T.c*(1-T.c)*T["size"]
T["h1"]=T.date<dt.date(2026,11,28); T["key"]=T.ev.astype("int64")*32+T.mk
W=T.groupby("wallet",observed=True).agg(n=("c","size"),cost=("cost","sum"),pnl=("pnl","sum"),evs=("ev","nunique"),days=("date","nunique"),medc=("c","median"),medh=("h","median"),medsize=("cost","median"),yes=("bet","mean"),buy=("buy","mean"))
# a position = wallet x range x side: its result
P=T.groupby(["wallet","key","bet"],observed=True).agg(cost=("cost","sum"),pnl=("pnl","sum"),h1=("h1","first"),ev=("ev","first"),c=("c","mean"),h=("h","mean"),date=("date","first")).reset_index()
P.to_pickle("pos.pkl")
g=P.groupby("wallet",observed=True); W["pos"]=g.size(); W["win%"]=100*g.pnl.agg(lambda x:(x>0).mean()); W["avgwin"]=P[P.pnl>0].groupby("wallet",observed=True).pnl.mean(); W["avgloss"]=P[P.pnl<=0].groupby("wallet",observed=True).pnl.mean()
D=P.groupby(["wallet","date"],observed=True).pnl.sum(); d=D.groupby("wallet",observed=True); W["t"]=d.mean()/d.std()*np.sqrt(d.size()); W["roi%"]=100*W.pnl/W.cost
a=P[P.h1].groupby("wallet",observed=True).agg(c1=("cost","sum"),p1=("pnl","sum")); b=P[~P.h1].groupby("wallet",observed=True).agg(c2=("cost","sum"),p2=("pnl","sum")); W=W.join(a).join(b); W["r1%"]=100*W.p1/W.c1; W["r2%"]=100*W.p2/W.c2
W.to_pickle("W.pkl")
cols="n cost pnl roi% t pos win% avgwin avgloss medc medh medsize yes buy days r1% r2%".split()
print("top 45 by profit"); print(W.sort_values("pnl",ascending=False)[cols].head(45).round(2).to_string())
print("bottom 15"); print(W.sort_values("pnl")[cols].head(15).round(2).to_string())
