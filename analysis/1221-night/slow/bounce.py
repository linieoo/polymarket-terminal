"""Is Binance's last price of a second a fair price? The coin's move over the next L seconds explained by its last seconds' moves (1-second closes, 18 Nov - 21 Dec). bounce.py COIN"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, slowall, warnings; warnings.filterwarnings("ignore")
c=sys.argv[1]; slowall.START="2026-10-01"; X=slowall.Spot(c); a=pd.Timestamp("2026-11-18").timestamp(); b=X.end-400; t=np.arange(int(a),int(b),1); P=np.log(X(t)); n=len(P); r=np.r_[0,np.diff(P)]*1e4
print(c,"seconds",n,"price",round(float(np.exp(P[-1])),4),"sd of a second's move bp",round(r.std(),2),"share of seconds without a move",round((r==0).mean(),2))
for K in ((0,1,2,3,4,6,10,20,40),):
    # moves over the last k seconds in separate pieces
    e=np.array([1,2,3,5,10,20,40]); i=np.arange(60,n-320); D=[P[i]-P[i-1]]+[P[i-e[j]]-P[i-e[j+1]] for j in range(len(e)-1)]; D=np.array(D).T*1e4; h=len(i)//2
    for L in (2,5,15,60,200):
        y=(P[i+L]-P[i])*1e4; o=[]; 
        for s in (slice(0,h),slice(h,None)):
            b_=np.linalg.lstsq(D[s],y[s],rcond=None)[0]; o.append(b_)
        yh=D[h:]@o[0]; r2=1-((y[h:]-yh)**2).sum()/(y[h:]**2).sum(); print(f"  next {L:3d} s: a move of 1 bp in the last 1 | 1-2 | 2-3 | 3-5 | 5-10 | 10-20 | 20-40 s is followed by",*(f"{x:+.2f}/{z:+.2f}" for x,z in zip(*o)),"bp (first/second half) | explains",f"{100*r2:.2f}% out of sample",flush=True)
