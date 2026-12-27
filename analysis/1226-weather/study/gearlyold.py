"""early readings on older days (12 November on): the market's price from the trades, bets against real later trades ('tape').  gearlyold.py THERMOVIEW.pkl"""
from gtapeq import *
import sys
WTS={"high":[(6,(.35,.96,-.21)),(9,(.15,1.04,-.05)),(12,(.47,1.05,-.34)),(14,(.53,.95,-.31)),(16,(.49,1.2,-.38)),(18,(.4,1.21,-.35)),(24,(.31,1.31,-.33))]}      # learned on 18 to 26 December, all airports
CUT=dt.date(2026,12,17)
def tape(D,P,sel,edge,late=30,cmax=.97):
    """the first real buy after our view that we would have wanted, one a side"""
    key=pd.Series(np.arange(len(D))[sel],index=(D.ev.values.astype("int64")*1000+D.q.values)[sel]); ev=np.unique(D.ev.values[sel]); G=TR[TR.ev.isin(ev)]; q=np.floor((G.ts.values-late-G.t0.values)/300).astype("int64"); r=key.reindex(G.ev.values.astype("int64")*1000+q).values; ok=np.isfinite(r)&(q>=0); G=G[ok]; r=r[ok].astype(int); x=P[r,G.mk.values]; p=np.where(G.bet.values==1,x,1-x); c=G.c.values.astype(float); h=(p-c-fee(c)>=edge)&(c>.02)&(c<cmax); G=G[h].copy(); r=r[h]; G["p"]=p[h]; G["h"]=D.h.values[r]; G["d"]=D.d.values[r]; G["st"]=D.st.values[r]; G["won"]=G.won.astype(float); G=G.sort_values("ts").drop_duplicates(["ev","mk","bet"]); G["c"]=G.c.astype(float); G["e"]=G.won-G.c-fee(G.c); n=np.maximum(20/G.c,5); G["usd"]=n*G.c; G["pnl"]=n*G.e; return G
def tell(G,nm):
    for a,(x,y) in {"12 Nov-16 Dec":(dt.date(2026,11,12),CUT),"17-26 Dec":(CUT,dt.date(2026,12,27))}.items():
        g=G[(G.d>=x)&(G.d<y)]; nd=(y-x).days
        if len(g)<10: print(f"   {nm:30s} {a}: {len(g)}"); continue
        z=g.groupby("d").pnl.sum().reindex(pd.date_range(x,y-dt.timedelta(1)).date).fillna(0); print(f"   {nm:30s} {a}: {len(g)/nd:5.1f} a day, paid {g.c.mean():.2f}, said {g.p.mean():.2f}, won {g.won.mean():.2f}, {100*g.e.mean():+5.1f}c a share, {100*g.pnl.sum()/g.usd.sum():+5.1f}% = ${g.pnl.sum()/nd:+6.1f} a day (t {z.mean()/z.std()*len(z)**.5:+.1f}, up {(z>0).sum()}/{nd})")
if __name__=="__main__":
    t0=pd.read_pickle("meta.pkl").set_index("ev").t0; TR=T.copy(); TR["t0"]=t0.reindex(TR.ev).values; m=pd.read_pickle("meta.pkl").set_index("ev").w; w_=m.reindex(TR.ev).values; TR=TR[np.isfinite(w_)]; TR["won"]=((TR.mk.values==w_[np.isfinite(w_)])==(TR.bet.values==1))
    D,P0=rows("ge2_480.pkl"); D6,P6=rows("ge2_-600.pkl"); k6=pd.Series(np.arange(len(D6)),index=D6.ev.values.astype("int64")*1000+D6.q.values).reindex(D.ev.values.astype("int64")*1000+D.q.values).values; ok=np.isfinite(k6); PE=np.full(P0.shape,np.nan,"float32"); PE[ok]=P6[k6[ok].astype(int)]; TH=pd.read_pickle(sys.argv[1]) if len(sys.argv)>1 else None
    hi=(D.kind.values=="high")&(D.h.values>=8)&(D.h.values<20)&np.isfinite(P0).all(1)&np.isfinite(PE).all(1); i=np.where(hi)[0]; Q=np.full(P0.shape,np.nan); Q[i]=np.concatenate([market(D.ev.values[j],D.tau.values[j].astype("int64"))[0] for j in np.array_split(i,20)]); s=Q.sum(1); hi&=np.isfinite(Q).all(1)&(s>.7)&(s<1.5); Q=Q/s[:,None]; cls=np.searchsorted([x[0] for x in WTS["high"]],D.h.values,side="right"); W=np.array([x[1] for x in WTS["high"]])[np.minimum(cls,6)]
    def fair(A):
        a=W[:,:1]*L(A)+W[:,1:2]*L(np.clip(Q,1e-4,1))+W[:,2:]*L(P0); a-=a.max(1,keepdims=True); p=np.exp(a); return p/p.sum(1,keepdims=True)
    us=np.isin(D.st.values,np.unique(D.st.values[np.isfinite(TH).all(1)])) if TH is not None else np.zeros(len(D),bool); w=D.w.values; r=np.arange(len(D)); V={"as everybody has them":P0}
    if TH is not None: V["thermometers"]=np.where(np.isfinite(TH),TH,P0)
    V["10 min early, no error"]=PE
    for where,sel in (("the airports with a thermometer",hi&us),("all airports",hi)):
        if not sel.any(): continue
        print("==",where,len(np.unique(D.st.values[sel])))
        for nm,A in V.items():
            if where=="all airports" and nm=="thermometers": continue
            F=fair(A)
            for a,(x,y) in {"old":(dt.date(2026,11,12),CUT),"new":(CUT,dt.date(2026,12,27))}.items():
                z=sel&(D.d.values>=x)&(D.d.values<y); g=1000*(np.log(np.maximum(F[z][np.arange(z.sum()),w[z]],1e-4))-np.log(np.maximum(Q[z][np.arange(z.sum()),w[z]],1e-4))); d=pd.Series(g).groupby(D.di.values[z]).mean(); print(f"   {nm}: gain over the trades' price, {a} days {d.mean():+.0f} thousandths (t {d.mean()/d.std()*len(d)**.5:+.1f})")
            for e in (.06,.08,.12): tell(tape(D,F,sel,e),f"{nm} {100*e:.0f}c")
