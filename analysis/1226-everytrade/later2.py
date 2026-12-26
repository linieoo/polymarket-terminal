import numpy as np, pandas as pd
b=pd.read_pickle("newout/later.pkl"); h=b[b.bot.isin(["h3","h3b","h4","h5","h6"])].copy()
h=h.sort_values("ts").drop_duplicates(["start","asset","px"]); C=["m0","m0.166667","m1","m3","m5","m10","m20","m30"]; C=[c for c in C if c in h] 
h["endc"]=100*((h.win==True)-h.px-h.fee/h.sh).where(h.win.notna())
def show(X,name):
    r=[]
    for g,x in X.groupby("g",observed=True):
        d=dict(g=str(g),buys=len(x),windows=x.start.nunique())
        for c in C+["endc"]:
            w=x[x[c].notna()].groupby("start")[c].mean(); d[c]=f"{w.mean():+5.1f} ({w.mean()/(w.std()/np.sqrt(len(w))):+4.1f})" if len(w)>2 else ""
        r.append(d)
    print(name); print(pd.DataFrame(r).to_string(index=False)); print()
h["g"]=pd.cut(h.edge2,[-.2,.02,.03,.04,.05,.07,.1,.5]); show(h,"by edge at the buy")
h["g"]=pd.cut(h.edge2,[-.2,.03,.05,.5]); show(h,"by edge at the buy")
x=h[h.edge2>.045].copy(); x["g"]=pd.cut(x.left/60,[4,15,30,50.2]); show(x,"4.5c+ by minutes left"); x["g"]=pd.cut(x.px,[0,.5,.6,.75,.9,1]); show(x,"4.5c+ by price"); x["g"]=np.where(x["yes"]==True,"Up","Down"); show(x,"4.5c+ by side")
h["g"]=np.where(h["yes"]==True,"Up","Down"); show(h,"all by side")
