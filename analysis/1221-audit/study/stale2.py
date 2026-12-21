import sys; sys.path.insert(0,"/home/user/audit/work")
import numpy as np, pandas as pd
pd.set_option("display.width",250); pd.set_option("display.max_columns",40); pd.set_option("display.max_rows",300)
m=pd.read_pickle("/tmp/stale_m.pkl"); off=pd.read_pickle("/home/user/audit/work/off.pkl")
K={s:k for s,k in off.k.items() if k==k}; fin={s:v for s,v in off.final.items() if v==v}
def won(w,u):
    k=K.get(w); s=int(w.rsplit("-",1)[1]); f=fin.get(w,K.get(f"btc-updown-5m-{s+300}")); 
    return np.nan if k is None or f is None else float((f>=k)==(u==1))
m["won"]=[won(w,u) for w,u in zip(m.window,m.u)]; m=m.dropna(subset=["won"])
m["r"]=m.won/m.px-1-.05*(1-m.px); m["pnl"]=m.r*m.ntl; m["per"]=np.where(m.start<1797524000,"P0",np.where(m.start<1797670800,"P1","P2")); m["move"]=m.px-m.ask
def tab(y,by):
    rows=[]
    for k,g in y.groupby(by,observed=True):
        w=g.groupby("start").agg(p=("pnl","sum"),n=("ntl","sum")); r=w.p.sum()/w.n.sum(); se=np.sqrt(((w.p-r*w.n)**2).sum())/w.n.sum()
        d=dict(bin=k,buys=len(g),windows=len(w),px=round(g.px.mean(),3),won=round(g.won.mean(),3),ret=round(100*r,1),t=round(r/se,1))
        for p in ("P1","P2"): h=g[g.per==p]; d[p]=round(100*h.pnl.sum()/h.ntl.sum(),1) if len(h) else np.nan
        rows.append(d)
    return pd.DataFrame(rows).to_string(index=False)
A=m[m.bot.isin(["a1","a1fav","a1fe","a1ff","a1feq","a1fq","a1fm8","a1f1","a1fcb","a1fx","a1x","a1fs5","a1fxm","a1fv8","a1fv10"])]
print("a1 family by book age at the decision"); print(tab(A.drop_duplicates(["start","u","fts"]),"bin"))
print("a1fav"); print(tab(m[m.bot=="a1fav"],"bin"))
S=m[m.bot.isin(["s1","s2","s3","l1","l2","l3","l1b","s1d","s2d","l3d"])]; print("safe bots"); print(tab(S.drop_duplicates(["start","u","fts"]),"bin"))
A=A.assign(mv=pd.cut(A.move,[-1,-.05,-.02,-.005,.005,1])); print("a1 family by paid minus asked"); print(tab(A.drop_duplicates(["start","u","fts"]),"mv"))
