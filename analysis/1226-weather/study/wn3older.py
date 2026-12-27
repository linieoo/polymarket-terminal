"""each run replaced by the mean of the runs A..B hours before it (what the market has known for a while).  wn3older.py IN.npz A B OUT.npz"""
import sys; ARG=sys.argv; sys.argv=["x"]
import numpy as np, gruns
U,t,stats,st=gruns.load(ARG[1]); A,B=int(ARG[2]),int(ARG[3]); idx={int(x):i for i,x in enumerate(t)}; S=np.zeros(U.shape,"float32"); C=np.zeros(U.shape,"int8")
for k in range(A,B+1):
    for i,x in enumerate(t):
        j=idx.get(int(x)-3600*k)
        if j is None: continue
        a=U[j][...,k:]; f=np.isfinite(a); n=a.shape[-1]; S[i][...,:n]+=np.where(f,a,0); C[i][...,:n]+=f
own=np.isfinite(U); out=np.where(own,np.where(C>0,S/np.maximum(C,1),U),np.nan)
np.savez(ARG[4],D=np.where(np.isfinite(out),np.round(out*100),-32768).astype("int32"),t=t,st=np.array(st),stats=np.array(stats))
