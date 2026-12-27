"""which correction per airport is best: by hour, by blocks of hours, how long remembered.  Works on full hours; score = what both chances together gain on the market"""
from gbook import *
from g3f import fit3,L,soft
from multiprocessing import Pool
D0=pd.read_pickle("gv_ga.pkl"); D0=D0[(np.abs(D0.h-np.round(D0.h))<1e-3)&(D0.h<14)].copy(); D0["h"]=np.round(D0.h).astype(int); D0=D0.sort_values(["kind","si","di","h"]).reset_index(drop=True)
def fixit(block,half,n0,nv=8.):
    """running mean of the error of the finished days, by airport, kind and block of hours"""
    D=D0; b=np.floor((D.h.values+36)/block).astype(int); e=np.clip((D.y-D.mu).values,-6,6); z=np.minimum(((D.y-D.mu)/D.sd).values**2,16); T=pd.DataFrame(dict(k=(D.kind!="high").astype(int).values*100000+D.si.values*1000+b,di=D.di.values,e=e,z=z)); g=T.groupby(["k","di"])[["e","z"]].mean(); keys=g.index.get_level_values(0).values; days=g.index.get_level_values(1).values; q=.5**(1/half); n=100
    uk,ki=np.unique(keys,return_inverse=True); E_=np.full((len(uk),n),np.nan); Z_=E_.copy(); E_[ki,days]=g.e.values; Z_[ki,days]=g.z.values; S=np.zeros((len(uk),n+3)); W=S.copy(); V=S.copy(); s=w=v=0
    for d in range(n):
        f=np.isfinite(E_[:,d]); s=q*(s+np.where(f,np.nan_to_num(E_[:,d]),0)); w=q*(w+f); v=q*(v+np.where(f,np.nan_to_num(Z_[:,d]),0)); S[:,d+1],W[:,d+1],V[:,d+1]=s,w,v   # state after day d, at the start of day d+1
    k=np.searchsorted(uk,T.k.values); lag=np.where(D.h.values>=0,0,1); j=np.maximum(D.di.values-lag,0); s,w,v=S[k,j],W[k,j],V[k,j]; return s/(w+n0),np.sqrt((v+nv)/(w+nv))
I=meta[meta.st.notna()&meta.w.notna()]; I=I[np.isfinite(LO[I.index.values]).all(1)]; key=pd.Series(I.index.values,index=pd.MultiIndex.from_arrays([I.kind.astype(str),I.st.astype(str),I.date])); D0["ev"]=key[~key.index.duplicated()].reindex(pd.MultiIndex.from_arrays([D0.kind,D0.st,D0.d])).fillna(-1).values.astype(int); D0["w"]=meta.w.reindex(D0.ev).fillna(-1).values.astype(int); q0=mids(np.maximum(D0.ev.values,0),D0.tau.values.astype("int64")); qs=q0.sum(1); Q0=q0/np.maximum(qs,1e-9)[:,None]; good=(D0.ev.values>=0)&np.isfinite(Q0).all(1)&(qs>.8)&(qs<np.where(D0.kind=="high",1.3,1.8))&(D0.di.values>=24); hc=[-24,-12,0,8]
def run(a):
    nm,args=a; X=D0.copy()
    if args: X["sh"],X["fa"]=fixit(*args)
    elif nm=="none": X["sh"],X["fa"]=0.,1.
    out=[nm]; er=(X.y-X.mu-X.sh).abs()
    for kind in ("high","lowe"):
        for c in range(5):
            g=good&(X.kind==kind).values&(np.digitize(X.h.values,hc)==c); x=X[g]; pm=chances(x); w=x.w.values; Z=[L(pm),L(np.clip(Q0[g],1e-4,1))]; half=x.di.values%14<7; G=np.zeros(len(x))
            for te in (half,~half): cc=fit3([z[~te] for z in Z],w[~te]); G[te]=-np.log(np.maximum(soft([z[te] for z in Z],cc)[np.arange(te.sum()),w[te]],1e-4))
            base=-np.log(np.maximum(Q0[g][np.arange(len(x)),w],1e-4)); out.append((er[g].mean(),1000*(base-G).mean()))
    return out
V=[("none",None),("as now",()),("hour,20,4",(1,20,4)),("3h,20,4",(3,20,4)),("6h,20,4",(6,20,4)),("12h,20,4",(12,20,4)),("3h,40,4",(3,40,4)),("3h,40,8",(3,40,8)),("3h,99,6",(3,99,6)),("3h,20,2",(3,20,2)),("3h,20,8",(3,20,8)),("3h,12,4",(3,12,4))]
if __name__=="__main__":
    V[1]=("as now",None)
    with Pool(4) as p: R=p.map(run,V)
    print(f"{'':12s}"+"".join(f"{k[:4]} {a:>9s}    " for k in ("high","lowe") for a in ("-36..-24","-24..-12","-12..0","0..8","8..14")))
    for r in R: print(f"{r[0]:12s}"+"".join(f"{a:.3f} {b:+6.1f}     " for a,b in r[1:]))
