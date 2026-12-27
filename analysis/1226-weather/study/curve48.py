"""hourly forecast curves, corrected at every station by hour of the day, with the newest runs known at each moment; what the reports of the day say on top.
table: for every station, day and local hour h (-36..22): what is left of the day's highest / lowest, its true value, reports so far"""
from base import *
from runs import AVAIL, SHORT
import warnings; warnings.filterwarnings("ignore")
z=np.load("runs.npz"); A,rt,st=z["A"],z["t"],[str(s) for s in z["st"]]; NM=len(SHORT); T00=int(dt.datetime(2026,10,1,tzinfo=dt.timezone.utc).timestamp()); NT=24*89; HS=np.arange(-48,23)
def reports_routine():
    R=pd.read_pickle("reports.pkl"); us={}
    for s,g in R.groupby("st"): c=((g.t//60)%60).value_counts(normalize=True); us[s]=set(c[c>.05].index)
    R["routine"]=[(t=="METAR") or (t=="?" and (q//60)%60 in us[s]) for s,q,t in zip(R.st,R.t,R.typ)]; R=R[R.routine]; return {s:(g.t.values.astype("int64"),g.v.values/10.) for s,g in R.sort_values("t").groupby("st")}
G=reports_routine(); hours=T00+3600*np.arange(NT)
def hourly():
    """the report nearest to every full hour if within 10 minutes, else the line between its neighbours (as the bot does it: no later report than needed)"""
    O=np.full((len(st),NT),np.nan,"float32")
    for i,s in enumerate(st):
        if s not in G: continue
        t,v=G[s]; j=np.searchsorted(t,hours); l=np.clip(j-1,0,len(t)-1); r=np.clip(j,0,len(t)-1); lo=np.abs(hours-t[l]); hi=np.abs(t[r]-hours); x=np.where(lo<=hi,v[l],v[r]); far=np.minimum(lo,hi)>600; y=np.interp(hours,t,v); y[(np.minimum(lo,hi)>2400)|(lo>5400)|(hi>5400)]=np.nan; O[i]=np.where(far,y,x)
    return O
def bias(O,half=15.,n0=4.,l0=12):
    """B[run, model, station, 84]: what to add at every hour of a run, from the errors known when it started (runs l0 to l0+12 hours old, same hour of the day)"""
    E=np.full((NM,len(st),NT),np.nan,"float32")
    for i,r in enumerate(rt):
        j=(r-T00)//3600; k=np.arange(l0,l0+12); ok=(j+k<NT)&(j+k>=0); E[:,:,(j+k)[ok]]=O[None,:,(j+k)[ok]]-A[i][:,:,k[ok]]
    q=.5**(1/half); D=NT//24; x=E.reshape(NM,len(st),D,24); S=np.zeros(x.shape,"float32"); W=S.copy(); s=np.zeros((NM,len(st),24)); w=s.copy()
    for d in range(D):
        f=np.isfinite(x[:,:,d]); s=q*s+np.where(f,x[:,:,d],0); w=q*w+f; S[:,:,d]=s; W[:,:,d]=w
    b=S/(W+n0); out=np.zeros(A.shape,"float32")
    for i,r in enumerate(rt):
        j=int((r-T00)//3600)
        for k in range(84):
            h=(j+k)%24; d=(j-h)//24 if j>=h else -1       # last day whose hour h was over when the run started
            if d>=0: out[i,:,:,k]=b[:,:,min(d,D-1),h]
    return out,E
def newest(tau,m,need0,need1):
    """index of the newest run of model m readable at tau that reaches the hour need1"""
    i=np.searchsorted(rt,tau-AVAIL[m]*3600,side="right")-1
    while i>=0 and tau-rt[i]<60*3600:
        if (need1-rt[i])//3600<84 and np.isfinite(A[i,m]).any(): return i
        i-=1
    return -1
def table(C,days,hs=HS,delay=480):
    """rows and the day's curves: X[row, model, 25] = corrected value at the day's full hours (NaN where a run does not reach); P[row, model, 2] = the last report less the model at that moment, and the mean of the same over the last three hours"""
    rows=[]; X=[]; P=[]
    for si,s in enumerate(st):
        if s not in G: continue
        ot,ov=G[s]
        for d in days:
            a,b=local_day(s,d); io=(ot>=a)&(ot<b); tt,vv=ot[io],ov[io]
            if len(tt)<16: continue
            j0=-(-(a-T00)//3600); n=(b-1-T00)//3600-j0+1
            for h in hs:
                tau=a+int(h)*3600; x=np.full((NM,25),np.nan,"float32"); p=np.full((NM,2),np.nan,"float32"); L=np.searchsorted(ot,tau-delay,side="right"); q=np.arange(max(L-12,0),L); q=q[ot[q]>tau-delay-3*3600]; tl=ot[L-1] if L else 0; fresh=tau-tl<2.2*3600
                for m in range(NM):
                    i=newest(tau,m,a,b-1)
                    if i<0: continue
                    jr=(rt[i]-T00)//3600; k=j0-jr+np.arange(min(n,25)); g=(k>=0)&(k<84); x[m,:len(k)][g]=C[i,m,si,k[g]]
                    if fresh and len(q):
                        u=(ot[q]-rt[i])/3600.; f=np.clip(np.floor(u).astype(int),0,82); e=np.where((u>=0)&(u<83),ov[q]-(C[i,m,si,f]*(1-u+f)+C[i,m,si,f+1]*(u-f)),np.nan); p[m]=e[-1],np.nanmean(e) if np.isfinite(e).any() else np.nan
                so=tt<=tau-delay; r=vv[~so]; rows.append((si,d,h,tau,a,j0,vv.max(),vv.min(),vv[so].max() if so.any() else np.nan,vv[so].min() if so.any() else np.nan,r.max() if len(r) else np.nan,r.min() if len(r) else np.nan,tl,ov[L-1] if L else np.nan)); X.append(x); P.append(p)
    return pd.DataFrame(rows,columns="si d h tau a j0 mx mn M m rx rn tl vl".split()),np.array(X),np.array(P)
if __name__=="__main__":
    t=time.time(); O=hourly(); B,E=bias(O); C=A+B; print("reports at full hours",round(float(np.isfinite(O).mean()),2),round(time.time()-t),"s"); np.savez_compressed("curves48.npz",C=C,O=O)
    d0=dt.datetime.fromtimestamp(rt.min(),dt.timezone.utc).date()+dt.timedelta(days=2); days=[d for d in (dt.date(2026,10,1)+dt.timedelta(days=i) for i in range(88)) if d>=max(d0,dt.date(2026,10,3))]; R,X,P=table(C,days); print(len(R),X.shape,round(time.time()-t),"s"); R.to_pickle("ctab48.pkl"); np.savez("ctab48.npz",X=X,P=P)
    # mean error by model with and without the correction, runs 12-24 h old
    g=hours>=rt.min()+5*86400
    for m,n in enumerate(SHORT):
        e=[];c=[]
        for i,r in enumerate(rt):
            j=(r-T00)//3600; k=np.arange(12,24); ok=(j+k<NT); y=O[:,(j+k)[ok]]
            if r<rt.min()+4*86400: continue
            e.append(np.abs(y-A[i,m][:,k[ok]]).ravel()); c.append(np.abs(y-C[i,m][:,k[ok]]).ravel())
        if e: print(f"{n:7s} mean error at 12-24 h: raw {np.nanmean(np.concatenate(e)):.2f}, corrected {np.nanmean(np.concatenate(c)):.2f}")
