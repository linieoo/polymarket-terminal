import sys, numpy as np, pandas as pd
sys.path.insert(0,"/home/user/polymarket-terminal/src")
from polysim.strategy.bots import leader_wrong
b=pd.read_pickle("newout/later.pkl"); b=b[b.bot.isin(["g1","g2","g6","g8","g8b","g10","g9","g7"])&b.z.notna()&(b.px>=.78)].sort_values("ts"); b=b.drop_duplicates(["start","asset","px"])
b["fw"]=[1-leader_wrong(z,l) for z,l in zip(b.z,b.left)]; b["me"]=100*(b.fw-b.px-b.fee/b.sh); b["endc"]=(100*((b.win==True).astype(float)-b.px-b.fee/b.sh)).where(b.win.notna())
C=[c for c in b if c[0]=="m" and c[1:2].isdigit()]
def show(by,bins):
    b["g"]=pd.cut(b[by],bins); r=[]
    for k,x in b.groupby("g",observed=True):
        d=dict(g=str(k),windows=x.start.nunique())
        for c in C+["endc"]:
            w=x[x[c].notna()].groupby("start")[c].mean(); d[c]=f"{w.mean():+5.2f} ({w.mean()/(w.std()/np.sqrt(len(w))):+4.1f})" if len(w)>3 else ""
        r.append(d)
    print("all g bots by",by); print(pd.DataFrame(r).to_string(index=False)); print()
show("me",[-20,0,.5,1,1.5,2,3,5,20]); show("me",[-20,1,2,20]); show("px",[.78,.9,.93,.95,.97,.98,.99])
