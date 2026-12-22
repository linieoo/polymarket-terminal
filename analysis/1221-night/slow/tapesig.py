"""What becomes of a gap on the live tape: every look at which a side costs m or more less than the corrected price (first look of each episode). Where does the gap go: did the market come to us or our price to the market?"""
import tape, tapeadj, numpy as np, pandas as pd
from tape import kind, fee, deltas, end_of
tape.vols(); M={k:v for k,v in tape.load().items() if kind(k)[1] not in("15m","5m")}; LIM={"1h":(4,50),"4h":(8,180),"strikes":(4,114),"noon":(15,720),"daily":(15,720),"1d":(15,175)}
def sig(lam,m):
    N=tapeadj.adjust(M,lam) if lam else M; R=[]
    for k,A in N.items():
        co,kd=kind(k); lo,hi=LIM[kd]; fr=fee(co,kd); t,S,f,b,bu,a,au=A.T; F=M[k][:,2]; dl=deltas(t,S,F,k); T=end_of(k); left=(T-t)/60
        for y in (1,0):
            ask=a if y else 1-b; bid=b if y else 1-a; fv=f if y else 1-f; F0=F if y else 1-F; sg=1 if y else -1; e=fv-ask-fr*ask*(1-ask); ok=(e>=m)&(ask>=.15)&(ask<=.95)&(left>=lo)&(left<=hi)&np.isfinite(ask)&np.isfinite(bid); st=np.nonzero(ok&~np.r_[False,ok[:-1]])[0]; mid=(ask+bid)/2
            for i in st:
                o=[]
                for h in (5,15,60,300):
                    j=np.searchsorted(t,t[i]+h-1)
                    if j<len(t) and t[j]-t[i]<h+30: c=sg*np.sum(dl[i:j]*np.diff(np.log(S[i:j+1]))); o+= [mid[j]-mid[i]-c, F0[j]-F0[i]-c, ok[j], ask[j]-ask[i]]
                    else: o+=[np.nan]*4
                back=sg*dl[i]*(np.log(S[i])-np.log(S[max(i-1,0)])); R.append((k,co,kd,T,t[i],ask[i],ask[i]-bid[i],e[i],fv[i]-mid[i],back,(au[i] if y else bu[i]/max(b[i],1e-3)*(1-b[i])),*o))
    return pd.DataFrame(R,columns=["slug","coin","kind","T","t","ask","spread","e","g","back","usd"]+[f"{n}{h}" for h in (5,15,60,300) for n in ("mid","own","still","ask_")])
def s(x,g): x=x.astype(float); ok=np.isfinite(x); x=x[ok]; g=g[ok]; w=x.groupby(g).agg(["sum","size"]); m=x.mean(); return f"{100*m:+5.2f}c (t {m/max(np.sqrt(((w['sum']-w['size']*m)**2).sum())/len(x),1e-9):+4.1f})"
if __name__=="__main__":
    for lam in (0.,.5,1.):
        for m in (.02,.03):
            P=sig(lam,m); print(f"less {lam:.1f}, {100*m:.0f}c: {len(P)} episodes in {P.slug.nunique()} markets, spread {100*P.spread.mean():.1f}c, corrected gap to the middle {100*P.g.mean():.1f}c, coin's last 5 s made {100*P.back.mean():+.1f}c of it, offered ${P.usd.median():.0f} (median)")
            for h in (5,60,300): print(f"     after {h:3d} s, the coin's own move out: the middle of the market {s(P[f'mid{h}'],P['T'])}, our plain price {s(P[f'own{h}'],P['T'])}, still cheap {100*P[f'still{h}'].mean():.0f}%")
