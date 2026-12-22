"""How kind is each test? The same night, the same markets, four ways to buy: what a taker bought (first) | after a taker SOLD that side, at his price + the usual spread (against) | the same moments at the ask that was really there | every live offer.
Worth of a share: middle of the book 5 min later, and at the end the result (or the middle), the coin's direction taken out.  entrycheck.py tonight-*.json.gz [short-*.json.gz]"""
import sys, numpy as np, pandas as pd, collections, tape, tapeadj, endval, compare as cp, warnings; warnings.filterwarnings("ignore")
from tape import kind, fee, deltas, end_of
tape.vols(); M={k:v for k,v in tape.load().items() if kind(k)[1] not in("5m","15m")}; MK,SEC=cp.load(sys.argv[1:]); W=endval.results(sys.argv[1:]); E,n=endval.ends(M,"result",W); print(n)
def spread():
    R=collections.defaultdict(list)
    for k,A in M.items():
        s=A[:,5]-A[:,3]; ok=np.isfinite(s)&(A[:,2]>.15)&(A[:,2]<.95); R[kind(k)].extend(s[ok])
    return {k:(np.median(v),np.mean(v)) for k,v in R.items() if len(v)>50}
SP=spread(); print("usual spread, middle value and mean, cents:",{f"{a} {b}":(round(100*x,1),round(100*y,1)) for (a,b),(x,y) in sorted(SP.items())})
def worth(k,N,t0,y):
    A=M[k]; t,S=A[:,0],A[:,1]; dl=D_[k]; i=np.searchsorted(t,t0,side="right")-1; h=H_[k]; sg=1 if y else -1; j=np.searchsorted(t,t0+300); o=[]
    if j<len(t) and t[j]-t0<330:
        w=slice(max(j-2,0),j+3); md=(A[w,3]+A[w,5])/2; md=md[np.isfinite(md)]; o.append(((md.mean() if y else 1-md.mean())-sg*(h[j]-h[i])) if len(md) else np.nan)
    else: o.append(np.nan)
    e=E.get(k,A[-1,2]); o.append((e if y else 1-e)-sg*(h[-1]-h[i])); return o
D_={k:deltas(A[:,0],A[:,1],A[:,2],k) for k,A in M.items()}; H_={k:np.r_[0,np.cumsum(D_[k][:-1]*np.diff(np.log(A[:,1])))] for k,A in M.items()}
def pick(L,gap=300.):
    last={}; out=[]
    for r in sorted(L,key=lambda r:r[1]):
        if r[1]>=last.get((r[0],r[2]),-1e12)+gap: last[r[0],r[2]]=r[1]; out.append(r)
    return out
def show(nm,L):
    if len(L)<5: return print(f"  {nm:34s} {len(L)}")
    R=[]
    for k,t0,y,q,fe in L:
        a,b=worth(k,None,t0,y); R.append((end_of(k),a-q-fe,b-q-fe))
    R=pd.DataFrame(R,columns=["T","m5","end"]); f=lambda c:(lambda x,g:f"{100*x.mean():+5.1f}c ± {100*np.sqrt(((g['sum']-g['size']*x.mean())**2).sum())/len(x):.1f}")(R[c].dropna(),R.dropna(subset=[c]).groupby("T")[c].agg(["sum","size"])); print(f"  {nm:34s} {len(L):4d} buys | after 5 min {f('m5')} | at the end {f('end')}",flush=True)
LIM=cp.LIM
for nm,lam,m in (("v17: 4c, our price",0.,.04),("v28: 2c, our price",0.,.02),("v19: 3c, half of the usual gap out",.5,.03),("v22: 2c, half",.5,.02),("v25: 2c, all of it",1.,.02)):
    N=tapeadj.adjust(M,lam) if lam else M; A=cp.table(MK,SEC,N if False else M,lam); A=A[~A.kind.isin(["5m","15m"])]; F=[]; G=[]; Q=[]; O=[]; dif=[]; a0,b0=A.ts.min(),A.ts.max()
    for r in A.itertuples():
        lo,hi=LIM[r.kind]
        if not lo<=r.left<=hi: continue
        fr=fee(r.coin,r.kind)
        if r.f-r.q-r.fee>=m and .15<=r.q<=.95: F.append((r.slug,r.ts,bool(r.yes),r.q,r.fee))
        y=not r.yes; p=1-r.q+SP.get((r.coin,r.kind),(.02,.03))[0]; fv=1-r.f; fe=fr*p*(1-p)
        if fv-p-fe>=m and .15<=p<=.95:
            G.append((r.slug,r.ts,y,p,fe)); B=M[r.slug]; j=np.searchsorted(B[:,0],r.ts,side="right")-1; ask=B[j,5] if y else 1-B[j,3]
            if np.isfinite(ask):
                dif.append(ask-p); fq=fr*ask*(1-ask)
                if fv-ask-fq>=m and ask<=.95: Q.append((r.slug,r.ts,y,ask,fq))
    for k,B in N.items():
        co,kd=kind(k); lo,hi=LIM[kd]; fr=fee(co,kd); t=B[:,0]; left=(end_of(k)-t)/60; ok=(t>=a0)&(t<=b0)&(left>=lo)&(left<=hi)
        for y in (True,False):
            ask=B[:,5] if y else 1-B[:,3]; fv=B[:,2] if y else 1-B[:,2]; fe=fr*ask*(1-ask); g=ok&np.isfinite(ask)&(ask>=.15)&(ask<=.95)&(fv-ask-fe>=m)&((B[:,6] if y else B[:,4])>=2)
            for i in np.nonzero(g)[0]: O.append((k,t[i],y,ask[i],fe[i]))
    print(nm); show("a taker bought it",pick(F)); show("a taker sold, his price + spread",pick(G)); show("same moments, the ask that was there",pick(Q)); show("every live offer",pick(O))
    if dif: d=np.array(dif); print(f"    after a taker sold: the real ask is {100*np.mean(d):+.1f}c from his price + spread (middle value {100*np.median(d):+.1f}c), {100*np.mean(d>.005):.0f}% dearer; {len(Q)} of {len(G)} still cheap by the rule")
