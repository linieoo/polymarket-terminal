"""are the market's morning prices right? highs, by local hour and price; the price series until 17 December (Asia, Europe) and the books since"""
from base import *
from newsreact import mids, E, meta
import sim2
fee=lambda c:.01*c*(1-c); kind=sys.argv[1] if len(sys.argv)>1 else "high"; I=meta[(meta.kind==kind)&meta.w.notna()&(meta.date>=dt.date(2026,10,25))]; b0=[0,.01,.03,.06,.1,.2,.35,.5,.65,.8,.9,.97,1.01]
for h0,h1 in ((-24,-23),(0,1),(6,7),(8,9),(9,10),(10,11),(11,12),(12,13),(13,14),(14,15)):
    L=[]
    for h in (h0+.3,h0+.8):
        t=(I.t0+h*3600).values.astype("int64"); lim=(I.date<dt.date(2026,12,17)).values; q=mids(I.index.values,t); s=q.sum(1); endok=~lim|(t<(I.t0.values//86400*86400+0))|True; ok=np.isfinite(s)&(s<1.25)&(s>.85); end12=np.array([dt.datetime(d.year,d.month,d.day,12,tzinfo=dt.timezone.utc).timestamp() for d in I.date]); ok&=(~lim)|(t<end12); n=q/s[:,None]; W=I.w.values.astype(int)
        for m in range(11): L.append(pd.DataFrame(dict(q=n[ok,m],won=(W[ok]==m).astype(float),d=I.date.values[ok],ev=I.index.values[ok],real=~lim[ok])))
    L=pd.concat(L); g=L.groupby(pd.cut(L.q,b0)); T=pd.DataFrame(dict(n=g.size()/2,said=100*g.q.mean(),came=100*g.won.mean(),se=100*g.won.std()/np.sqrt(g.size()/2))); print(f"{kind} local {h0}..{h1} h, {L.ev.nunique()} markets"); print(T.round(1).T.to_string())
