import numpy as np, pandas as pd, sys
sys.argv=["x"]; src=open("stop2.py").read().split("res={}")[0]; exec(src)
ZS=(-9,-2,-1.5,-1,-.75,-.5,-.25,0,.25)
for zs in ZS:
    e=exits(st,z,b1,a1,left,up,zs); F[f"x{zs}"]=np.where(F.su>0,e[:,0],e[:,1])
def rule(z0,z1,lo,hi,a,b):
    m=(F.z>=z0)&(F.z<z1)&(F.askd>=lo-1e-9)&(F.askd<=hi+1e-9)&F.secs_left.between(a,b)&F.agree
    return F[m].drop_duplicates("start")
print("mean return % by exit threshold (P1 / P2), and sd")
for r in ((0,9,.5,.8,30,290),(0.5,9,.5,.8,30,290),(.5,9,.8,.95,20,290),(1,9,.8,.95,20,240),(1.25,9,.8,.95,20,240),(1.5,9,.8,.95,20,240),(1,9,.9,.99,20,240),(1.5,9,.9,.99,20,240),(1.75,9,.9,.99,20,240)):
    X=rule(*r); o=[]
    for zs in ZS:
        q=X[f"x{zs}"]/X.askd-1-.05*(1-X.askd); o.append(f"{zs}: {100*q[X.per=='P1'].mean():+.1f}/{100*q[X.per=='P2'].mean():+.1f} sd{100*q.std():.0f}")
    print(r,"n",len(X),"  ".join(o))
