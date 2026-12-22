"""What besides z tells that the leader is about to lose? 90 days, points every 5 s with 1 <= |z| < 4."""
import sys; sys.path.insert(0,"/home/user/audit/scripts"); import warnings; warnings.filterwarnings("ignore"); import numpy as np, pandas as pd, cl90r as c
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import HistGradientBoostingClassifier
Z=np.load("/home/user/audit/d/cl90_z.npy"); Ls=np.arange(240,9,-1); rows=[]; st=c.st; N=len(st); az=np.abs(Z); sg=np.sign(Z); import pandas as pd
ny=pd.to_datetime(st+c.S0,unit="s",utc=True).tz_convert("America/New_York"); hod=np.asarray(ny.hour+ny.minute/60); wd=np.asarray(ny.weekday>=5)
r1s=np.abs(np.r_[0,np.diff(c.lx)]); mx60=pd.Series(np.nan_to_num(r1s)).rolling(60,min_periods=1).max().values
for j in range(30,len(Ls),5):
    L=int(Ls[j]); i=st+300-L; k=c.ok&(az[:,j]>=1)&(az[:,j]<4)&~c.usd; s=sg[:,j]; w=np.where(s>0,c.up,~c.up.astype(bool)); S=c.cl[i-2]; lead=c.bn[i-1]+c.gap[i-2]
    d=dict(w=~w.astype(bool),z=az[:,j],L=L,dz5=s*(Z[:,j]-Z[:,j-5]),dz15=s*(Z[:,j]-Z[:,j-15]),dz30=s*(Z[:,j]-Z[:,j-30]),minz10=np.min(s[:,None]*Z[:,j-10:j+1],1),minz30=np.min(s[:,None]*Z[:,j-30:j+1],1),f1=c.r1[i-2]-c.r90[i-2],f10=c.r10[i-2]-c.r90[i-2],lv=c.r90[i-2],dist=np.log(np.abs(S-c.K)+1),ld=s*(lead-S)/S*1e4,ret60=s*(c.lx[i-2]-c.lx[i-62])*1e4,ret300=s*(c.lx[i-2]-c.lx[i-302])*1e4,mx=np.log(mx60[i-2]+1e-7)-.5*c.r90[i-2],hod=hod,wd=wd,win=np.arange(N),ts=st+c.S0)
    rows.append(pd.DataFrame(d)[k])
X=pd.concat(rows).replace([np.inf,-np.inf],np.nan).dropna(); X.to_pickle("/home/user/audit/d/cl90_f.pkl"); print(len(X),"points",X.win.nunique(),"windows, wrong",X.w.mean().round(4))
p0=2*(1-c0(X.z)) if 0 else None
th=np.arctan(X.z/np.sqrt(3)); X["p"]=.5-(th+np.sin(th)*np.cos(th)*(1+2/3*np.cos(th)**2))/np.pi; X["lp"]=np.log(X.p/(1-X.p)); A=X.ts<1794500000; B=~A
def ll(y,p): p=np.clip(p,1e-5,1-1e-5); return -(y*np.log(p)+(1-y)*np.log(1-p)).mean()
y=X.w.values.astype(float); print("model alone: logloss train %.5f test %.5f"%(ll(y[A],X.p[A]),ll(y[B],X.p[B])),"| calibrated on z:",end=" ")
F0=["lp"]; F1=["lp","z","L","dz5","dz15","dz30","minz10","minz30","f1","f10","lv","dist","ld","ret60","ret300","mx","wd"]
for nm,F in (("lp only",F0),("all",F1)):
    sc=StandardScaler().fit(X[A][F]); m=LogisticRegression(C=1.).fit(sc.transform(X[A][F]),y[A]); p=m.predict_proba(sc.transform(X[F]))[:,1]; X["q_"+nm[:2]]=p; print(nm,"train %.5f test %.5f"%(ll(y[A],p[A]),ll(y[B],p[B])),dict(zip(F,m.coef_[0].round(2))) if len(F)>1 else "")
g=HistGradientBoostingClassifier(max_iter=150,learning_rate=.05,max_leaf_nodes=8,min_samples_leaf=2000,l2_regularization=10).fit(X[A][F1],y[A]); p=g.predict_proba(X[F1])[:,1]; X["q_gb"]=p; print("trees train %.5f test %.5f"%(ll(y[A],p[A]),ll(y[B],p[B])))
from sklearn.inspection import permutation_importance
T=X[B].sample(60000,random_state=1); r=permutation_importance(g,T[F1],T.w.astype(float),scoring="neg_log_loss",n_repeats=2,random_state=1); print({a:round(1e5*v,1) for a,v in sorted(zip(F1,r.importances_mean),key=lambda q:-q[1])})
X.to_pickle("/home/user/audit/d/cl90_f.pkl")
