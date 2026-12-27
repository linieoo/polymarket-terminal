"""each run replaced by the mean of itself and the K-1 runs before it, hour by hour of the clock.  wn3avg.py IN.npz K OUT.npz"""
import sys; ARG=sys.argv; sys.argv=["x"]
import numpy as np, gruns
U,t,stats,st=gruns.load(ARG[1]); K=int(ARG[2]); idx={int(x):i for i,x in enumerate(t)}; S=np.zeros(U.shape,"float32"); C=np.zeros(U.shape,"int8")
for k in range(K):
    for i,x in enumerate(t):
        j=idx.get(int(x)-3600*k)
        if j is None: continue
        a=U[j][...,k:]; f=np.isfinite(a); n=a.shape[-1]; S[i][...,:n]+=np.where(f,a,0); C[i][...,:n]+=f
own=np.isfinite(U); out=np.where(own,S/np.maximum(C,1),np.nan); print("mean change",np.nanmean(np.abs(out-U)))
np.savez(ARG[3],D=np.where(np.isfinite(out),np.round(out*100),-32768).astype("int32"),t=t,st=np.array(st),stats=np.array(stats))
