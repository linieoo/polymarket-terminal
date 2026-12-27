"""following wallets, picked afresh before every question from all questions of the kind that were over by then"""
import pandas as pd,numpy as np,sys
A=pd.read_pickle("all.pkl"); A=A[A.won.notna()&(A.ts<A.end+86400)].copy(); A["usd"]=A["size"]*A.c; A["pn"]=A["size"]*A.pnl
def roll(x,ev=5,t=1.5,usd=300,W=5,big=20,every=False):
    x=x.sort_values("ts"); over=x.groupby("slug").agg(end=("end","first"),a=("ts","min")); over["done"]=over.end+3*86400; e=x.groupby(["w","slug"]).agg(p=("pn","sum")).reset_index(); e["done"]=e.slug.map(over.done); rows=[]; npick=[]
    for s,y in x.groupby("slug",sort=False):
        t0=over.a[s]+ (over.end[s]-over.a[s])*0.0; past=e[e.done<=max(t0,over.end[s]-8*86400)]
        if past.slug.nunique()<12: continue
        g=past.groupby("w").p; d=pd.DataFrame(dict(n=g.size(),p=g.sum(),m=g.mean(),sd=g.std())); d["t"]=d.m/d.sd*d.n**.5; P=set(d[(d.n>=ev)&(d.t>t)&(d.p>usd*.3)].index); npick.append(len(P))
        for (l,yes),z in y.groupby(["l","yes"]):
            ts,c,fee,w,u=z.ts.values,z.c.values,z.fee.values,z.w.values,z.usd.values; won=z.won.values[0]; got=0
            for i in range(len(ts)):
                if w[i] not in P or u[i]<big: continue
                j=np.searchsorted(ts,ts[i]+60*W)
                while j<len(ts) and w[j] in P: j+=1
                if j<len(ts) and ts[j]<ts[i]+86400 and .03<=c[j]<=.95: rows.append((s,l,yes,ts[i],c[i],c[j],won-c[j]-fee[j],won-c[i]-fee[i])); break
    return pd.DataFrame(rows,columns="s l y ts paid got pn own".split()),npick
if __name__=="__main__":
    for g in ("netflix","billboard","rotten","ships","gas","rain"):
        for W in (1,5,30,120):
            r,k=roll(A[A.g==g],W=W)
            if len(r)<8: continue
            r["d"]=20*r.pn/r.got; r["o"]=20*r.own/r.paid; q=r.groupby("s").d.sum(); print(f"{g:9s} {W:3d} min later: {len(r):3d} buys in {len(q):3d} questions ({np.mean(k):.0f} wallets), they {r.paid.mean():.2f} we {r.got.mean():.2f}, they {100*r.o.sum()/20/len(r):+.0f}% we {100*r.d.sum()/20/len(r):+.0f}% (${r.d.sum():+.0f}), t {q.mean()/q.std()*len(q)**.5:+.1f}, up {(q>0).sum()} down {(q<0).sum()}")
