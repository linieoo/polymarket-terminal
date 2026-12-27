"""are the prices of the price history as good as the middle of the recorded books at the same moment? and what do ours add to each of them (same rows, weights of other days)"""
from ginfo import *
D,PM,Q,q=build("gv_ga.pkl"); D2,PO,_,_=build("gv_go.pkl"); key=lambda d:d.ev.values.astype("int64")*10000+d.q.values; k2=pd.Series(np.arange(len(D2)),index=key(D2)).reindex(key(D)).values
from g3f import fit3,L,soft
i=np.where((D.d.values>=dt.date(2026,12,17))&(D.q.values%2==0)&np.isfinite(k2))[0]; X=D.iloc[i]; b,a,has=sim2.quotes(X.ev.values,X.tau.values.astype("int64")); m=np.where(a-b>.3,b+(a-b)/4,(a+b)/2); s=m.sum(1); ok=has.all(1)&(s>.8)&(s<np.where(X.kind=="high",1.25,1.6))&np.isfinite(Q[i]).all(1); i=i[ok]; X=D.iloc[i]; B=(m/s[:,None])[ok]; H=Q[i]; w=X.w.values; r=np.arange(len(w)); LL=lambda p:-np.log(np.maximum(p[r,w],1e-4)); po=PO[k2[i].astype(int)]; pm=PM[i]; c=np.digitize(X.h.values,[-24,-12,0,8,13]); d=X.d.values
print("rows",len(i),"mean |history - book middle| in cents",100*np.abs(H-B).mean())
for kind in ("high","lowe"):
    for k,nm in enumerate(("-36..-24","-24..-12","-12..0","0..8","8..13","13..23")):
        g=(X.kind.values==kind)&(c==k)
        if g.sum()<300: continue
        out=[]
        for M in (H,B):
            G=np.zeros(g.sum()); j=np.where(g)[0]; ws=[]
            for dd in np.unique(d[g]):
                te=d[j]==dd; tr=~te; Z=[L(pm[j]),L(M[j]),L(po[j])]; x=fit3([z[tr] for z in Z],w[j][tr]); G[te]=-np.log(np.maximum(soft([z[te] for z in Z],x)[np.arange(te.sum()),w[j][te]],1e-4)); ws.append(x)
            base=LL(M)[g]; z=pd.Series(1000*(base-G)).groupby(d[g]).mean(); out.append(f"alone {base.mean():.4f}, ours add {1000*(base-G).mean():+.1f}/1000 (t {z.mean()/z.std()*len(z)**.5:+.1f}, up {(z>0).sum()}/{len(z)}) {np.mean(ws,0).round(2).tolist()}")
        print(f"{kind} {nm}: history {out[0]} | book {out[1]}")
