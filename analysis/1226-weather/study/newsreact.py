"""when does the market take in a new run of each model? highs, days that have not begun"""
from base import *
from runs import SHORT, AVAIL
z=np.load("runs.npz"); A,rt,st=z["A"],z["t"],[str(s) for s in z["st"]]; E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev"); si={s:i for i,s in enumerate(st)}
CC=np.array([[ (a+b)/2 if a>-900 and b<900 else (b-1 if a<=-900 else a+1) for a,b,_ in e["b"]] if len(e["b"])==11 else [np.nan]*11 for e in E])
P=pd.read_pickle("prices.pkl"); J1=(P.ev.values.astype("int64")*16+P.mk.values)*(1<<34)+P.ts.values; p1=P.p.values
B=pd.read_pickle("booksq.pkl"); J2=(B.ev.values.astype("int64")*16+B.mk.values)*(1<<34)+B.t.values; _b,_a=B.bid.values,B.ask.values; bm=np.where(_a-_b>.3,np.minimum(_b+.02,1),(_a+_b)/2)
NOON=pd.Series([dt.datetime(d.year,d.month,d.day,11,55,tzinfo=dt.timezone.utc).timestamp() for d in meta.date],index=meta.index); LAST=meta.t1; BOOKS=1e18      # the series ends at noon UTC of the day and its last point is the result
def mids(ev,t):
    """middle prices n x 11 at times t: the price series until 17 December, the recorded books after"""
    k=(ev[:,None].astype("int64")*16+np.arange(11)[None])*(1<<34)+t[:,None].astype("int64"); out=np.full(k.shape,np.nan)
    late=(t>=NOON.reindex(ev).values)&(LAST.reindex(ev).values<BOOKS); p1_=p1
    for J,v,mx in ((J1,p1_,60*3600),(J2,bm,60*3600)):
        i=np.searchsorted(J,k,side="right")-1; j=np.maximum(i,0); ok=(i>=0)&((J[j]>>34)==(k>>34))&(k-J[j]<=mx); out=np.where(np.isnan(out)&ok&((J is J2)|~late[:,None]),v[j],out) if J is J1 else np.where(ok,v[j],out)      # where both exist the recorded book wins
    return out
F=np.array([e["unit"]=="F" for e in E])
def mean(ev,t,pw=1.1):
    q=mids(ev,t); s=q.sum(1); g=np.isfinite(s)&(s<1.3)&(s>.75); q=q**pw; m=(q*CC[ev]).sum(1)/q.sum(1); return np.where(g,m/np.where(F[ev],1.8,1),np.nan)
def ext(ri,m,s,a,b,kind):
    j0,j1=(a-rt[ri])//3600,(b-rt[ri])//3600
    if j0<0 or j1>83: return np.nan
    x=A[ri,m,s,j0:j1+1]; return np.nan if not np.isfinite(x).all() else (x.max() if kind=="high" else x.min())
if __name__=="__main__":
    HRS=np.array([3.5,4.5,5,5.5,6,6.5,6.75,7,7.25,7.5,7.75,8,8.25,8.5,9,10,11,12]); kind=sys.argv[1] if len(sys.argv)>1 else "high"; I=meta[(meta.kind==kind)&meta.st.isin(st)&(meta.date>=dt.date(2026,10,20))]; rows=[]
    for ri,r in enumerate(rt):
        oi=np.where(rt==r-43200)[0]
        if not len(oi): continue
        x=I[(I.t0>=r+7*3600)&(I.t1<=r+83*3600)&(I.t0-r<=44*3600)]
        for ev,s,a,b in zip(x.index,x.st,x.t0,x.t1):
            rows.append((ev,r,(a-r)/3600,*[ext(ri,m,si[s],a,b,kind)-ext(oi[0],m,si[s],a,b,kind) for m in range(len(SHORT))]))
    D=pd.DataFrame(rows,columns=["ev","r","h0"]+SHORT); M=np.array([mean(D.ev.values,(D.r+h*3600).values.astype("int64")) for h in HRS]).T; print("cases",len(D),"with prices",np.isfinite(M).all(1).sum())
    ok=np.isfinite(M).all(1); base=M[:,0]
    for grp,sel in (("day begins 7-20 h after the run",D.h0<20),("20-44 h",D.h0>=20)):
        print("\n",kind,grp); g=ok&sel.values; X=D[[m for m in SHORT if m!="nbm"]].fillna(0).values[g]; X=np.clip(X,-4,4)
        if g.sum()<60: print("few",g.sum()); continue
        print(" n",g.sum(),"| slope of the market's move since +3.5 h on each model's change against its run 12 h before (all models together)")
        print("  hours after the run: "+" ".join(f"{h:6.2f}" for h in HRS[1:]))
        T=[]
        for j in range(1,len(HRS)):
            y=(M[:,j]-base)[g]; c,*_=np.linalg.lstsq(X,y,rcond=None); T.append((c,1-((y-X@c)**2).sum()/(y**2).sum()))
        for i,m in enumerate([m for m in SHORT if m!="nbm"]): print(f"  {m:20s} "+" ".join(f"{t[0][i]:6.2f}" for t in T))
        print("  explained            "+" ".join(f"{t[1]:6.2f}" for t in T)); print("  size of the move     "+" ".join(f"{np.abs((M[:,j]-base)[g]).mean():6.2f}" for j in range(1,len(HRS))))
