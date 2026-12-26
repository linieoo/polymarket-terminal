"""When does the g rule lose?  past windows (1 Nov-14 Dec), margin 2c+: by hour, weekday, volatility, time left, price, direction of the last hour"""
import sys, numpy as np, pandas as pd, time
sys.path[:0]=["/home/user/ad/analysis/1221-night","/home/user/audit/scripts"]; sys.argv=["x","5m"]
import sixwk as s
X,W,Z,Ls=s.prep("5m",300); P={lag:s.rule(X,W,Z,Ls,"",lag=lag,tops=(.95,.98,.98),edge=.02) for lag in (1,2)}
for lag,p in P.items():
    f=.05*p.q*(1-p.q); p["ret"]=np.where(p.won>0,1-p.q-f,-.89*p.q-f)/p.q; t=pd.to_datetime(p.start,unit="s",utc=True).dt.tz_convert("America/New_York"); p["hour"]=t.dt.hour; p["wd"]=t.dt.dayofweek
    import cl90r as c; i=(p.start.values+300-p.left.values.astype(int)-lag)-c.S0; p["sig"]=c.sig[np.clip(i-2,0,len(c.sig)-1)]*1e4*60**.5
def tab(by,bins=None):
    print("by",by)
    a=[]
    for lag,p in P.items():
        g=pd.cut(p[by],bins) if bins is not None else p[by]; q=p.groupby(g,observed=True).ret.agg(["size","mean","std"]); q["t"]=q["mean"]/q["std"]*np.sqrt(q["size"]); a.append(q.assign(pct=(100*q["mean"]).round(2),t=q.t.round(1))[["size","pct","t"]].add_suffix(f"_{lag}s"))
    print(pd.concat(a,axis=1).to_string())
tab("hour",[-1,3,7,9,11,15,19,23]); tab("wd"); tab("sig",list(np.quantile(P[2].sig,[0,.2,.4,.6,.8,1]))); tab("left",[8,30,60,90,120,180,245]); tab("q",[.84,.88,.9,.92,.94,.96,.98]); 
