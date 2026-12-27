"""dollars a day of whole rules: assumed offers 17 Oct - 16 Dec, recorded books since; at most $60 an event.  gpnl.py FILE"""
from gcomp import *
T=pd.read_pickle(ARG[1]); T=T[T.t!="tape"]
def run(name,parts,usd=20,event=60):
    """parts: list of (kind, side, h0, h1, edge, edge_part, cost_max, since_max)"""
    g=pd.concat([T[(T.kind==k)&(T.bet==int(s=="Yes"))&(T.h>=h0)&(T.h<h1)&(T.g>=np.maximum(e,ep*T.c))&(T.c<=cm)&(T.since<sm)] for k,s,h0,h1,e,ep,cm,sm in parts]).sort_values("h",kind="stable").drop_duplicates(["t","ev","mk","bet"]).copy()
    n=np.maximum(usd/g.c,5); g["usd"]=n*g.c; g["cum"]=g.groupby(["t","ev"]).usd.cumsum(); g=g[g.cum<=event+1e-6]; g["pnl"]=g.usd/g.c*g.e; out=[]
    for t in ("assumed","books"):
        x=g[g.t==t]; d=x.groupby("date").pnl.sum(); nd=(x.date.max()-x.date.min()).days+1; d=d.reindex(pd.date_range(x.date.min(),x.date.max()).date).fillna(0); cum=d.cumsum(); wins=x[x.pnl>0].pnl; loss=x[x.pnl<=0].pnl
        out.append(f"{t}: {len(x)/nd:4.1f} bets/day, ${x.usd.sum()/nd:4.0f}/day in, {100*x.pnl.sum()/x.usd.sum():+5.1f}% = ${x.pnl.sum()/nd:+5.1f}/day (t {d.mean()/d.std()*len(d)**.5:+.1f}, up {(d>0).sum()}/{len(d)}, worst fall ${(cum.cummax()-cum).max():.0f}), won {100*(x.won>0).mean():.0f}%, a win ${wins.mean():.0f} / a loss ${-loss.mean():.0f}")
    print(f"{name:34s} "+"\n                                   ".join(out)); return g
H="high"; Lw="lowe"
run("No highs -24..13, 5c",[(H,"No",-24,13,.05,0,.95,999)])
run("No highs -24..13, 6c",[(H,"No",-24,13,.06,0,.95,999)])
run("No highs -24..13, 8c",[(H,"No",-24,13,.08,0,.95,999)])
run("No highs -24..13, 6c, 50-90c",[(H,"No",-24,13,.06,0,.9,999)])
run("Yes highs 0..13, 5c",[(H,"Yes",0,13,.05,0,.95,999)])
run("Yes highs 0..13, 6c",[(H,"Yes",0,13,.06,0,.95,999)])
run("Yes highs 0..13, 6c, to 50c",[(H,"Yes",0,13,.06,0,.5,999)])
run("Yes highs 8..13, 5c, to 50c",[(H,"Yes",8,13,.05,0,.5,999)])
run("Yes highs 0..13, to 35c, 25% off",[(H,"Yes",0,13,.03,.25,.35,999)],usd=10,event=40)
run("Yes highs 0..13, to 20c, 25% off",[(H,"Yes",0,13,.02,.25,.20,999)],usd=10,event=40)
run("both highs, No -24.., Yes 0.., 6c",[(H,"No",-24,13,.06,0,.95,999),(H,"Yes",0,13,.06,0,.5,999)])
run("both highs, 30 min after news, 5c",[(H,"No",-24,13,.05,0,.95,30),(H,"Yes",0,13,.05,0,.5,30)])
run("No lows -36..-24, 5c",[(Lw,"No",-36,-24,.05,0,.95,999)])
run("Yes lows 8..13, 5c",[(Lw,"Yes",8,13,.05,0,.95,999)])
run("w1: lows -24..0, 8c",[(Lw,"Yes",-24,0,.08,0,.95,999),(Lw,"No",-24,0,.08,0,.95,999)])
run("w2: Yes 8..12 to 35c",[(H,"Yes",8,12,.02,.2,.35,999)],usd=10,event=40)
run("w3: No 8..12, 4c",[(H,"No",8,12,.04,0,.95,999)])
run("w4: highs -36..0, 2 h after, 5c",[(H,"Yes",-36,0,.05,0,.95,120),(H,"No",-36,0,.05,0,.95,120)])
