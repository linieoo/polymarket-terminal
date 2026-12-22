"""Volatility forecast, second version: the week's rhythm in New York time (summer time moves it by an hour in UTC), weekends measured against a 7-day base,
and half-hour moves instead of the sum of minute moves (trending hours move further, bouncing hours less)."""
import numpy as np, glob, sys, time, pickle, datetime as dt
from zoneinfo import ZoneInfo
from volm import load, fit, WIN, H
NY=ZoneInfo("America/New_York")
def cell(ts):
    """half-hour of the week in New York time, 0 = Monday 00:00"""
    ts=np.asarray(ts,dtype=np.int64); d=ts//86400; u,inv=np.unique(d,return_inverse=True); off0=np.array([int(dt.datetime.fromtimestamp(int(k)*86400,NY).utcoffset().total_seconds()) for k in u]); off1=np.array([int(dt.datetime.fromtimestamp(int(k)*86400+86399,NY).utcoffset().total_seconds()) for k in u]); o=np.where(ts%86400<6.5*3600,off0[inv],off1[inv]); return (((ts+o)//1800+3*48)%336).astype(int)      # 1 Jan 1970 was a Thursday
def smooth(m,k=np.array([1,2,1])/4): return np.convolve(np.r_[m[-1],m,m[0]],k,mode="valid")
def season2(ts,r,mix=.6,cap=30):
    r2=r*r; n=len(r2); k=10080; cs=np.r_[0,np.cumsum(r2)]; a=np.clip(np.arange(n)-k//2,0,n); b=np.clip(np.arange(n)+k//2,0,n); base=(cs[b]-cs[a])/np.maximum(b-a,1); c=cell(ts); u=np.minimum(r2/base,60); m1=np.bincount(c,u,336)/np.bincount(c,minlength=336); m1=smooth(m1); m1/=m1.mean()
    # half-hour moves against the sum of minute moves, pooled over weekdays / weekend days by time of day
    s=np.nonzero(np.asarray(ts,dtype=np.int64)%1800==0)[0]; s=s[s+30<=n]; R=np.add.reduceat(r,s)[:len(s)]; q=np.add.reduceat(r2,s)[:len(s)]; y=np.minimum(R*R/np.maximum(base[s]*30*m1[c[s]],1e-14),cap); h=c[s]; tod=h%48; we=h>=240; vr=np.zeros(336)
    for w in (False,True):
        v=np.bincount(tod[we==w],y[we==w],48)/np.maximum(np.bincount(tod[we==w],minlength=48),1); v=smooth(smooth(v)); vr[(np.arange(336)>=240)==w]=v[np.arange(336)[(np.arange(336)>=240)==w]%48]
    m=m1*(vr/vr.mean())**mix; return m1,m/m.mean()
if __name__=="__main__":
    from scipy.stats import t as T
    for s in ("BTCUSDT","ETHUSDT"):
        x=load(s); ts=x[:,0]; lp=np.r_[np.log(x[0,1]),np.log(x[:,4])]; r=np.diff(lp); r2=r*r; cut=int(np.searchsorted(ts,1793491200)); m1,m2=season2(ts[:cut],r[:cut],1.0); c=cell(ts); best={}
        old=pickle.load(open(f"/home/user/audit/slow/vol-{s}.pkl","rb")); cu=((ts//1800)%336).astype(int); tr0=int(np.searchsorted(ts,1767225600))   # train 2025, test 2026
        for nm,se,cc in (("old season",old["season"],cu),("NY, 7-day base",m1,c),("NY + half-hour moves",m2,c)):
            u=r2/se[cc]; cs=np.r_[0,np.cumsum(u)]; F=np.full((len(u)+1,len(WIN)),np.nan)
            for j,w in enumerate(WIN): F[w:,j]=(cs[w:]-cs[:-w])/w
            sc=np.r_[0,np.cumsum(np.r_[se[cc],se[cc][-1:]*0])]; ll=[]
            for h in (60,240,720,1440,4320):
                idx=np.arange(43200,cut-h,30 if h<=240 else 60); sa=(sc[idx+h]-sc[idx])/h; y2=(lp[idx+h]-lp[idx])**2; tr=idx+h<tr0; te=idx>=tr0; b=fit(F[idx[tr]],y2[tr]/(h*sa[tr]),h); lv=b[0]+np.log(F[idx])@b[1:]+np.log(h*sa); q=y2/np.exp(lv); ll.append(round(float(np.mean(.5*lv[te]+3*np.log1p(q[te]/3))),4))
            print(s,f"{nm:22s} fit on 2025, misfit on 2026 by horizon 1h 4h 12h 24h 72h (lower is better):",ll)
def build(s,cut_ts=1793491200):
    x=load(s); ts=x[:,0]; lp=np.r_[np.log(x[0,1]),np.log(x[:,4])]; r=np.diff(lp); r2=r*r; cut=int(np.searchsorted(ts,cut_ts)); _,se=season2(ts[:cut],r[:cut],1.0); c=cell(ts); u=r2/se[c]; cs=np.r_[0,np.cumsum(u)]; F=np.full((len(u)+1,len(WIN)),np.nan)
    for j,w in enumerate(WIN): F[w:,j]=(cs[w:]-cs[:-w])/w
    sc=np.r_[0,np.cumsum(se[c])]; B={}
    for h in H:
        idx=np.arange(43200,cut-h,30 if h<=240 else 60 if h<=1440 else 240); sa=(sc[idx+h]-sc[idx])/h; B[h]=(fit(F[idx],(lp[idx+h]-lp[idx])**2/(h*sa),h),0,0)
    pickle.dump({"season":se,"win":WIN,"H":H,"b":B},open(f"/home/user/audit/slow/vol2-{s}.pkl","wb")); print(s,{h:np.round(B[h][0],2).tolist() for h in H})
