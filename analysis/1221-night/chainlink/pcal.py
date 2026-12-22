"""Calibrated chance that the leader wins given z and the seconds left: 85 days before 14 Dec, exact Chainlink + nowcast. Saved as a grid."""
import sys; sys.path.insert(0,"/home/user/audit/scripts"); import warnings; warnings.filterwarnings("ignore"); import numpy as np, pandas as pd, cl90r as c, pickle
from sklearn.linear_model import LogisticRegression
Z=np.load("/home/user/audit/d/cl90_z.npy"); Ls=np.arange(240,9,-1); az=np.abs(Z); sg=np.sign(Z); won=np.where(sg>0,c.up[:,None],~c.up.astype(bool)[:,None]); ts=c.st+c.S0; tr=c.ok&(ts<1797284400)&~c.usd
def lp(z): th=np.arctan(z/np.sqrt(3)); p=.5-(th+np.sin(th)*np.cos(th)*(1+2/3*np.cos(th)**2))/np.pi; p=np.clip(p,1e-6,.5); return np.log(p/(1-p))
def F(z,L):
    a=lp(z); u=np.log(L/60.); z2=np.minimum(z,6); return np.stack([a,a*u,a*u*u,z2,z2*u,z2*z2,u,u*u,np.maximum(0,60-L)/60,z2*np.maximum(0,60-L)/60],-1)
X=[];Y=[]
for j in range(0,len(Ls),6):
    k=tr&(az[:,j]>.3)&(az[:,j]<6); X.append(F(az[k,j],np.full(k.sum(),Ls[j]))); Y.append(~won[k,j].astype(bool))
X=np.concatenate(X);Y=np.concatenate(Y).astype(float); mu,sd=X.mean(0),X.std(0); m=LogisticRegression(C=100,max_iter=2000).fit((X-mu)/sd,Y); pw=lambda z,L:m.predict_proba((F(np.asarray(z,float),np.asarray(L,float))-mu)/sd)[:,1]
pickle.dump((mu,sd,m.coef_[0],m.intercept_[0]),open("/home/user/audit/d/pcal.pkl","wb"))
print("chance the leader is wrong %, calibrated (model) by z and seconds left"); g=(1,1.25,1.5,1.75,2,2.5,3)
for L in (15,25,35,50,75,100,150,200,240): print(L,"  ".join(f"z{z}: {100*pw([z],[L])[0]:.2f} ({100/(1+np.exp(-lp(z))):.1f})" for z in g))
te=c.ok&~c.usd&(ts>=1797284400)
for nm,q in (("train",tr),("14-21 Dec",te)):
    for a,b in ((1,1.5),(1.5,2),(2,3)):
        r=[]
        for l0,l1 in ((10,30),(30,60),(60,120),(120,241)):
            J=np.nonzero((Ls>=l0)&(Ls<l1))[0][::5]; e=[];o=[]
            for j in J: k=q&(az[:,j]>=a)&(az[:,j]<b); e.append(pw(az[k,j],np.full(k.sum(),Ls[j]))); o.append(~won[k,j].astype(bool))
            e=np.concatenate(e);o=np.concatenate(o); r.append(f"{l0}-{l1}s: real {100*o.mean():.2f} calibrated {100*e.mean():.2f} ({len(o)})")
        print(nm,f"z {a}-{b}"," | ".join(r))
