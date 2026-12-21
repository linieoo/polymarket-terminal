"""A floor under the volatility: wrong % at z>=2 (and 1.5) by actual volatility over 90 days"""
import numpy as np
D=np.load("/home/user/audit/d/b90.npz"); c=np.load("/home/user/audit/d/b90_c.npy"); s0=int(D["s0"]); x,r5,r10,r90,K,fin,st=(D[k] for k in ("x","r5","r10","r90","K","fin","st")); cs=np.concatenate([[0],np.cumsum(x)]); lv=c[0]+c[2]*np.log(r5)+c[3]*np.log(r10)+c[4]*np.log(r90); v0=np.exp(lv); up=fin>=K; Zf=np.load("/home/user/audit/d/b90z.npz"); wd,mins,day=Zf["wd"],Zf["mins"],Zf["day"]; opn=wd&(mins>=570)&(mins<600)
L=np.arange(245,9,-1); b=1e4*np.sqrt(v0[st+150]*60); e=np.array([0,2,3,4,5,7,10,15,100])
def Zs(fl,opm=1.0,hz=0.0):
    v=np.maximum(v0,(fl*1e-4)**2/60); Z=np.empty((len(st),len(L)),np.float32)
    for j,l in enumerate(L):
        i=st+300-l; done=min(max(60-l,0),60); A=(cs[i]-cs[i-done])/max(done,1); m=(done*A+(60-done)*x[i-1])/60; w=l-40 if l>60 else (60-done)**3/10800; sd=m*np.sqrt(v[i-1]*np.where(opn,opm,1)*w*(1+hz*l/240)+(1.1e-5)**2); Z[:,j]=(m-K)/sd
    return Z
def ev(Z,z0,h=0):
    s=np.where(Z>=z0,1,np.where(Z<=-z0,-1,0)); run=np.zeros(len(s),int); prev=np.zeros(len(s),int); g=np.zeros(Z.shape,bool)
    for j in range(len(L)): run=np.where((s[:,j]!=0)&(s[:,j]==prev),run+1,np.where(s[:,j]!=0,1,0)); prev=s[:,j]; g[:,j]=(run>h)&(L[j]<=240)
    q=g.any(1); k=g.argmax(1); return q,(s[np.arange(len(s)),k]>0)!=up,L[k]
if __name__=="__main__":
    for fl in (0,2,3,4,5):
        Z=Zs(fl)
        for z0,h in ((2.0,0),(2.0,3),(1.5,0)):
            q,w,l=ev(Z,z0,h); print(f"floor {fl} bp/min z>={z0} held {h}: bought {q.sum()} wrong {100*w[q].mean():.2f}% left {l[q].mean():.0f}s | "+" ".join(f"{e[i]}-{e[i+1]}:{100*w[q&(b>=e[i])&(b<e[i+1])].mean():.1f}" for i in range(len(e)-1))+f" | US open {100*w[q&opn].mean():.1f}",flush=True)
