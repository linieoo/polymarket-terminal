"""films and ships: is the chance drawn between two thresholds right, or is Kalshi's nearest threshold itself the better chance?"""
import pandas as pd,numpy as np
A=pd.read_pickle("near3.pkl"); A=A[A.g.isin(["rotten","ships","shippeak"])&A.won1.notna()&(A.ts<A.close)&(A.high-A.low<=.1)&(A.pnear>=0)&(A.near<1.5)&(A.k!="KXRT-BYA")].copy(); A["y"]=np.where(A.yes==1,A.c,1-A.c); A["h"]=(A.ts//3600)
B=A.sort_values("ts").groupby(["g","slug","l","h"]).last().reset_index(); ls=lambda p,w:-(w*np.log(np.clip(p,.005,.995))+(1-w)*np.log(1-np.clip(p,.005,.995)))
for g in ("rotten","ships","shippeak"):
    for name,x in (("exact",B[(B.g==g)&(B.near<.5)]),("one off",B[(B.g==g)&(B.near>=.5)])):
        x=x[(x.y>.03)&(x.y<.97)]
        if len(x)<30: continue
        w=x.won1; per=lambda v:(v.groupby(x.slug).sum()); f=lambda d:f"{d.sum()/len(x):+.4f} (t {d.sum()/np.sqrt((d**2).sum()):+.1f})"
        print(f"{g:8s} {name:8s} {len(x):5d} hours of {x.slug.nunique()} | came true {w.mean():.3f}, drawn {x.p.mean():.3f}, nearest {x.pnear.mean():.3f}, Polymarket paid {x.y.mean():.3f} | log score drawn {ls(x.p,w).mean():.4f}, nearest {ls(x.pnear,w).mean():.4f}, Polymarket {ls(x.y,w).mean():.4f} | nearest better than drawn by {f(per(ls(x.p,w)-ls(x.pnear,w)))}, drawn better than Polymarket by {f(per(ls(x.y,w)-ls(x.p,w)))}, nearest than Polymarket by {f(per(ls(x.y,w)-ls(x.pnear,w)))}")
def cap(y,usd=20.):
    y=y.sort_values("ts"); y=y.assign(u=y["size"]*y.c); cum=y.groupby(["slug","l","yes"]).u.cumsum(); y["take"]=np.clip(usd-(cum-y.u),0,y.u); y=y[y["take"]>0].copy(); y["pn"]=y["take"]/y.c*y.pnl; return y
for g in ("rotten","ships","shippeak"):
    x=A[(A.g==g)&(A.c>.02)&(A.c<.98)].copy(); n=x.slug.nunique()
    for w in (0,.5,1):
        q=(1-w)*x.p+w*x.pnear; f=np.where(x.yes==1,q,1-q); z=x[f-x.c-x.fee>=.04]
        for yes in (1,0):
            v=cap(z[z.yes==yes]); s=v.groupby("slug").pn.sum(); print(f"{g:8s} chance = {1-w:.1f} drawn + {w:.1f} nearest, {'Yes' if yes else 'No '}: ${v['take'].sum():6.0f} {v.pn.sum():+6.0f} ({100*v.pn.sum()/v['take'].sum():+4.0f}%) t {s.mean()/s.std()*len(s)**.5:+.1f} of {len(s)}")
