"""One buy per hourly window at the first price a real taker paid that is `m` under the calibrated chance of the leader."""
import sys; sys.path.insert(0,"/home/user/audit/scripts"); import numpy as np, pandas as pd, pickle
mu,sd,w,b=pickle.load(open("/home/user/audit/d/pcal.pkl","rb"))
def lp(z): th=np.arctan(z/np.sqrt(3)); p=.5-(th+np.sin(th)*np.cos(th)*(1+2/3*np.cos(th)**2))/np.pi; p=np.clip(p,1e-6,.5); return np.log(p/(1-p))
def F(z,L):
    a=lp(z); u=np.log(L/60.); z2=np.minimum(z,6); return np.stack([a,a*u,a*u*u,z2,z2*u,z2*z2,u,u*u,np.maximum(0,60-L)/60,z2*np.maximum(0,60-L)/60],-1)
def pw(z,L): x=(F(np.asarray(z,float),np.clip(np.asarray(L,float),10,240))-mu)/sd@w+b; return 1/(1+np.exp(-x))
def load(kind):
    T=pd.read_pickle(f"/home/user/audit/hr/T-{kind}.pkl"); T=T[T.z.notna()].copy(); a=np.abs(T.z.values); p=pw(a,T.left.values); T["pc"]=np.where(T.z>0,1-p,p); ny=pd.to_datetime(T.end,unit="s",utc=True).dt.tz_convert("America/New_York"); T["nyh"]=ny.dt.hour; T["wd"]=ny.dt.weekday; return T
def pick(T,m=.02,z0=.5,z1=99,q0=.5,q1=.98,l0=10,l1=240,minusd=0.,skip=()):
    X=T[(T.pc-T.q-.01*T.q*(1-T.q)>=m)&(T.z>=z0)&(T.z<z1)&(T.q>=q0)&(T.q<=q1)&(T.left>=l0)&(T.left<=l1)&(T.usd>=minusd)&~T.nyh.isin(skip)]; return X.sort_values(["start","ts"]).groupby("start").first().reset_index()
def line(P,nm,usd=50.):
    if len(P)<5: print(nm,len(P)); return
    r=P.ret/P.q; days=(P.end.max()-P.end.min())/86400; h=P.end<P.end.median(); wk=((P.end-1793491200)//(7*86400)); c=(r*usd).cumsum(); dd=(c.cummax().clip(lower=0)-c).max()
    print(f"{nm:52s} {len(P):4d} buys ({len(P)/days:4.1f}/day) {(P.won==0).sum():3d} lost, price {P.q.mean():.3f} calibrated {P.pc.mean():.3f} won {P.won.mean():.3f} | {100*r.mean():+.2f}% a buy (t {r.mean()/r.std()*len(r)**.5:+.1f}), ${(r*usd).sum()/days:+.1f}/day at ${usd:.0f}, fall ${dd:.0f} | halves {100*r[h].mean():+.1f} / {100*r[~h].mean():+.1f}% | weeks",(100*r.groupby(wk).mean()).round(0).astype(int).tolist())
if __name__=="__main__":
    T=load(sys.argv[1] if len(sys.argv)>1 else "1h")
    for m in (-1,0.,.01,.02,.03,.05): line(pick(T,m),f"z>=.5 price .5-.98 edge>={m}")
    for z0,z1 in ((0,.5),(.5,1),(1,1.5),(1.5,2),(2,3)): line(pick(T,.01,z0,z1,.5,.985),f"z {z0}-{z1} edge>=.01"); line(pick(T,-1,z0,z1,.5,.985),f"z {z0}-{z1} any price")
    for l0,l1 in ((10,60),(60,120),(120,180),(180,240)): line(pick(T,.02,l0=l0,l1=l1),f"z>=.5 edge>=.02 {l0}-{l1} s left")
    for q0,q1 in ((.5,.7),(.7,.85),(.85,.93),(.93,.98)): line(pick(T,.02,q0=q0,q1=q1),f"z>=.5 edge>=.02 price {q0}-{q1}")
    line(pick(T,-1,1.5,q0=.85),"z>=1.5 price .85-.98 any (g8-like)"); line(pick(T,-1,2.,q0=.85,q1=.99),"z>=2 .85-.99 (g2-like)")
