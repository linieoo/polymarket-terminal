import sys; sys.path.insert(0,"/home/user/audit/scripts"); import warnings; warnings.filterwarnings("ignore"); import numpy as np, pandas as pd, cl90r as c
Ls=(200,150,100,75,50,35,25,15); st=c.st; rows=[]
for L in Ls:
    m,s=c.state(L,4e-5); sd=np.sqrt(s*s+.36); z=(m-c.K)/sd; g=np.sign(z); i=st+300-L; S=c.cl[i-2]; lead=c.bn[i-1]+c.gap[i-2]; e=(c.fin-m)/sd
    rows.append(pd.DataFrame(dict(L=L,z=np.abs(z),g=g,ld=(lead-S)/S*1e4,e=e,ok=c.ok&~c.usd,ts=st,w=np.where(g>0,~c.up.astype(bool),c.up.astype(bool)))))
X=pd.concat(rows); X=X[X.ok&np.isfinite(X.e)&np.isfinite(X.ld)]
X["b"]=pd.cut(X.ld,[-99,-8,-4,-2,-1,-.5,0,.5,1,2,4,8,99])
print("error of the forecast final price in model sds (mean, sd, robust sd) by the nowcast's gap (bp, signed up)"); 
for l,V in X.groupby("L"): 
    t=V.groupby("b",observed=True).e.agg(["size","mean","std",lambda v:np.subtract(*np.percentile(v,[84,16]))/2]); t.columns=["n","mean","sd","rsd"]; print("left",l); print(t.round(2).T.to_string())
