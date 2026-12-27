"""our view when airports have a thermometer: the next official report is guessed from the newest readings, every likely value of it is played through and the chances are averaged.
THERM=folder python3 gviewt.py OUT.pkl [longest lead, minutes] -> chances for the rows of ge_480.pkl (nan where there is no thermometer)"""
import sys; ARGT=sys.argv; sys.argv=["x","wn3.npz","x","alone"]
from nextrep import *
from multiprocessing import Pool
from scipy.stats import t as tdist
LEADMAX=int(ARGT[2])*60 if len(ARGT)>2 else 1800; PUB=480; PRE=os.environ.get('PRE','ge')
src=open("gview.py").read(); a=src.index("def one_day("); b=src.index("def sds("); code=src[a:b].replace("def one_day(models,si,d,taus,delay=480):","def one_day(models,si,d,taus,seen,G):").replace("seen=taus-delay; ","").replace("(ot<=taus[-1])","(ot<=max(taus[-1],seen[-1]))").replace("tm[None]>taus[:,None]-delay","tm[None]>seen[:,None]"); assert "delay" not in code,code
exec(code,gv.__dict__); one=gv.one_day
class Guess:
    """the next report from everything known: the last reports, Google's hourly curve, the thermometer (lines fitted on all other days)"""
    def __init__(self,R,X,day):
        self.f={}; far=np.abs(R["T"].values-day)>86400*1.6; y=(R.v-R.p1).values; L=R.lead.values; us_=R.us.values
        for us in (0,1):
            for lo,hi in EDGES:
                q=far&(us_==us)&(L>=lo-3)&(L<hi+3)
                if q.sum()<300: continue
                x=X[q]; w=np.linalg.solve(x.T@x+.5*np.eye(x.shape[1]),x.T@y[q]); e=y[q]-x@w; self.f[us,lo]=(w,max(np.abs(np.clip(e,-3,3)).mean()*1.2533,.1))
    def __call__(self,us,R):
        mu=np.full(len(R),np.nan); sd=mu.copy(); x=X_of(R); L=R.lead.values
        for lo,hi in EDGES:
            if (us,lo) not in self.f: continue
            w,s=self.f[us,lo]; g=(L>=lo)&(L<hi); mu[g]=R.p1.values[g]+x[g]@w; sd[g]=s
        return mu,sd
EDGES=[(-9,-2),(-2,2),(2,6),(6,10),(10,14),(14,19),(19,25),(25,32),(32,45),(45,75)]
def spread(us,mu,sd):
    """the likely values of the report in degrees C and their chances"""
    m=mu*1.8+32 if us else mu; s=sd*1.8 if us else sd; g0=1/np.sqrt(12); s=np.sqrt(np.maximum(s**2-g0**2,.15**2)); k=np.floor(m+.5)[:,None]+np.arange(-3,4)[None]; p=tdist.cdf((k+.5-m[:,None])/s[:,None],5)-tdist.cdf((k-.5-m[:,None])/s[:,None],5); p=np.where(p<.01,0,p); p/=p.sum(1,keepdims=True); return ((k-32)/1.8 if us else k),p
def work(a):
    s,days=a; si=st.index(s); t,v=G[s]; h=H[s]; us=int(s[0]=="K"); out=[]
    for d in days:
        di=(d-dt.date(2026,10,1)).days; o=next((x for lo,hi,x in FITS if lo<=di<hi),None); a0,_=local_day(s,d); hs=np.arange(0,22.999,5/60); taus=(a0+np.round(hs*3600)).astype("int64")
        n=np.searchsorted(t,taus-PUB,side="right"); ok=(n<len(t))&(n>0); n=np.minimum(n,len(t)-1); T=t[n]; lead=(T-taus)/60.; ok&=(lead<=LEADMAX/60)&(lead>=-PUB/60); K=known(gv.MS[-1],h,s,taus,np.maximum(n,8)); ok&=(n>=8)&usable(K)
        if not ok.any(): continue
        G1=Guess(ROWS,XR,a0+43200); mu,sd=G1(us,K); ok&=np.isfinite(mu)
        if not ok.any(): continue
        val,p=spread(us,np.where(ok,mu,0),np.where(ok,sd,1)); jobs={}
        for i in np.where(ok)[0]:
            for j in range(7):
                if p[i,j]>0: jobs.setdefault((n[i],round(float(val[i,j]),3)),[]).append((i,p[i,j]))
        for (k,x),L in jobs.items():
            ii=np.array([q[0] for q in L]); pp=np.array([q[1] for q in L]); v2=v.copy(); v2[k]=x; q=one(gv.MS,si,d,taus[ii],np.full(len(ii),t[k]),{s:(t,v2)})
            if q is None: continue
            r=gv.views(o,q,si,hs[ii],gv.SP,gv.MS[-1].t,["google"],"alone")
            for kind in ("high","lowe"): m,z=r[kind]; out.append(pd.DataFrame(dict(si=si,di=di,kind=kind,q=np.round(hs[ii]*12).astype(int),mu=m,sd=z,M=q["M"] if kind=="high" else q["m"],p=pp)))
    return pd.concat(out) if out else None
if __name__=="__main__":
    t0=time.time(); H=load(); H={s:h for s,h in H.items() if s in G and s in st}; gv.MODE="alone"; gv.MS,gv.SP=gv.make("wn3.npz","alone"); ROWS=table(gv.MS[-1],H,(-6,-4,-2,0,2,4,6,8,10,12,14,17,20,23,26,30,35,40,45,50,55,60)); XR=X_of(ROWS); print("stations",list(H),"training rows",len(ROWS)); FITS,_=pd.read_pickle(PRE+"_-600_fit.pkl"); from gearly import rows, chances; D,P0=rows(PRE+"_480.pkl"); D6=pd.read_pickle(PRE+"_-600.pkl"); days=sorted(D.d.unique())
    with Pool(4) as p: Z=pd.concat([x for x in p.map(work,[(s,days) for s in H]) if x is not None],ignore_index=True)
    D6["q"]=np.round(D6.h*12).astype(int); fx=D6.drop_duplicates(["si","di","kind","q"])[["si","di","kind","q","sh","fa"]]; key=D[["si","di","kind","q","ev"]].copy(); key["row"]=np.arange(len(D)); Z=Z.merge(fx,on=["si","di","kind","q"]).merge(key,on=["si","di","kind","q"]); Z=Z[np.isfinite(Z.mu)&Z.sh.notna()&Z.fa.notna()]; C=chances(Z.reset_index(drop=True)); P=np.zeros(P0.shape); W=np.zeros(len(D)); np.add.at(P,Z.row.values,C*Z.p.values[:,None]); np.add.at(W,Z.row.values,Z.p.values); g=W>.95; P[~g]=np.nan; P[g]/=W[g][:,None]; pd.to_pickle(P.astype("float32"),ARGT[1]); print("rows with a thermometer's view",int(g.sum()),"of",len(D),round(time.time()-t0),"s")
