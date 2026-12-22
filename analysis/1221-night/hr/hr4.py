"""Do the cheap prices of hourly windows last? Buy at a later taker's price instead of the first one; and how many dollars trade there."""
import sys; from hr3 import *
T=load("1h"); T=T.sort_values(["start","ts"]).reset_index(drop=True); fee=.01*T.q*(1-T.q); T["edge"]=T.pc-T.q-fee
def delayed(m,z0,q0,q1,d,within=30,l1=240,l0=10):
    ok=(T.edge>=m)&(T.z>=z0)&(T.q>=q0)&(T.q<=q1)&(T.left>=l0)&(T.left<=l1); X=T[ok]; f=X.groupby("start").first(); out=[]
    G=X.groupby("start"); 
    for s,r in f.iterrows():
        g=G.get_group(s); g=g[(g.buyup==r.buyup)&(g.ts>=r.ts+d)&(g.ts<=r.ts+d+within)]
        if len(g): out.append(g.iloc[0])
    return pd.DataFrame(out)
for nm,(m,z0,q0,q1) in {"edge>=0 z>=.5 .5-.98":(0,.5,.5,.98),"edge>=.02 z>=.5 .5-.98":(.02,.5,.5,.98),"any z>=1.5 .85-.98":(-1,1.5,.85,.98),"edge>=.01 z>=1 .7-.98":(.01,1,.7,.98)}.items():
    for d in (0,1,2,5,10,20): line(delayed(m,z0,q0,q1,d),f"{nm}, {d}s later")
X=T[(T.left>=10)&(T.left<=240)&(T.edge>=0)&(T.z>=.5)&(T.q>=.5)&(T.q<=.98)]; u=X.groupby("start").usd.sum(); print("dollars of takers at such prices per window with any: median",u.median().round(0),"mean",u.mean().round(0),"p25",u.quantile(.25).round(0),"p75",u.quantile(.75).round(0),"windows",len(u))
X=T[(T.left>=10)&(T.left<=240)&(T.z>=1.5)&(T.q>=.85)&(T.q<=.98)]; u=X.groupby("start").usd.sum(); print("same for the safe rule: median",u.median().round(0),"mean",u.mean().round(0),"windows",len(u))
# cap each window at what others took: a $B bot limited to half of the takers' dollars at such prices
for B in (50,200,500):
    X=T[(T.left>=10)&(T.left<=240)&(T.edge>=0)&(T.z>=.5)&(T.q>=.5)&(T.q<=.98)].copy(); X["c"]=X.groupby("start").usd.cumsum(); X["take"]=np.clip(B-(X.c-X.usd),0,X.usd); r=(X["take"]*X.ret/X.q).groupby(X.start).sum(); tk=X.groupby("start")["take"].sum(); print(f"take the first ${B} of what takers got at edge>=0: ${r.sum()/33:.1f}/day on ${tk.sum()/33:.0f}/day, {100*r.sum()/tk.sum():+.2f}%, t {r.mean()/r.std()*len(r)**.5:.1f}")
    X=T[(T.left>=10)&(T.left<=240)&(T.z>=1.5)&(T.q>=.85)&(T.q<=.98)].copy(); X["c"]=X.groupby("start").usd.cumsum(); X["take"]=np.clip(B-(X.c-X.usd),0,X.usd); r=(X["take"]*X.ret/X.q).groupby(X.start).sum(); tk=X.groupby("start")["take"].sum(); print(f"   safe rule: ${r.sum()/33:.1f}/day on ${tk.sum()/33:.0f}/day, {100*r.sum()/tk.sum():+.2f}%, t {r.mean()/r.std()*len(r)**.5:.1f}")
