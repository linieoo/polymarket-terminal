"""would following the best wallets have paid?  wallets are picked on the first part of the time only, followed on the second"""
import pandas as pd,numpy as np,sys
A=pd.read_pickle("all.pkl"); A=A[A.won.notna()&(A.ts<A.end+86400)].copy(); A["usd"]=A["size"]*A.c; A["pn"]=A["size"]*A.pnl
def pick(x,ev=6,t=1.5,usd=300):
    e=x.groupby(["w","slug"]).agg(p=("pn","sum"),u=("usd","sum")); g=e.groupby(level=0); d=pd.DataFrame(dict(n=g.size(),p=g.p.sum(),u=g.u.sum(),t=g.p.mean()/g.p.std()*g.size()**.5)); return d[(d.n>=ev)&(d.t>t)&(d.u>usd)&(d.p>0)].sort_values("p",ascending=False)
for g in ("netflix","billboard","rotten","ships","gas","rain","ai","approval"):
    x=A[A.g==g].sort_values("ts")
    if not len(x): continue
    ends=np.sort(x.groupby("slug").end.first().values); cut=ends[int(len(ends)*.5)]; a,b=x[x.end<=cut],x[x.end>cut]; P=pick(a); nb=b.slug.nunique()
    own=b[b.w.isin(P.index)]; o=own.groupby("slug").pn.sum()
    print(f"\n{g}: {x.slug.nunique()} questions, first half {a.slug.nunique()}, second {nb} | {len(P)} wallets picked (they made ${P.p.sum():.0f} on ${P.u.sum():.0f}); themselves in the second half: {own.w.nunique()} active, ${own.pn.sum():+.0f} on ${own.usd.sum():.0f}, t {o.mean()/o.std()*len(o)**.5 if len(o)>2 else 0:+.1f}")
    print("   ",P.head(6).round(1).to_string().replace("\n","\n    "))
    # follow: first later trade of the same side by somebody else, at least W minutes after, within a day
    for W in (1,5,30,120):
        rows=[]; done={}
        for (s,l,yes),y in b.groupby(["slug","l","yes"]):
            ts=y.ts.values; c=y.c.values; fee=y.fee.values; w=y.w.values; won=y.won.values[0]; sig=np.where(y.w.isin(P.index)&(y.usd>=20))[0]
            for i in sig:
                j=np.searchsorted(ts,ts[i]+60*W)
                while j<len(ts) and w[j] in P.index: j+=1
                if j<len(ts) and ts[j]<ts[i]+86400 and .03<=c[j]<=.95: rows.append((s,l,yes,c[i],c[j],won-c[j]-fee[j])); break      # one buy a side
        if len(rows)<5: continue
        r=pd.DataFrame(rows,columns="s l y paid got pn".split()); r["d"]=20*r.pn/r.got; q=r.groupby("s").d.sum(); print(f"    following after {W:3d} min: {len(r)} buys in {len(q)} questions, they paid {r.paid.mean():.2f}, we {r.got.mean():.2f}, ${r.d.sum():+.0f} on ${20*len(r)} ({100*r.d.sum()/20/len(r):+.0f}%), t {q.mean()/q.std()*len(q)**.5:+.1f}")
