"""Chance that the leader of an hourly / 4-hour window wins, from two years of minute candles: volatility forecast with 5 and 15 minutes in it, then the measured chance per distance and time left.
Fit on windows that end before 1 Nov 2026."""
import numpy as np, pickle, fair, volm2, warnings; warnings.filterwarnings("ignore")
from scipy.stats import t as TD; from scipy.optimize import minimize
W3=[5,15,60,360,1440,10080,43200]; HS=[3,5,8,12,18,26,38,55,80,120,180]
def feats(F):
    r2=np.diff(F.lp)**2; g=np.arange(int(F.ts[0]),int(F.ts[-1])+90*86400,60); cc=volm2.cell(g); u=r2/F.se[cc[:len(r2)]]; cs=np.concatenate([[0],np.cumsum(u)]); X=np.full((len(u)+1,len(W3)),np.nan)
    for j,w in enumerate(W3): X[w:,j]=(cs[w:]-cs[:-w])/w
    return X
class Lead:
    def __init__(s,sym,cut=None):
        s.F=F=fair.Fair(sym); X=feats(F); s.eps=np.nanmedian(X[:,4])*.02; s.L=np.log(X+s.eps); n=len(F.lp)-1; r2=np.r_[0,np.cumsum(np.diff(F.lp)**2)]; s.b=[]
        for h in HS:
            i=np.arange(43300,F.cut-h,7); sv=F.cse[i+h]-F.cse[i]; rv=np.log((r2[i+h]-r2[i])/sv+s.eps); A=np.c_[np.ones(len(i)),s.L[i]]; b=np.linalg.lstsq(A,rv,rcond=None)[0]; b[0]+=np.log(np.mean((F.lp[i+h]-F.lp[i])**2/sv/np.exp(A@b))); s.b.append(b)
        s.b=np.array(s.b); s.par={}
    def var(s,i,h):
        """i minute index (minutes before i known), h minutes ahead (fractional)"""
        i=np.asarray(i); h=np.maximum(np.asarray(h,float),1.); L=s.L[i]; q=np.interp(np.log(h),np.log(HS),np.arange(len(HS))); a=np.floor(q).astype(int); w=q-a; b=np.minimum(a+1,len(HS)-1); lv=lambda k:s.b[k,0]+np.einsum("ij,ij->i",L,s.b[k,1:]); e=np.minimum(i+np.ceil(h).astype(int),len(s.F.cse)-1); return np.exp(lv(a)*(1-w)+lv(b)*w)*(s.F.cse[e]-s.F.cse[i])*h/np.ceil(h)
    def fit(s,W,Ls,step=10):
        F=s.F; mid=(F.lp[1:]+F.lp[:-1])/2; mid=np.r_[F.lp[0],mid]; P=[]
        st=np.arange(43300,F.cut-W-1,step)
        for l in Ls:
            i=st+W-l; z=(F.lp[i]-mid[st])/np.sqrt(s.var(i,np.full(len(i),l-.67))); w=np.where(z>=0,mid[st+W]>=mid[st],mid[st+W]<mid[st]); z=np.abs(z)
            f=lambda p:-np.mean(np.where(w,TD.logcdf(z*p[0],np.exp(p[1])),TD.logsf(z*p[0],np.exp(p[1])))); r=minimize(f,[1.,1.6],method="Nelder-Mead",options=dict(xatol=1e-3,fatol=1e-7,maxiter=120)); s.par[(W,l)]=(r.x[0],float(np.exp(r.x[1])))
            c=np.digitize(z,[0,.25,.5,.75,1,1.25,1.5,2,2.5,3,9])-1; m=TD.cdf(z*r.x[0],np.exp(r.x[1])); P.append(f"  {l:3d} min left: scale {r.x[0]:.2f} df {np.exp(r.x[1]):5.1f} | real minus fit by z (0 .25 .5 .75 1 1.25 1.5 2 2.5 3): "+" ".join(f"{100*(w[c==k].mean()-m[c==k].mean()):+.1f}" for k in range(10)))
        return P
    def chance(s,z,W,l):
        ks=sorted(k[1] for k in s.par if k[0]==W); a=np.interp(l,ks,[s.par[(W,k)][0] for k in ks]); nu=np.interp(l,ks,[s.par[(W,k)][1] for k in ks]); return TD.cdf(z*a,nu)
if __name__=="__main__":
    import sys
    for sym in sys.argv[1:]:
        Q=Lead(sym); print("==",sym)
        for W,Ls in ((60,(4,7,10,15,20,30,40,50)),(240,(10,20,40,60,90,120,150,180,210))): print(W,"min windows"); print("\n".join(Q.fit(W,Ls)))
        pickle.dump({"b":Q.b,"eps":Q.eps,"par":Q.par},open(f"lead-{sym}.pkl","wb"))
