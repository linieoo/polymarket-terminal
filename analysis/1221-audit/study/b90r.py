"""Does BTC revert or trend over the minutes of a window? Regress the final average's surprise on past moves, 90 days, both halves."""
import numpy as np, pandas as pd
D=np.load("/home/user/audit/d/b90.npz"); s0=int(D["s0"]); x,r5,r10,r90,K,fin,st=(D[k] for k in ("x","r5","r10","r90","K","fin","st")); c=np.load("/home/user/audit/d/b90_c.npy"); lx=np.log(x); v=np.exp(c[0]+c[2]*np.log(r5)+c[3]*np.log(r10)+c[4]*np.log(r90)); cs=np.concatenate([[0],np.cumsum(x)])
q=st>90000; S=st[q]; Kq,fq=K[q],fin[q]; half=len(S)//2; H=(5,15,30,60,120,240,600,1800)
def step(i): return np.stack([lx[i-1-a]-lx[i-1-b] for a,b in zip((0,)+H[:-1],H)],1)   # disjoint past moves: 0-5 s, 5-15 s, ...
from numpy.linalg import lstsq
for L in (230,150,90,60,40,20):
    i=S+300-L; done=min(max(60-L,0),60); A=(cs[i]-cs[i-done])/max(done,1); P=x[i-1]; m=(done*A+(60-done)*P)/60; w=L-40 if L>60 else (60-done)**3/10800
    y=(np.log(fq)-np.log(m)); sd=np.sqrt(v[i-1]*w); e=y/sd; X=step(i)/sd[:,None]; k=np.abs(e)<4; k&=np.isfinite(X).all(1)
    out=[]
    for mm in (np.arange(len(S))<half,np.arange(len(S))>=half,np.ones(len(S),bool)):
        z=k&mm; b,*_=lstsq(X[z],e[z],rcond=None); res=e[z]-X[z]@b; se=np.sqrt(np.diag(np.linalg.inv(X[z].T@X[z]))*res.var()); out.append((b,b/se,1-res.var()/e[z].var()))
    print(f"left {L}: beta (all) "+" ".join(f"{a}:{b:+.3f}(t{t:+.1f}; {b1:+.2f}/{b2:+.2f})" for a,b,t,b1,b2 in zip(H,out[2][0],out[2][1],out[0][0],out[1][0]))+f"  R2 {100*out[2][2]:.2f}%")
