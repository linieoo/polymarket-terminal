"""what would a thermometer be worth?  Our view with the reports known N minutes before their own time, next to the market's price of that minute (recorded books, 17 to 26 December).
Price made of three parts as for the bots: early view, market, view with the reports as everybody has them; weights by hours of the day, always from other days."""
from dayeval import *
from g3f import fit3, L, soft
import sim2, os
HC=[0,6,9,12,14,16,18,23]; fee=lambda c:.01*c*(1-c)
def rows(fn):
    D=pd.read_pickle(fn); I=meta[meta.st.notna()&meta.w.notna()]; I=I[np.isfinite(LO[I.index.values]).all(1)]; key=pd.Series(I.index.values,index=pd.MultiIndex.from_arrays([I.kind.astype(str),I.st.astype(str),I.date])); u=D[["kind","st","d"]].drop_duplicates(); u["ev"]=key[~key.index.duplicated()].reindex(pd.MultiIndex.from_frame(u)).fillna(-1).values; D=D.merge(u,on=["kind","st","d"]); D=D[D.ev>=0].copy(); D["ev"]=D.ev.astype(int); D["w"]=meta.w.reindex(D.ev).values.astype(int); D["q"]=np.round(D.h*12).astype(int); D=D.sort_values(["ev","q"]).reset_index(drop=True); return D,chances(D).astype("float32")
def cv(D,X,sel):
    """price of the parts X with weights of the other days"""
    P=np.full(X[0].shape,np.nan); c=np.digitize(D.h.values,HC[1:-1]); di=D.di.values; w=D.w.values; W={}
    for kind in ("high","lowe"):
        for k in range(len(HC)-1):
            g=np.where((D.kind.values==kind)&(c==k)&sel)[0]
            for d in np.unique(di[g]):
                tr=g[di[g]!=d]; te=g[di[g]==d]
                if len(tr)<800: continue
                tr=tr[::max(len(tr)//5000,1)]; x=fit3([z[tr] for z in X],w[tr]); W[kind,k,d]=x; P[te]=soft([z[te] for z in X],x)
    return P,W
def money(D,P,b,a,edge,sel,usd=20,lo=.02,hi=.97):
    """buy at the best offer one minute after the view, first time it is cheap enough, one buy a side"""
    out=[]; i=np.where(sel&np.isfinite(P).all(1))[0]; w=D.w.values[i]
    for yes in (1,0):
        c=a[i] if yes else 1-b[i]; p=P[i] if yes else 1-P[i]; r,m=np.where((c>lo)&(c<hi)&(p-c-fee(c)>=edge)); k=i[r]; out.append(pd.DataFrame(dict(ev=D.ev.values[k],mk=m,yes=yes,h=D.h.values[k],c=c[r,m],p=p[r,m],won=((m==w[r])==bool(yes)).astype(float),d=D.d.values[k],kind=D.kind.values[k],st=D.st.values[k])))
    T=pd.concat(out).sort_values("h",kind="stable").drop_duplicates(["ev","mk","yes"]); T["e"]=T.won-T.c-fee(T.c); n=np.maximum(usd/T.c,5); T["usd"]=n*T.c; T["pnl"]=n*T.e; return T
def line(T,nm,nd=10):
    if len(T)<10: return print(f"   {nm:26s} {len(T)}")
    z=T.groupby("d").pnl.sum(); print(f"   {nm:26s} {len(T)/nd:5.1f} a day, paid {T.c.mean():.2f}, said {T.p.mean():.2f}, won {T.won.mean():.2f}, {100*T.e.mean():+5.1f}c a share, {100*T.pnl.sum()/T.usd.sum():+5.1f}% = ${T.pnl.sum()/nd:+6.1f} a day (t {z.mean()/z.std()*len(z)**.5:+.1f}, up {(z>0).sum()}/{len(z)})")
if __name__=="__main__":
    D0,P0=rows("ge_480.pkl"); b,a,has=sim2.quotes(D0.ev.values,D0.tau.values.astype("int64")); b1,a1,_=sim2.quotes(D0.ev.values,D0.tau.values.astype("int64")+60); mid=(b+a)/2; s=mid.sum(1); Q=(mid/np.maximum(s,1e-9)[:,None]); good=has.all(1)&(s>.8)&(s<np.where(D0.kind=="high",1.3,1.8))&(D0.d.values>=dt.date(2026,12,18))&(D0.d.values<=dt.date(2026,12,26)); nd=9; w=D0.w.values; r=np.arange(len(w)); base=-np.log(np.maximum(Q[r,w],1e-4)); key=D0.ev.values.astype("int64")*1000+D0.q.values
    for dl in (480,60,-300,-600,-1200,-1800):
        D,P=rows(f"ge_{dl}.pkl"); k=pd.Series(np.arange(len(D)),index=D.ev.values.astype("int64")*1000+D.q.values).reindex(key).values; ok=np.isfinite(k); PE=np.full(P0.shape,np.nan,"float32"); PE[ok]=P[k[ok].astype(int)]; sel=good&np.isfinite(PE).all(1)&np.isfinite(P0).all(1); X=[L(PE),L(np.clip(Q,1e-4,1)),L(P0)] if dl!=480 else [L(PE),L(np.clip(Q,1e-4,1))]; F,W=cv(D0,X,sel); f=np.isfinite(F).all(1); g=1000*(base+np.log(np.maximum(F[r,w],1e-4))); print(f"== reports known {-dl/60:+.0f} min before their time")
        for kind in ("high","lowe"):
            o=[]
            for i in range(len(HC)-1):
                z=f&(D0.kind.values==kind)&(D0.h.values>=HC[i])&(D0.h.values<HC[i+1])
                if z.sum()<500: continue
                q=pd.Series(g[z]).groupby(D0.di.values[z]).mean(); x=np.mean([v for (kk,c,d),v in W.items() if kk==kind and c==i],0); o.append(f"{HC[i]}-{HC[i+1]}h {q.mean():+.0f} (t {q.mean()/q.std()*len(q)**.5:+.1f}) {np.round(x,2).tolist()}")
            print("  ",kind,"gain over the market in log score, thousandths:"," | ".join(o))
        for kind,h0,h1 in (("high",8,20),("lowe",0,12),("lowe",12,23)):
            for e in (.04,.08): 
                T=money(D0,F,b1,a1,e,sel&(D0.kind.values==kind)&(D0.h.values>=h0)&(D0.h.values<h1)); line(T,f"{kind} {h0}-{h1}h from {100*e:.0f}c",nd)
