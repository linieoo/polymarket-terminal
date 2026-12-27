"""our own resting orders X under what a share is worth by Kalshi (its price a minute old), both sides; a taker's trade fills us when it went through our price, at our price.   At most $20 on one side of one range."""
import pandas as pd,numpy as np,sys
A=pd.read_pickle("near.pkl"); A=A[(A.near<1.5)&A.won.notna()&(A.ts<A.close)&(A.ts<A.end-300)&(A.high-A.low<=.1)&(A.k!="KXRT-BYA")&A.g.isin(["rain","gas","ships","shippeak","rotten"])].copy()
D=dict(rain=.01,gas=.01); A["mc"]=1-A.c; A["mf"]=(1-A.f)*(1-A.g.map(D).fillna(0)); A["mw"]=1-A.won; half=A.groupby("g").close.median()
def rest(x,X,usd=20.,lo=.03,hi=.95,tick=.01):
    b=np.floor((x.mf-X)/tick+1e-9)*tick; z=x.assign(b=b)[(b>x.mc+1e-9)&(b>=lo)&(b<=hi)].sort_values("ts"); u=z["size"]*z.b; cum=u.groupby([z.slug,z.l,z.yes]).cumsum(); z["take"]=np.clip(usd-(cum-u),0,u); z=z[z["take"]>0]; z["pn"]=z["take"]/z.b*(z.mw-z.b); return z
if __name__=="__main__":
    for g in ("rain","gas","rotten","ships","shippeak"):
        x=A[A.g==g]; n=x.slug.nunique(); days=(x.close.max()-x.ts.min())/86400
        for X in (.01,.02,.03,.04,.05,.07,.10):
            v=rest(x,X); s=v.groupby("slug").pn.sum(); a=v[v.close<=half[g]].pn.sum(); b=v[v.close>half[g]].pn.sum(); r=v.groupby(["slug","l","yes"]).pn.sum()
            print(f"{g:9s} {100*X:3.0f}c under: {len(r):4d} sides ${v['take'].sum():6.0f} {v.pn.sum():+6.0f} ({100*v.pn.sum()/v['take'].sum():+4.0f}%) = ${v.pn.sum()/n:+6.2f} a question, ${v.pn.sum()/days:+6.2f} a day, t {s.mean()/s.std()*len(s)**.5:+.1f} of {len(s)}, up {(s>0).sum()} down {(s<0).sum()} | halves {a:+.0f} {b:+.0f} | won {100*(r>0).mean():.0f}%")
