from base import *
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev").reindex(range(len(E))); z=np.load("panel.npz"); X=z["X"]; H=list(z["H"]); w=meta.w.values.astype(float); d=meta.date.values
q2=np.load("quotes.npz"); QB,QA,H2=q2["QB"],q2["QA"],list(q2["H"])
for h in (-24,-12,0):
    p=X[:,:,H.index(h)]; s=p.sum(1); ok=np.where((meta.kind=="high").values&np.isfinite(s)&(s<1.15)&(s>.85)&np.isfinite(w))[0]; q=p[ok]/p[ok].sum(1,keepdims=True); f=q.argmax(1); W=w[ok].astype(int); r=np.arange(len(ok))
    D=pd.DataFrame(dict(d=d[ok],win=W==f,p=q[r,f],lp=np.log(np.clip(q[r,W],1e-3,1)))); D["wk"]=pd.to_datetime(D.d).dt.to_period("W").astype(str).str[5:10]; g=D.groupby("wk").agg(n=("win","size"),won=("win","mean"),price=("p","mean"),score=("lp","mean")); g["edge"]=100*(g.won-g.price); print("highs",h,"favourite by week: "+" | ".join(f"{i}: {r.edge:+.1f} (won {100*r.won:.0f}, price {100*r.price:.0f}, score {r.score:.2f})" for i,r in g.iterrows()))
    dd=D[D.d>=dt.date(2026,12,14)].groupby("d").agg(n=("win","size"),won=("win","mean"),p=("p","mean")); print("   by day:"," ".join(f"{i:%d}:{100*(r.won-r.p):+.0f}(n{int(r.n)})" for i,r in dd.iterrows()))
    b,a=QB[ok][:,:,H2.index(h)],QA[ok][:,:,H2.index(h)]; m=(np.nan_to_num(b)+np.where(np.isfinite(a),a,1))/2; g2=np.isfinite(b).sum(1)>=5; print("   same events, series against recorded books: n",g2.sum(),"mean |difference| of the middle %.3f"%np.nanmean(np.abs(m[g2]-p[ok][g2])),"favourite the same %.2f"%(m[g2].argmax(1)==f[g2]).mean())
