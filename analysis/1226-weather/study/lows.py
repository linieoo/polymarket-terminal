from base import *
T=pd.read_pickle("trades.pkl"); T["usd"]=(T.c*T["size"]).astype(float); T["e"]=(T.won-T.c-.01*T.c*(1-T.c)).astype(float); T["r"]=T.e/T.c*T.usd
g=T.groupby(["kind","date"]).agg(ev=("ev","nunique"),usd=("usd","sum"),n=("e","size"),city=("city","nunique")).reset_index(); g["wk"]=pd.to_datetime(g.date).dt.strftime("%m-%d")
w=g.groupby(["kind",pd.to_datetime(g.date).dt.to_period("W").astype(str)]).agg(ev=("ev","mean"),usd=("usd","mean"),n=("n","mean")).round(0); print(w.to_string())
L=T[T.kind=="lowe"]; print(L.groupby("city").agg(ev=("ev","nunique"),usd=("usd","sum")).assign(per=lambda x:x.usd/x.ev).round(0).sort_values("usd",ascending=False).head(12).to_string())
