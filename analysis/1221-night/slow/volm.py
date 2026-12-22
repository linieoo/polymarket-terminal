"""Volatility forecast for 15 minutes to 30 days from two years of minute candles, with the week's rhythm; checked out of sample on Nov-Dec 2026"""
import numpy as np, glob, sys, time, pickle
from scipy.optimize import minimize
from scipy.stats import t as T
D="/home/user/audit/d/bin1m"; WIN=(60,360,1440,10080,43200); H=(15,60,240,720,1440,4320,10080,20160,43200)
def load(s):
    x=np.concatenate([np.load(p) for p in sorted(glob.glob(f"{D}/{s}-*.npy"))]); return x[np.argsort(x[:,0])]
def season(ts,r2,half=720):
    """hour-of-week multiplier of variance (mean 1), half-hour cells smoothed"""
    c=((ts//1800)%336).astype(int); base=np.convolve(r2,np.ones(1440)/1440,mode="same"); u=r2/np.maximum(base,1e-12); m=np.bincount(c,np.minimum(u,50),336)/np.bincount(c,minlength=336); k=np.array([1,2,1])/4; m=np.convolve(np.r_[m[-1],m,m[0]],k,mode="valid"); return m/m.mean()
def feats(ts,r2,se):
    c=((ts//1800)%336).astype(int); u=r2/se[c]; cs=np.concatenate([[0],np.cumsum(u)]); n=len(u); F=np.full((n+1,len(WIN)),np.nan)
    for j,w in enumerate(WIN): F[w:,j]=(cs[w:]-cs[:-w])/w
    return F   # F[i] uses minutes before i
def season_ahead(ts,se,h):
    c=((ts//1800)%336).astype(int); cs=np.concatenate([[0],np.cumsum(se[c])]); i=np.arange(len(ts)+1); e=np.minimum(i+h,len(ts)); return (cs[e]-cs[i])/np.maximum(e-i,1)
def fit(X,y2,h):
    """log v = a + sum b log F ; quasi likelihood on squared return with t-like robust loss"""
    L=np.log(X)
    def f(p):
        lv=p[0]+L@p[1:]; q=y2/np.exp(lv); nu=5.0; return np.mean(.5*lv+(nu+1)/2*np.log1p(q/(nu-2)))+.02*np.sum(p[1:]**2)*0
    p0=np.r_[-.5,np.full(L.shape[1],.95/L.shape[1])]; r=minimize(f,p0,method="L-BFGS-B",bounds=[(-8,3)]+[(0,1.2)]*L.shape[1]); return r.x
if __name__=="__main__":
    for s in ("BTCUSDT","ETHUSDT"):
        x=load(s); ts=x[:,0]; lc=np.log(x[:,4]); r=np.diff(np.r_[np.log(x[0,1]),lc]); r2=r*r; cut=int(np.searchsorted(ts,1793491200)) # 1 Nov 2026
        se=season(ts[:cut],r2[:cut]); F=feats(ts,r2,se); lp=np.r_[np.log(x[0,1]),lc]; out={"season":se,"win":WIN,"H":H,"b":{}}
        print(s,"season min/max %.2f %.2f"%(se.min(),se.max()))
        hi=np.log(x[:,2]); lo=np.log(x[:,3])
        for h in H:
            sa=season_ahead(ts,se,h); idx=np.arange(43200,len(ts)-h,60 if h<=1440 else 240); y=lp[idx+h]-lp[idx]; tr=idx+h<cut; te=idx>=cut
            b=fit(F[idx[tr]],y[tr]**2/(h*sa[idx[tr]]),h); v=np.exp(b[0]+np.log(F[idx])@b[1:])*h*sa[idx]; z=y/np.sqrt(v); k=np.sqrt(np.mean(np.minimum(z[tr]**2,25))); nu,_,sc=T.fit(z[tr],floc=0); 
            a24=np.sqrt(np.mean((y[te]/np.sqrt(F[idx[te],2]*h))**2)); out["b"][h]=(b,nu,sc)
            print(f" h {h:5d} min: b {np.round(b,2)} | t df {nu:.1f} scale {sc:.2f} | test sd of z {z[te].std():.2f} (24h-vol naive {a24:.2f}) mean z {z[te].mean():+.2f} n {te.sum()//max(1,h//60 if h<=1440 else h//240)} | |z|>1 {np.mean(abs(z[te]/sc)>1):.2f} (t says {2*T.sf(1,nu):.2f}) >2 {np.mean(abs(z[te]/sc)>2):.3f} ({2*T.sf(2,nu):.3f})")
        pickle.dump(out,open(f"/home/user/audit/slow/vol-{s}.pkl","wb"))
