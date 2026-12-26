from base import *
# real offers 17-26 Dec: the favourite (by the middle price) and its neighbours, bought at the ask, by hour
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev").reindex(range(len(E))); z=np.load("quotes.npz"); QB,QA,H=z["QB"],z["QA"],list(z["H"]); w=meta.w.values.astype(float); d=meta.date.values; F=(meta.unit=="F").values
fee=lambda c:.01*c*(1-c)
for kind in ("lowe","high"):
    for h in H:
        b,a=QB[:,:,H.index(h)],QA[:,:,H.index(h)]; bb,aa=np.nan_to_num(b),np.where(np.isfinite(a),a,1.0); mid=(bb+aa)/2; some=np.isfinite(b).sum(1)+np.isfinite(a).sum(1)
        ok=np.where((meta.kind==kind).values&(some>=8)&np.isfinite(w))[0]
        if len(ok)<40: continue
        m=mid[ok]; s=m.sum(1); f=m.argmax(1); W=w[ok].astype(int); out=[]
        r=np.arange(len(ok)); 
        for pos,yes in ((0,1),(1,1),(-1,1),(-1,0),(1,0),(0,0)):
            k=f+pos; g=(k>=0)&(k<11); kk=k[g]; oo=ok[g]; c=np.where(yes,aa[oo,kk],1-bb[oo,kk]); win=(W[g]==kk)==bool(yes); lim=(c>.05)&(c<.93); 
            if lim.sum()<15: continue
            e=win[lim]-c[lim]-fee(c[lim]); roi=(e/c[lim]).mean(); out.append(f"{'Y' if yes else 'N'}{pos:+d}: {100*e.mean():+.1f}c at {100*c[lim].mean():.0f} n{lim.sum()} se {100*e.std()/lim.sum()**.5:.1f}")
        print(kind,h,"n",len(ok),"sum of middles %.2f, spread of the favourite %.0fc |"%(np.median(s),100*np.median(aa[ok,f]-bb[ok,f]))," | ".join(out))
