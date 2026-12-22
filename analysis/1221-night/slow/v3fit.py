"""Does a volatility forecast that also sees the last 5 and 15 minutes beat the slow one inside hourly and 4-hour windows? Two years of minute candles, fit before 1 Nov 2026, test after."""
import numpy as np, sys, fair, volm, volm2, warnings; warnings.filterwarnings("ignore")
from numpy.linalg import lstsq
W3=[5,15,60,360,1440,10080,43200]; HS=[5,10,15,20,30,45,60,90,120,180,240]
def feats(F,W):
    r2=np.diff(F.lp)**2; g=np.arange(int(F.ts[0]),int(F.ts[-1])+90*86400,60); cc=volm2.cell(g); u=r2/F.se[cc[:len(r2)]]; cs=np.concatenate([[0],np.cumsum(u)]); X=np.full((len(u)+1,len(W)),np.nan)
    for j,w in enumerate(W): X[w:,j]=(cs[w:]-cs[:-w])/w
    return X
if __name__=="__main__":
    for sym in ("BTCUSDT","ETHUSDT"):
        F=fair.Fair(sym); X=feats(F,W3); eps=np.nanmedian(X[:,4])*.02; L=np.log(X+eps); n=len(F.lp)-1
        print("==",sym,"minutes",n,"cut",F.cut)
        for h in HS:
            i=np.arange(43200+10,n-h,7); i=i[i+h<n]; sv=(F.cse[i+h]-F.cse[i]); y2=(F.lp[i+h]-F.lp[i])**2/sv; tr=i<F.cut-h; te=i>=F.cut
            # target: log of the sum of squared minute returns (less noisy than the squared move), scaled to the real move variance on the training part
            r2=np.r_[0,np.cumsum(np.diff(F.lp)**2)]; rv=np.log((r2[i+h]-r2[i])/sv+eps); A=np.c_[np.ones(len(i)),L[i]]; A0=np.c_[np.ones(len(i)),L[i][:,2:]]; out=[]
            for nm,B in (("slow",A0),("+5,15min",A)):
                b=lstsq(B[tr],rv[tr],rcond=None)[0]; v=np.exp(B@b); v*=np.mean(y2[tr]/v[tr]); z2=y2/v; ql=lambda m:np.mean(np.log(v[m])+z2[m]); out.append((nm,round(ql(tr),4),round(ql(te),4),round(np.mean(z2[te]),2),b.round(2)[1:].tolist()))
            print(f"h {h:4d} min:", " | ".join(f"{o[0]} qlike in {o[1]} out {o[2]} real/forecast var {o[3]} b {o[4]}" for o in out))
