"""g and l bots (5-minute windows): results by price, sureness (z), time left, day, hour; all losing windows.  python gdeep.py"""
import numpy as np, pandas as pd, time
b=pd.read_pickle("newout/fast.pkl"); par=pd.read_pickle("newout/params.pkl"); last=par["20261222-222542"]
for x in ("g1","g2","g6","g7","g8","g8b","g8f","g9","g10","l1"):
    p=last.get(x,{}); print(x,{k:p.get(k) for k in ("z_min","z_min_95","z_min_98","min_secs_left","max_secs_left","min_ask","max_ask","usd","robust_sigma","z_for_ms","value_edge","exit_z","exit_for_ms","exit_bid","skip_us_open","need_nowcast","sigma_floor","min_k_dist_usd","vol_model","spot_lead","mkt_w")})
g=b[b.bot.str.match(r"^(g\d|l1$)")&(b.start>0)&b.win.notna()].copy(); g["hr"]=[time.gmtime(t/1000-5*3600).tm_hour for t in g.ts]; g["day"]=[time.strftime("%a %d",time.gmtime(t/1000-5*3600)) for t in g.ts]
def show(X,by,bins=None):
    X=X.copy(); X["g"]=pd.cut(X[by],bins) if bins is not None else X[by]; r=[]
    for k,x in X.groupby("g",observed=True):
        w=x.groupby("start").apply(lambda q:pd.Series(dict(c=100*(q.sh*((q.win==True)-q.px-q.fee/q.sh)).sum()/q.sh.sum(),won=float((q.win==True).mean()))),include_groups=False); st=(x.px*x.sh+x.fee).sum()
        r.append(dict(g=str(k),buys=len(x),windows=len(w),paid=round(100*(x.px+x.fee/x.sh).mean(),1),won=f"{w.won.mean():.1%}",wrong=int((w.won<.5).sum()),cents=round(w.c.mean(),2),t=round(w.c.mean()/w.c.std()*np.sqrt(len(w)),1) if len(w)>2 else None,pnl=round(x.pnl.sum(),1),pct=round(100*x.pnl.sum()/st,2)))
    print("by",by); print(pd.DataFrame(r).to_string(index=False)); print()
pd.set_option("display.width",220)
for bot in ("g8b",):
    X=g[g.bot==bot]; print("=====",bot,len(X))
    show(X,"px",[0,.7,.8,.85,.9,.93,.95,.97,.98,1]); show(X,"z",[0,1,1.5,1.75,2,2.5,3,4,50]); show(X,"left",[0,20,40,60,90,120,180,240,300]); show(X,"day"); show(X,"hr",[-1,3,7,9,11,15,19,23]); show(X,"yes")
# all losing windows of the whole family
X=g[g.win!=True].sort_values("ts"); hm=lambda t: time.strftime("%a %d %H:%M:%S",time.gmtime(t/1000-5*3600)); print("losing windows of the family")
for s,x in X.groupby("start"):
    print(hm(x.ts.iloc[0]),f"{x.dur.iloc[0]/60:.0f}m",("Up" if x['yes'].iloc[0] else "Down"),"|"," ".join(f"{b}:{(q.px*q.sh).sum():.0f}$ at {100*(q.px*q.sh).sum()/q.sh.sum():.0f}c z{q.z.mean():.1f} {q.left.iloc[0]:.0f}s" for b,q in x.groupby("bot")))
