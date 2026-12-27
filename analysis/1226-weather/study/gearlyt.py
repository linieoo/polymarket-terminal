"""what the real thermometers earn on the recorded offers, next to reports known early without any error: same airports, same minutes.  THERM=folder python3 gearlyt.py PT.pkl"""
from gearly import *
import sys
A=sys.argv if len(sys.argv)>1 else ["x","therm/pt.pkl"]
def compare(files,hours=(("high",8,20),("lowe",0,10)),edges=(.04,.06,.08,.12)):
    D0,P0=rows("ge_480.pkl"); tau=D0.tau.values.astype("int64"); b,a,has=sim2.quotes(D0.ev.values,tau); b1,a1,_=sim2.quotes(D0.ev.values,tau+60); mid=(b+a)/2; s=mid.sum(1); Q=(mid/np.maximum(s,1e-9)[:,None]); good=has.all(1)&(s>.8)&(s<np.where(D0.kind=="high",1.3,1.8))&(D0.d.values>=dt.date(2026,12,18))&(D0.d.values<=dt.date(2026,12,26))&np.isfinite(P0).all(1); key=D0.ev.values.astype("int64")*1000+D0.q.values; w=D0.w.values; r=np.arange(len(w)); base=-np.log(np.maximum(Q[r,w],1e-4)); V={}
    for nm,f in files.items():
        if f.endswith("pt.pkl"): PE=pd.read_pickle(f)
        else: D,P=rows(f); k=pd.Series(np.arange(len(D)),index=D.ev.values.astype("int64")*1000+D.q.values).reindex(key).values; ok=np.isfinite(k); PE=np.full(P0.shape,np.nan,"float32"); PE[ok]=P[k[ok].astype(int)]
        V[nm]=PE
    th=next(v for k,v in V.items() if k.startswith("thermo")); st_=np.isin(D0.st.values,np.unique(D0.st.values[np.isfinite(th).all(1)])); some=np.isfinite(th).all(1)
    print("airports",sorted(set(D0.st.values[st_])),"rows with a thermometer",int((some&good).sum()),"of",int((st_&good).sum())); out={}
    # weights: from all airports as if they had the readings early (10 and 5 minutes, half each), always from other days; the few airports with a thermometer are too few to learn them from
    LE=[]
    for f in ("ge_-600.pkl","ge_-300.pkl"):
        D,P=rows(f); k=pd.Series(np.arange(len(D)),index=D.ev.values.astype("int64")*1000+D.q.values).reindex(key).values; ok=np.isfinite(k); PE=np.full(P0.shape,np.nan,"float32"); PE[ok]=P[k[ok].astype(int)]; LE.append(PE)
    q2=(D0.q.values%2==0)[:,None]; LEARN=np.where(q2,LE[0],LE[1]); lok=good&np.isfinite(LEARN).all(1); LQ=L(np.clip(Q,1e-4,1)); L0=L(P0); WW={}; c=np.digitize(D0.h.values,HC[1:-1]); di=D0.di.values
    for kind in ("high","lowe"):
        for k in range(len(HC)-1):
            g=np.where((D0.kind.values==kind)&(c==k)&lok)[0]
            for d in np.unique(di[g]):
                tr=g[di[g]!=d]; tr=tr[::max(len(tr)//8000,1)]
                if len(tr)>800: WW[kind,k,d]=fit3([L(LEARN[tr]),LQ[tr],L0[tr]],w[tr])
    print("weights (early view, market, public view):",{f"{kd} {HC[k]}-{HC[k+1]}h":np.mean([v for (a,b,d),v in WW.items() if a==kd and b==k],0).round(2).tolist() for kd in ("high","lowe") for k in range(len(HC)-1)})
    def apply(PE,sel):
        F=np.full(PE.shape,np.nan)
        for (kind,k,d),x in WW.items():
            g=np.where((D0.kind.values==kind)&(c==k)&(di==d)&sel)[0]
            if len(g): F[g]=soft([L(PE[g]),LQ[g],L0[g]],x)
        return F
    for nm,PE in V.items():
        PE=np.where(np.isfinite(PE),PE,P0); sel=good&st_
        F=apply(PE,sel); f=np.isfinite(F).all(1); g=1000*(base+np.log(np.maximum(F[r,w],1e-4))); print("==",nm)
        for kind,h0,h1 in hours:
            z=f&(D0.kind.values==kind)&(D0.h.values>=h0)&(D0.h.values<h1); q=pd.Series(g[z]).groupby(D0.di.values[z]).mean(); print(f"   {kind} {h0}-{h1}h: gain over the market {q.mean():+.0f} thousandths (t {q.mean()/q.std()*len(q)**.5:+.1f})")
            for e in edges: T=money(D0,F,b1,a1,e,z); line(T,f"{kind} from {100*e:.0f}c",9); out[nm,kind,e]=T
    return out
if __name__=="__main__":
    out=compare({"as everybody has them":"ge_480.pkl","thermometers":A[1],"5 min early, no error":"ge_-300.pkl","10 min early, no error":"ge_-600.pkl"}); pd.to_pickle(out,A[1].replace("pt.pkl","bets.pkl"))
