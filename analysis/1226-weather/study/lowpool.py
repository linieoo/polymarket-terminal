"""recorded books only (18-26 Dec): which reading of a wide book is the best market price, and what our model adds; every fit leaves the scored day out.  lowpool.py kind"""
from dayeval import *
kind=sys.argv[1]; D=load(__import__("os").environ.get("DAYFILE","day.pkl")); D=D[(D.kind==kind)&(D.d>=dt.date(2026,12,18))].reset_index(drop=True); ev=D.ev.values; tau=D.tau.values.astype("int64"); PM=chances(D); b,a,has=sim2.quotes(ev,tau+60); ok=has.all(1); D,PM,b,a=D[ok].reset_index(drop=True),PM[ok],b[ok],a[ok]
b=np.nan_to_num(b); a=np.where(np.isfinite(a),a,1.); W=D.w.values; r=np.arange(len(D)); d=D.d.values; ds=np.unique(d); n=lambda x:x/x.sum(1,keepdims=True)
Q={"bid+2c if wide":np.where(a-b>.3,b+.02,(a+b)/2),"middle":(a+b)/2,"bid":b+.005,"bid+ask/4":.75*b+.25*a,"root(bid x ask)":np.sqrt((b+.003)*a),"ask-odds":a**2}
LS=lambda p,g:-np.log(np.maximum(p[r[g],W[g]],1e-4))
def cv(feats,g,x0):
    """softmax of a weighted sum of the logs, fitted without the day it is scored on"""
    out=np.full(len(D),np.nan); X=[np.log(np.maximum(f,1e-4)) for f in feats]
    def pr(x,m):
        z=sum(c*f[m] for c,f in zip(x,X)); z=z-z.max(1,keepdims=True); p=np.exp(z); return p/p.sum(1,keepdims=True)
    xs=[]
    for k in ds:
        tr=g&(d!=k); te=g&(d==k)
        if not te.any() or tr.sum()<50: continue
        f=minimize(lambda x:-np.log(np.maximum(pr(x,tr)[np.arange(tr.sum()),W[tr]],1e-9)).mean()+.002*((np.array(x)-np.array(x0))**2).sum(),x0,method="Nelder-Mead"); xs.append(f.x); out[te]=-np.log(np.maximum(pr(f.x,te)[np.arange(te.sum()),W[te]],1e-4))
    return out,np.mean(xs,0)
for h0,h1 in ((-48,-36),(-36,-24),(-24,-12),(-12,0),(0,4),(4,9),(9,14),(14,19),(19,23)):
    g=(D.h>=h0).values&(D.h<h1).values
    if g.sum()<50: continue
    res=[("our model",LS(PM,g).mean())]; print(f"\n{kind} hours {h0}..{h1}: {g.sum()} looks, {D[g].ev.nunique()} markets, sum of bids {b[g].sum(1).mean():.2f}, of offers {a[g].sum(1).mean():.2f}")
    print("  our model %.3f"%LS(PM,g).mean())
    for k,q in Q.items():
        q=n(np.maximum(q,1e-3)); o,x=cv([q],g,[1.]); o2,x2=cv([PM,q],g,[.4,.7]); print(f"  {k:16s} as it is {LS(q,g).mean():.3f} | sharpened {np.nanmean(o):.3f} (x{x[0]:.2f}) | with ours {np.nanmean(o2):.3f} ({x2[0]:.2f}/{x2[1]:.2f})")
    o,x=cv([PM,n(b+.005),n(a)],g,[.4,.4,.4]); print("  ours, bids and offers apart %.3f"%np.nanmean(o),x.round(2))
