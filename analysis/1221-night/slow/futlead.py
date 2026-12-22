"""Does Binance's futures price run ahead of its spot price? dev = futures/spot against its mean of the last 5 minutes; what the spot does next.  futlead.py COIN"""
import sys, glob; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, slowall, warnings; warnings.filterwarnings("ignore")
def load(c,base=300):
    """seconds t, log spot, log futures, dev (causal)"""
    slowall.START="2026-10-01"; X=slowall.Spot(c); fs=sorted(glob.glob(f"/home/user/audit/d/futs/{c.upper()}USDT-*.npy")); t0=pd.Timestamp(fs[0][-12:-4]).timestamp(); F=pd.Series(np.concatenate([np.load(f) for f in fs])).ffill().bfill().values; t=np.arange(int(t0),int(t0)+len(F)); k=t<X.end-5; t=t[k]; F=np.log(F[k]); S=np.log(X(t)); b=F-S; cs=np.r_[0,np.cumsum(b)]; i=np.arange(len(b)); a=np.maximum(i-base,0); m=(cs[i]-cs[a])/np.maximum(i-a,1); d=b-m; d[:base]=0.; return X,t,S,F,d
if __name__=="__main__":
    c=sys.argv[1]; X,t,S,F,d=load(c); n=len(t); i=np.arange(400,n-320); r1=(S[i]-S[i-1])*1e4; D=d[i]*1e4; h=len(i)//2
    print(c,pd.to_datetime(t[0],unit="s").date(),"-",pd.to_datetime(t[-1],unit="s").date(),"dev sd bp",round(D.std(),2),"abs dev over 1, 2, 3 bp:",*(round((abs(D)>x).mean(),3) for x in (1,2,3)))
    for L in (1,2,5,15,60,200):
        y=(S[i+L]-S[i])*1e4; o=[]
        for s in (slice(0,h),slice(h,None)): A=np.c_[D[s],r1[s]]; o.append(np.linalg.lstsq(A,y[s],rcond=None)[0])
        yh=np.c_[D[h:],r1[h:]]@o[0]; print(f"  next {L:3d} s: spot follows {o[0][0]:.2f}/{o[1][0]:.2f} of the gap to the futures (first/second half), its own last second {o[0][1]:+.2f}/{o[1][1]:+.2f}; explains {100*(1-((y[h:]-yh)**2).sum()/(y[h:]**2).sum()):.2f}% of the moves out of sample")
    # does the futures price follow the spot instead?
    for L in (2,5,60):
        y=(F[i+L]-F[i])*1e4; print(f"  next {L:3d} s: futures follow the spot by {-np.linalg.lstsq(np.c_[D,r1],y,rcond=None)[0][0]:.2f} of the gap")
