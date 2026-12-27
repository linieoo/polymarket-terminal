"""Google's hourly runs as corrected curves, and for every airport, day and local hour what the newest run says of the day.  gcurve.py RUNS.npz OUT [minutes past the hour]
writes OUT.pkl (rows as in ctab.pkl, plus age and reach of the run) and OUT.npz: X[row, statistic, 25] corrected values at the day's full hours, P[row, 2] last report less the run, now and mean of three hours"""
from curve import *
import gruns
DELAY=lambda t:np.where(t%21600==0,7.75,7.17)*3600
def errors(T,t,O):
    """E[airport, hour since T00]: report less forecast, from hours 12 to 23 of the runs of 0 and 12 UTC"""
    E=np.full((len(st),NT),np.nan,"float32")
    for i in np.where(t%43200==0)[0]:
        j=(t[i]-T00)//3600+np.arange(12,24); ok=(j>=0)&(j<NT); E[:,j[ok]]=O[:,j[ok]]-T[i,0][:,np.arange(12,24)[ok]]
    return E
def fixes(E,t,half=15.,n0=4.):
    """B[run, airport, hour of the day]: what to add, from the errors known when the run started"""
    q=.5**(1/half); D=NT//24; x=E.reshape(len(st),D,24); s=np.zeros((len(st),24)); w=s.copy(); b=np.zeros((D+1,len(st),24),"float32")
    for d in range(D):
        f=np.isfinite(x[:,d]); s=q*s+np.where(f,x[:,d],0); w=q*w+f; b[d+1]=s/(w+n0)
    j=((t-T00)//3600)[:,None]; h=np.arange(24)[None]; d=np.clip((j-1-h)//24+1,0,D); return b[d,:,h].transpose(0,2,1)      # last day whose hour h was over when the run started
def table(T,t,B,days,hs,off=0,delay=480,late=0):
    """off: seconds past the full local hour at which we look; late: seconds that every run comes later than Google says"""
    rows=[]; X=[]; P=[]; av=t+DELAY(t)+late; main=np.where(t%21600==0)[0]; assert (np.diff(av)>0).all(); hod=np.arange(24)
    for si,s in enumerate(st):
        if s not in G or not np.isfinite(T[:,0,si]).any(): continue
        ot,ov=G[s]
        for d in days:
            a,b=local_day(s,d); io=(ot>=a)&(ot<b); tt,vv=ot[io],ov[io]
            if len(tt)<16: continue
            j0=-(-(a-T00)//3600); n=min((b-1-T00)//3600-j0+1,25)
            for h in hs:
                tau=a+int(h)*3600+off; i=np.searchsorted(av,tau,side="right")-1; last=b-1
                if i<0: continue
                if (last-t[i])//3600>(83 if t[i]%21600==0 else 48):
                    k=np.searchsorted(av[main],tau,side="right")-1
                    if k<0 or (last-t[main[k]])//3600>83: continue
                    i=main[k]
                jr=(t[i]-T00)//3600; k=j0-jr+np.arange(n); g=(k>=0)&(k<84); x=np.full((T.shape[1],25),np.nan,"float32"); fx=B[i,si][(j0+np.arange(n))%24]; x[:,:n][:,g]=T[i][:,si][:,k[g]]+fx[g]
                L=np.searchsorted(ot,tau-delay,side="right"); q=np.arange(max(L-12,0),L); q=q[ot[q]>tau-delay-3*3600]; tl=ot[L-1] if L else 0; p=[np.nan,np.nan]
                if tau-tl<2.2*3600 and len(q):
                    u=(ot[q]-t[i])/3600.; f=np.clip(np.floor(u).astype(int),0,82); c=T[i,0,si]; e=np.where((u>=1)&(u<83),ov[q]-(c[f]*(1-u+f)+c[f+1]*(u-f))-B[i,si][((ot[q]-T00)//3600)%24],np.nan)
                    if np.isfinite(e).any(): p=[e[np.isfinite(e)][-1],np.nanmean(e)]
                so=tt<=tau-delay; r=vv[~so]; rows.append((si,d,h,tau,a,j0,vv.max(),vv.min(),vv[so].max() if so.any() else np.nan,vv[so].min() if so.any() else np.nan,r.max() if len(r) else np.nan,r.min() if len(r) else np.nan,tl,ov[L-1] if L else np.nan,t[i],(tau-t[i])/3600)); X.append(x); P.append(p)
    return pd.DataFrame(rows,columns="si d h tau a j0 mx mn M m rx rn tl vl run age".split()),np.array(X),np.array(P,"float32")
def days_of(t): return [d for d in (dt.date(2026,10,23)+dt.timedelta(days=i) for i in range(70)) if dt.datetime(d.year,d.month,d.day,tzinfo=dt.timezone.utc).timestamp()>t.min()+20*3600]
if __name__=="__main__":
    t0=time.time(); T,t,stats,_=gruns.load(sys.argv[1]); O=hourly(); E=errors(T,t,O); B=fixes(E,t); out=sys.argv[2]; off=60*int(sys.argv[3]) if len(sys.argv)>3 else 0
    C=T[:,0]+B[np.arange(len(t))[:,None,None],np.arange(len(st))[None,:,None],((t[:,None]-T00)//3600+np.arange(84)[None])[:,None,:]%24]; lead=np.arange(84); j=(t[:,None]-T00)//3600+lead; Y=np.where(j<NT,O[:,np.minimum(j,NT-1)],np.nan).transpose(1,0,2); m=(t%21600==0)&(t>t.min()+6*86400)
    for l0,l1 in ((1,6),(6,12),(12,24),(24,48),(48,84)): k=slice(l0,l1); print(f"hours {l0:2d}-{l1:2d} of the main runs: mean error raw {np.nanmean(np.abs(T[m][:,0][...,k]-Y[m][...,k])):.2f}, corrected {np.nanmean(np.abs(C[m][...,k]-Y[m][...,k])):.2f}")
    R,X,P=table(T,t,B,days_of(t),HS,off); print(len(R),X.shape,"| mean age of the run",round(R.age.mean(),1),"h |",round(time.time()-t0),"s"); R.to_pickle(out+".pkl"); np.savez(out+".npz",X=X,P=P)
