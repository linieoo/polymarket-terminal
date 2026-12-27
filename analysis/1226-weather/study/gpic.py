"""the rule's dollars by day, for the chart: assumed offers to 16 December, recorded offers since.  gpic.py g3_a.pkl"""
import sys, io, contextlib; F=sys.argv[1]; sys.argv=["gpnl.py",F]
with contextlib.redirect_stdout(io.StringIO()): from gpnl import *
with contextlib.redirect_stdout(io.StringIO()): g=run("x",[(H,"No",-24,13,.06,0,.95,999),(H,"Yes",0,13,.06,0,.5,999)])
g=g[(g.t=="assumed")&(g.date<dt.date(2026,12,17))|(g.t=="books")&(g.date>=dt.date(2026,12,17))]; d=g.assign(yes=g.pnl.where(g.bet==1,0),no=g.pnl.where(g.bet==0,0)).groupby("date")[["yes","no"]].sum(); d=d.reindex(pd.date_range(d.index.min(),d.index.max()).date).fillna(0); c=d.cumsum(); b=c.sum(1)
print(len(g),"bets",len(d),"days",d.index.min(),d.index.max(),"both",round(b.iloc[-1]),"at 16 Dec",round(b[dt.date(2026,12,16)]),"worst fall",round((b.cummax()-b).max()),"up days",(d.sum(1)>0).sum())
print("lowest",b.min().round(),b.idxmin()); x=g.groupby("bet").apply(lambda z:pd.Series(dict(n=len(z),won=(z.won>0).mean(),win=z.pnl[z.pnl>0].mean(),loss=z.pnl[z.pnl<=0].mean(),c=z.c.mean(),pnl=z.pnl.sum()))); print(x.round(2))
print("[" + ",".join(f"{{d:'{i.day} {i:%b}',yes:{round(r.yes)},no:{round(r.no)}}}" for i,r in c.iterrows())+"]")
fa=(b.cummax()-b); e=fa.idxmax(); print("fall ends",e,"from",b[:e].idxmax())
