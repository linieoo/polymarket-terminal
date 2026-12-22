"""90 days, 25,900 windows: does Bitcoin drift back against the leader inside a 5-minute window (h < 0), and is the leader worth what the model says (won - p)?"""
import numpy as np, pandas as pd
D=np.load("/home/user/audit/d/b90.npz"); s0=int(D["s0"]); x,r5,r10,r90,K,fin,st=(D[k] for k in ("x","r5","r10","r90","K","fin","st")); c=np.load("/home/user/audit/d/b90_c.npy"); n=len(x); cs=np.concatenate([[0],np.cumsum(x)]); lv=c[0]+c[2]*np.log(r5)+c[3]*np.log(r10)+c[4]*np.log(r90)
def t5(z): th=np.arctan(z/np.sqrt(3)); return .5+(th+np.sin(th)*np.cos(th)*(1+2/3*np.cos(th)**2))/np.pi
def at(left):
    i=st+300-left; done=int(np.clip(60-left,0,60)); A=(cs[i]-cs[i-done])/max(done,1); S=x[i-1]; m=(done*A+(60-done)*S)/60; w=left-40 if left>60 else (60-done)**3/10800; sd=m*np.sqrt(np.exp(lv[i-1])*w); z=(m-K)/sd; e=1e-3; return z,(t5(z+e)-t5(z-e))/(2*e)*(60-done)/60/sd,S
Ls=np.arange(240,0,-10); Q=[at(int(L)) for L in Ls]; S=np.stack([q[2] for q in Q],1); d=np.stack([q[1] for q in Q],1); Z=np.stack([q[0] for q in Q],1); S1=np.concatenate([S[:,1:],x[st+299][:,None]],1); g=np.cumsum((d*(S1-S))[:,::-1],1)[:,::-1]; up=(fin>=K).astype(float); ts=s0+st; ok=(st>90000)
rows=[]
for nm,m in (("90 days",ok),("to 21 Oct",ok&(ts<1792540800)),("21 Oct-20 Nov",ok&(ts>=1792540800)&(ts<1795132800)),("20 Nov-13 Dec",ok&(ts>=1795132800)&(ts<1797120000)),("14-17 Dec",ok&(ts>=1797284400)&(ts<1797524000)),("17-20 Dec",ok&(ts>=1797524000))):
    for a,b in ((.5,1),(1,1.5),(1.5,2),(2,3)):
        r=[nm,f"{a}-{b}"]; W=[];H=[];P=[]; n_=0
        num=np.zeros(len(st)); hh=np.zeros(len(st)); k=np.zeros(len(st))
        for j,L in enumerate(Ls):
            if L<20: continue
            z=Z[:,j]; q=m&(np.abs(z)>=a)&(np.abs(z)<b)&np.isfinite(z); s=np.sign(z); num[q]+=np.where(s[q]>0,up[q],1-up[q])-t5(np.abs(z[q])); hh[q]+=s[q]*g[q,j]; k[q]+=1
        u=k>0; t=lambda v:v[u].mean()/v[u].std()*u.sum()**.5; rows.append((nm,f"{a}-{b}",int(k.sum()),int(u.sum()),round(100*num.sum()/k.sum(),2),round(t(num),1),round(100*hh.sum()/k.sum(),2),round(t(hh),1),round(100*(num-hh).sum()/k.sum(),2),round(t(num-hh),1)))
print(pd.DataFrame(rows,columns=["period","z","points","windows","won-model c","t","drift h c","t","hedged c","t"]).to_string(index=False))
