"""our view when airports have a thermometer: the next official report is guessed from the newest readings, every likely value of it is played through and the chances are averaged.
THERM=folder python3 gviewt.py OUT.pkl [longest lead, minutes] -> chances for the rows of ge_480.pkl (nan where there is no thermometer)"""
import sys; ARGT=sys.argv; sys.argv=["x","wn3.npz","x","alone"]
import therm; from therm import *
import gview as gv
from multiprocessing import Pool
from scipy.stats import t as tdist
LEADMAX=int(ARGT[2])*60 if len(ARGT)>2 else 1800; PUB=480; PRE=os.environ.get('PRE','ge')
src=open("gview.py").read(); a=src.index("def one_day("); b=src.index("def sds("); code=src[a:b].replace("def one_day(models,si,d,taus,delay=480):","def one_day(models,si,d,taus,seen,G):").replace("seen=taus-delay; ","").replace("(ot<=taus[-1])","(ot<=max(taus[-1],seen[-1]))").replace("tm[None]>taus[:,None]-delay","tm[None]>seen[:,None]"); assert "delay" not in code,code
exec(code,gv.__dict__); one=gv.one_day
def guess_rows(H,leads=range(-6,LEADMAX//60+1,2)):
    """training table: for every past report and lead the readings known then"""
    out=[]
    for s,h in H.items():
        if s not in G: continue
        t,v=G[s]; k=np.where((t>h[0][0]+7200)&(t<=h[0][-1]))[0]; k=k[k>0]; T=t[k]
        for L in leads:
            x0,age,m5,m15,m30=at(h,T-60*L,[(0,300),(300,900),(900,1800)]); out.append(np.stack([np.full(len(k),s[0]=="K"),np.full(len(k),float(L)),T,v[k],v[k-1],x0,age,m5,m15,m30],1))
    R=np.concatenate(out); return R[np.isfinite(R).all(1)&(R[:,6]<3000)]
def feats(prev,x0,m5,m15,m30,lead,age):
    """what the change since the last report could follow; the trend counts for the time that is left"""
    a=(lead*60+age)/1800.; return np.stack([np.ones(len(x0)),x0-prev,m5-prev,(m5-m15),(m15-m30),(m5-m15)*a,(m15-m30)*a,a],1)
class Guess:
    def __init__(self,R,day):
        """from the reports of all other days"""
        self.f={}
        for us in (0,1):
            r=R[(R[:,0]==us)&(np.abs(R[:,2]-day)>86400*1.6)]
            for c in range(-6,LEADMAX//60+1,4):
                q=r[(r[:,1]>=c)&(r[:,1]<c+4)]
                if len(q)<150: continue
                X=feats(q[:,4],q[:,5],q[:,7],q[:,8],q[:,9],q[:,1],q[:,6]); y=q[:,3]-q[:,4]; w=np.linalg.solve(X.T@X+.5*np.eye(X.shape[1]),X.T@y); e=y-X@w; self.f[us,c]=(w,max(np.abs(np.clip(e,-3,3)).mean()*1.2533,.1))
    def __call__(self,us,prev,x0,age,m5,m15,m30,lead):
        mu=np.full(len(x0),np.nan); sd=mu.copy(); c=((lead+6)//4*4-6).astype(int)
        for k in np.unique(c):
            if (us,k) not in self.f: continue
            w,s=self.f[us,k]; g=c==k; mu[g]=prev[g]+feats(prev[g],x0[g],m5[g],m15[g],m30[g],lead[g],age[g])@w; sd[g]=s
        return mu,sd
def spread(us,mu,sd):
    """the likely values of the report in degrees C and their chances"""
    m=mu*1.8+32 if us else mu; s=sd*1.8 if us else sd; g0=1/np.sqrt(12); s=np.sqrt(np.maximum(s**2-g0**2,.15**2)); k=np.floor(m+.5)[:,None]+np.arange(-3,4)[None]; p=tdist.cdf((k+.5-m[:,None])/s[:,None],5)-tdist.cdf((k-.5-m[:,None])/s[:,None],5); p=np.where(p<.01,0,p); p/=p.sum(1,keepdims=True); return ((k-32)/1.8 if us else k),p
def work(a):
    s,days=a; si=st.index(s); t,v=G[s]; h=H[s]; us=int(s[0]=="K"); out=[]
    for d in days:
        di=(d-dt.date(2026,10,1)).days; o=next((x for lo,hi,x in FITS if lo<=di<hi),None); a0,_=local_day(s,d); hs=np.arange(0,22.999,5/60); taus=(a0+np.round(hs*3600)).astype("int64")
        n=np.searchsorted(t,taus-PUB,side="right"); ok=(n<len(t))&(n>0); n=np.minimum(n,len(t)-1); T=t[n]; lead=(T-taus)/60.; ok&=(lead<=LEADMAX/60)&(lead>=-PUB/60); x0,age,m5,m15,m30=at(h,taus,[(0,300),(300,900),(900,1800)]); ok&=np.isfinite(x0)&np.isfinite(m5)&np.isfinite(m15)&np.isfinite(m30)&(age<3000)
        if not ok.any(): continue
        G1=Guess(ROWS,a0+43200); mu,sd=G1(us,v[np.maximum(n-1,0)],x0,age,m5,m15,m30,np.clip(lead,-6,None)); ok&=np.isfinite(mu)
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
    t0=time.time(); H=load(); H={s:h for s,h in H.items() if s in G and s in st}; ROWS=guess_rows(H); print("stations",list(H),"training rows",len(ROWS)); gv.MODE="alone"; gv.MS,gv.SP=gv.make("wn3.npz","alone"); FITS,_=pd.read_pickle(PRE+"_-600_fit.pkl"); from gearly import rows, chances; D,P0=rows(PRE+"_480.pkl"); D6=pd.read_pickle(PRE+"_-600.pkl"); days=sorted(D.d.unique())
    with Pool(4) as p: Z=pd.concat([x for x in p.map(work,[(s,days) for s in H]) if x is not None],ignore_index=True)
    D6["q"]=np.round(D6.h*12).astype(int); fx=D6.drop_duplicates(["si","di","kind","q"])[["si","di","kind","q","sh","fa"]]; key=D[["si","di","kind","q","ev"]].copy(); key["row"]=np.arange(len(D)); Z=Z.merge(fx,on=["si","di","kind","q"]).merge(key,on=["si","di","kind","q"]); Z=Z[np.isfinite(Z.mu)&Z.sh.notna()&Z.fa.notna()]; C=chances(Z.reset_index(drop=True)); P=np.zeros(P0.shape); W=np.zeros(len(D)); np.add.at(P,Z.row.values,C*Z.p.values[:,None]); np.add.at(W,Z.row.values,Z.p.values); g=W>.95; P[~g]=np.nan; P[g]/=W[g][:,None]; pd.to_pickle(P.astype("float32"),ARGT[1]); print("rows with a thermometer's view",int(g.sum()),"of",len(D),round(time.time()-t0),"s")
