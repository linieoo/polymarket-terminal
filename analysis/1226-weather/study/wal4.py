from base import *
pd.set_option("display.width",300); pd.set_option("display.max_columns",40); pd.set_option("display.max_rows",400)
W=pd.read_pickle("W.pkl"); T=pd.read_pickle("trades.pkl"); 
g=W[(W.days>=20)&(W.t>3)&(W.pnl>300)&(W["r1%"]>0)&(W["r2%"]>0)].sort_values("t",ascending=False); print(len(g),"wallets with t>3 in both halves; of all with >=20 days:",(W.days>=20).sum())
Tw=T[T.wallet.isin(g.index)]; Tw=Tw.assign(wallet=Tw.wallet.astype(str)); 
hi=Tw.assign(high=(Tw.kind=="high"),pre=(Tw.h<0),mid=(Tw.h.between(6,18)),dead=(Tw.c>=.95),low=(Tw.c<.1),us=(Tw.unit=="F")).groupby("wallet")[["high","pre","mid","dead","low","us"]].mean()
# same second trades with other wallets? group operators by co-trading (same ev,mk within 3 s)
cols="n cost pnl roi% t pos win% avgwin avgloss medc medh medsize yes buy days r1% r2%".split()
print(g[cols].join(hi.round(2)).head(75).round(2).to_string())
