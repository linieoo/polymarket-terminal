import sys, numpy as np, pandas as pd, time
b=pd.read_pickle("newout/fast.pkl"); h=b[b.bot.str.match(r"^h\d")&b.win.notna()&(b.start>0)].copy()
h["hr"]=[time.gmtime(t/1000-5*3600).tm_hour for t in h.ts]; h["day"]=[time.strftime("%a %d",time.gmtime(t/1000-5*3600)) for t in h.ts]
h["ours"]=np.where(h["yes"]==True,1,-1)*h.mv
def show(X,name,by,bins=None):
    X=X.copy(); X["g"]=pd.cut(X[by],bins) if bins is not None else X[by]
    r=[]
    for g,x in X.groupby("g",observed=True):
        w=x.groupby(["start"]).agg(pnl=("pnl","sum"),c=("pnl",lambda s:0)); st=(x.px*x.sh+x.fee).sum(); ew=x.groupby("start").r.mean()
        r.append(dict(g=str(g),buys=len(x),windows=x.start.nunique(),won=f"{(x.win==True).mean():.0%}",fair=round(100*x.fair2.mean(),1),paid=round(100*(x.px+x.fee/x.sh).mean(),1),pnl=round(x.pnl.sum(),1),pct=round(100*x.pnl.sum()/st,1),each=round(100*ew.mean(),1),t=round(ew.mean()/ew.std()*np.sqrt(len(ew)),1) if len(ew)>2 else None))
    print(name,"by",by); print(pd.DataFrame(r).to_string(index=False)); print()
for name,bots in (("h3b",["h3b"]),("h3 h4 h5 h6 h3b together",["h3","h4","h5","h6","h3b"])):
    X=h[h.bot.isin(bots)]
    if len(bots)>1: X=X.drop_duplicates(["start","asset","px","left"]) 
    show(X,name,"edge2",[-.2,.02,.03,.04,.05,.07,.1,.5]); show(X,name,"px",[0,.5,.6,.7,.8,.9,1]); show(X,name,"left",[0,240,900,1500,2100,2700,3010]); show(X,name,"yes"); show(X,name,"day"); show(X,name,"hr",[-1,3,7,9,12,15,19,23])
