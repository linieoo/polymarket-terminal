from base import *
import pickle
from scipy.stats import t as tdist
from scipy.optimize import minimize
sys.path.insert(0,"."); from cmpm import probs, E, meta
L=pickle.load(open("live.pkl","rb")); D=pd.read_pickle("fcday.pkl"); O=pd.read_pickle("obsday.pkl"); Q=np.load("quotes.npz"); QB,QA,H=Q["QB"],Q["QA"],list(Q["H"])
use=(1,2,3,4,5)
# station bias per model from the archive (days before 17 December), as an average with a half-life of 15 days
bias={}
for k in ("mx","mn"):
    for m in use:
        for l in (0,1):
            e=(D[k]-D[f"{k}_{m}_{l}"]); 
            for s,g in e.groupby(D.st):
                g=g.dropna(); w=.5**(np.arange(len(g))[::-1]/15); bias[k,m,l,s]=float((g*w).sum()/(w.sum()+2))
def fresh(st,date,k,tau):
    if ("mx",1,0,st) not in bias: return None
    a,b=local_day(st,date); out=[]
    for m in use:
        x=L.get((st,m))
        if not x: return None
        i=np.searchsorted([q[0] for q in x],tau,side="right")-1
        if i<0: return None
        ts,u0,h=x[i]; j=((a-u0)//3600,(b-u0)//3600); 
        if j[1]>len(h) : return None
        z=h[max(0,j[0]):j[1]]; 
        if j[0]<0 or np.isnan(z).any(): return None
        l=1 if (a+14*3600-tau)>18*3600 else 0; out.append(float(z.max() if k=="mx" else z.min())+.5*(bias[k,m,0,st]+bias[k,m,1,st]))
    return np.array(out)
W0={"mx":np.array([.18,.24,.48,.08,.02]),"mn":np.array([.13,.25,.42,.17,.03])}
def score(kind,k,h,sd):
    ev=[i for i in meta.index if meta.kind[i]==kind and meta.w[i]>=0 and meta.date[i]>=dt.date(2026,12,18) and np.isfinite(QB[i,:,H.index(h)]).all() and isinstance(meta.st[i],str)]
    mu=[];sg=[];e=[]
    for i in ev:
        f=fresh(meta.st[i],meta.date[i],k,meta.t0[i]+h*3600)
        if f is None: continue
        mu.append(f@W0[k]); sg.append(np.hypot(sd,.6*f.std())); e.append(i)
    e=np.array(e); pm=probs(np.array(mu),np.array(sg),e); mid=(QB[e,:,H.index(h)]+QA[e,:,H.index(h)])/2; q=np.clip(mid/mid.sum(1,keepdims=True),1e-4,1); w=meta.w[e].astype(int).values; return e,pm,q,w,np.array(mu),mid.sum(1)
if __name__=="__main__":
    for kind,k in (("high","mx"),("lowe","mn")):
        for h in (-30,-24,-18,-12,-6,0,3,6):
            best=None
            for sd in (.7,.85,1.0,1.15):
                e,pm,q,w,mu,s=score(kind,k,h,sd); r=np.arange(len(e)); ls=-np.log(pm[r,w]).mean()
                if best is None or ls<best[0]: best=(ls,sd,e,pm,q,w,s)
            ls,sd,e,pm,q,w,s=best; r=np.arange(len(e)); 
            def nl(x):
                a=x[0]*np.log(pm)+x[1]*np.log(q); a-=a.max(1,keepdims=True); return -(a[r,w]-np.log(np.exp(a).sum(1))).mean()
            f=minimize(nl,[.3,.7],method="Nelder-Mead"); one=nl([0,1]); g=minimize(lambda x:nl([0,x[0]]),[1.],method="Nelder-Mead")
            print(kind,"hour",h,"n",len(e),"best sd",sd,"model %.3f market %.3f, market sharpened %.3f (power %.2f), mix %.3f (model %.2f market %.2f)"%(ls,one,g.fun,g.x[0],f.fun,*f.x), "| chi2 of the model %.1f"%(2*len(e)*(g.fun-f.fun)))
