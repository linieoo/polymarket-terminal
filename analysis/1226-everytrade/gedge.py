import sys, numpy as np, pandas as pd, time
sys.path.insert(0,"/home/user/polymarket-terminal/src")
from polysim.strategy.bots import leader_wrong
b=pd.read_pickle("newout/fast.pkl"); g=b[b.bot.isin(["g8b","g6","g2","g1","g8","g10"])&(b.start>0)&b.win.notna()&b.z.notna()].copy()
g["fw"]=[1-leader_wrong(z,l) for z,l in zip(g.z,g.left)]; g["paid"]=g.px+g.fee/g.sh; g["me"]=100*(g.fw-g.paid)
def show(X,by,bins,name):
    X=X.copy(); X["g"]=pd.cut(X[by],bins); r=[]
    for k,x in X.groupby("g",observed=True):
        w=x.groupby("start").agg(won=("win",lambda v:float((v==True).mean())),paid=("paid","mean"),fw=("fw","mean")); d=100*(w.won-w.paid)
        r.append(dict(g=str(k),windows=len(w),paid=round(100*w.paid.mean(),1),table=round(100*w.fw.mean(),1),won=round(100*w.won.mean(),1),wrong=int((w.won<.5).sum()),expected=round(100*(w.fw-w.paid).mean(),2),got=round(d.mean(),2),t=round(d.mean()/d.std()*np.sqrt(len(d)),1) if len(d)>2 else None))
    print(name,by); print(pd.DataFrame(r).to_string(index=False)); print()
for bot in ("g8b","g6"):
    X=g[(g.bot==bot)&(g.px>=.78)]; show(X,"px",[.78,.85,.9,.93,.95,.97,.98,.99],bot); show(X,"me",[-20,-1,0,.5,1,1.5,2,3,5,20],bot+" by edge the table gives (cents)"); show(X,"z",[1,1.5,1.75,2,2.5,3,9],bot)
