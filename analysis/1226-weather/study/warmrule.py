from base import *
from sim2 import quotes
# simple price rules on real offers, 18-26 Dec: bet on the warmer side of the favourite; first time each range qualifies, looked at every 10 minutes, bought 2 minutes later at up to 2c more
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev").reindex(range(len(E)))
ev=meta.index[(meta.date>=dt.date(2026,12,18))&meta.w.notna()].values; fee=lambda c:.01*c*(1-c)
def run(kind,h0,h1,pos,yes,lo,hi,fmin=0.,step=600,maxsp=.25):
    I=ev[(meta.kind[ev]==kind).values]; done={}
    for h in np.arange(h0,h1,step/3600):
        t=(meta.t0[I].values+h*3600).astype("int64"); b,a,ok=quotes(I,t); m=(b+a)/2; full=ok.all(1); s=m.sum(1); f=m.argmax(1); k=f+pos; g=full&(k>=0)&(k<11)&(m.max(1)>=fmin); r=np.where(g)[0]; c=np.where(yes,a[r,k[r]],1-b[r,k[r]]); sp=a[r,k[r]]-b[r,k[r]]; sel=(c>=lo)&(c<=hi)&(sp<=maxsp)
        r,c,kk=r[sel],c[sel],k[r][sel]; new=[j for j in range(len(r)) if (I[r[j]],kk[j]) not in done]
        if not new: continue
        r,c,kk=r[new],c[new],kk[new]; b2,a2,_=quotes(I[r],t[r]+120); c2=np.where(yes,a2[np.arange(len(r)),kk],1-b2[np.arange(len(r)),kk])
        for j in range(len(r)):
            if c2[j]<=c[j]+.02: done[I[r[j]],kk[j]]=(h,c2[j])
    if len(done)<15: return f"n {len(done)}"
    D=pd.DataFrame([(e,k,h,c,(int(meta.w[e])==k)==bool(yes),meta.date[e]) for (e,k),(h,c) in done.items()],columns="ev k h c won d".split()); D["e"]=D.won-D.c-fee(D.c); d=D.groupby("d").e.sum(); return f"n {len(D)}, paid {100*D.c.mean():.0f}c, won {100*D.won.mean():.0f}%, {100*D.e.mean():+.1f}c a share (se {100*D.e.std()/len(D)**.5:.1f}), {100*D.e.sum()/D.c.sum():+.1f}% of the money, days up {(d>0).sum()}/{len(d)}"
if __name__=="__main__":
    for kind in ("lowe","high"):
        for h0,h1 in ((-36,0),(-18,0),(0,6)):
            for pos,yes,lo,hi in ((-1,0,.5,.75),(-1,0,.75,.9),(0,1,.25,.5),(0,1,.5,.75),(1,1,.1,.35),(1,0,.5,.75),(-1,1,.1,.35)):
                print(kind,h0,h1,f"{'Yes' if yes else 'No'} on favourite{pos:+d} at {lo}-{hi}:",run(kind,h0,h1,pos,yes,lo,hi))
