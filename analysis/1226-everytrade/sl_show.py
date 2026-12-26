import sys, numpy as np, pandas as pd, time
b=pd.read_pickle("newout/slowbuys.pkl"); C=["m0.17","m5","f5","m15","f15","f30","f60","endc"]
def show(X,name,C=C,key="end"):
    r=[]
    for g,x in X.groupby("g",observed=True):
        d=dict(g=str(g),buys=len(x),ends=x[key].nunique(),paid=round(100*(x.paid*x.sh).sum()/x.sh.sum(),1))
        for c in C:
            y=x[x[c].notna()]
            if len(y)<4: d[c]=""; continue
            w=y.groupby(key).apply(lambda q:pd.Series(dict(s=(q[c]*q.sh).sum(),n=q.sh.sum())),include_groups=False); m=w.s.sum()/w.n.sum(); se=np.sqrt(((w.s-m*w.n)**2).sum())/w.n.sum(); d[c]=f"{m:+5.1f}({m/se:+4.1f})"
        r.append(d)
    print(name); print(pd.DataFrame(r).to_string(index=False)); print()
if __name__=="__main__":
    pd.set_option("display.width",250)
    x=b[b.liq=="taker"].copy(); x["g"]=x.bot; show(x[x.bot.isin("v8w v8 v9 v9s v15 v15b v17 v28 v31 v34 v34b v35 v35b v6 v7 v9h v10 v11".split())],"taker buys: cents a share later (t by end); f = without the coin's own move")
    x=b[b.liq=="maker"].copy(); x["g"]=x.bot; show(x[x.bot.isin("v12 v12b v13 v14 v16 v16b v16c v29 v29b v25".split())],"resting orders")
