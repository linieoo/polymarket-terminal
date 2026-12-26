from base import *
# value of each range relative to the favourite against the middle price, at fixed hours; standard errors by day
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev").reindex(range(len(E))); z=np.load("panel.npz"); X=z["X"]; H=list(z["H"]); w=meta.w.values; d=meta.date.values
for kind in ("lowe","high"):
    for h in (-30,-24,-18,-12,-6,0,4):
        p=X[:,:,H.index(h)]; s=p.sum(1); ok=np.where((meta.kind==kind).values&np.isfinite(s)&(s<(1.35 if kind=="lowe" else 1.15))&(s>.85)&np.isfinite(w.astype(float)))[0]; q=p[ok]/p[ok].sum(1,keepdims=True); f=q.argmax(1); W=w[ok].astype(int); day=d[ok]; out=[]
        for pos in (-3,-2,-1,0,1,2,3):
            k=f+pos; g=(k>=0)&(k<11); e=(W[g]==k[g])-q[np.where(g)[0],k[g]]; D=pd.DataFrame(dict(e=e,d=day[g])).groupby("d").e.mean(); half=D.index<dt.date(2026,11,14); out.append(f"{pos:+d}: {100*e.mean():+.1f}c (t {D.mean()/D.std()*len(D)**.5:.1f}, {100*D[half].mean():+.1f}/{100*D[~half].mean():+.1f}, price {100*q[np.where(g)[0],k[g]].mean():.0f})")
        print(kind,h,"n",len(ok)," | ".join(out))
