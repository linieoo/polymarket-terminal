import sys, numpy as np, pandas as pd, time
E=pd.read_pickle("newout/entries.pkl"); E["ahead"]=np.where(E.ask>=.5,"ahead","behind"); E["day"]=[time.strftime("%a %d",time.gmtime(t-5*3600)) for t in E.t]; E["hour"]=[time.gmtime(t-5*3600).tm_hour for t in E.t]
C=["m5","f5","f15","f30","f60","fend","endc"]
def cell(y,c):
    y=y[y[c].notna()]
    if len(y)<8 or y.end.nunique()<4: return ""
    w=y.groupby("end")[c].agg(["sum","size"]); m=w["sum"].sum()/w["size"].sum(); se=np.sqrt(((w["sum"]-m*w["size"])**2).sum())/w["size"].sum(); return f"{m:+5.1f}({m/se:+4.1f})"
def show(X,by,name,C=C):
    r=[]
    for g,x in X.groupby(by,observed=True): r.append(dict(cell=" ".join(map(str,g)) if isinstance(g,tuple) else str(g),n=len(x),ends=x.end.nunique(),ask=round(100*x.ask.mean()),edge=round(100*x.edge.mean(),1),spread=round(100*(x.ask-x.bid).mean(),1),**{c:cell(x,c) for c in C}))
    print(name); print(pd.DataFrame(r).to_string(index=False)); print()
if __name__=="__main__":
    pd.set_option("display.width",250); m=float(sys.argv[1]) if len(sys.argv)>1 else .04
    X=E[(E.edge>=m)&(E.edge<.2)&E.ask.between(.05,.95)&(E.left>=5)]
    show(X,["kind","ahead"],f"edge {100*m:g}c or more, 5+ minutes left: cents a share; f = without the coin's own move, t by end")
    show(X,["kind"],"by market"); show(X[X.kind.isin(["strikes","noon","1h","4h"])],["coin","ahead"],"by coin (no 5m/15m)")
    X["e"]=pd.cut(X.edge,[.02,.03,.04,.05,.07,.1,.2]); Y=E[(E.edge<.2)&E.ask.between(.05,.95)&(E.left>=5)&E.kind.isin(["strikes","noon","1h","4h"])].copy(); Y["e"]=pd.cut(Y.edge,[.0199,.03,.04,.05,.07,.1,.2]); show(Y,["e"],"by size of the gap (strikes, noon, 1h, 4h)"); show(Y,["ahead","e"],"by side and size of the gap")
