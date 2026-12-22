"""Who opened the gap: did the offer just get cheaper (a seller came down to us) or did our price rise past an offer that stood there? Every offer of the live tape, one a market, side and minute.
Worth = middle of the book after 5 s / 1 min / 5 min and the end's worth, without the coin's direction, less the cost with fee.  opened.py [MARGIN c]"""
import sys,numpy as np,pandas as pd,tape,lastfix,endval,warnings; warnings.filterwarnings("ignore")
from tape import kind,deltas,end_of,fee
from tapeseq import LIM
m0=float(sys.argv[1])/100 if len(sys.argv)>1 else .02
tape.vols(); M=lastfix.fix(tape.load()); W=endval.results(); E,_=endval.ends(M,"result",W); R=[]
for k,A in M.items():
    co,kd=kind(k); lo,hi=LIM[kd]; fr=fee(co,kd); t,S,f,b,bu,a,au=A.T; d=deltas(t,S,f,k); H=np.r_[0,np.cumsum(d[:-1]*np.diff(np.log(S)))]; T=end_of(k); left=(T-t)/60; e=E.get(k,f[-1]); mid=(a+b)/2
    J={h:np.searchsorted(t,t+h) for h in (5,60,300)}
    for y in (1,0):
        sg=1 if y else -1; ask,ua,fv,bid=(a,au,f,b) if y else (1-b,bu,1-f,1-a); fe=fr*ask*(1-ask); ed=fv-ask-fe; ok=(ed>=m0)&(ask>=.15)&(ask<=.95)&(left>=lo)&(left<=min(hi,180))&(ua>=2); last=-1e9
        for i in np.nonzero(ok)[0]:
            if i<2 or t[i]-t[i-1]>8 or t[i]<last+60 or not np.isfinite(ask[i-1]): continue
            last=t[i]; w=[]
            for h in (5,60,300):
                j=J[h][i]
                if j>=len(t) or t[j]-t[i]>h+20 or not np.isfinite(mid[j]): w.append(np.nan); continue
                w.append((mid[j] if y else 1-mid[j])-sg*(H[j]-H[i])-ask[i]-fe[i])
            R.append((k,co,kd,T,t[i],ask[i],ed[i],ed[i-1],ask[i]-ask[i-1],fv[i]-fv[i-1],(ask[i]-bid[i]) if np.isfinite(bid[i]) else np.nan,*w,(e if y else 1-e)-sg*(H[-1]-H[i])-ask[i]-fe[i]))
D=pd.DataFrame(R,columns=["slug","coin","kind","T","ts","ask","ed","ed0","dask","dfair","spread","m5","m60","m300","end"]); D.to_pickle("/tmp/opened.pkl")
def s(x,g):
    ok=x.notna(); x=x[ok]; g=g[ok]
    if len(x)<8: return "      -      "
    q=x.groupby(g).agg(["sum","size"]); return f"{100*x.mean():+5.1f} ±{100*np.sqrt(((q['sum']-q['size']*x.mean())**2).sum())/len(x):4.1f}"
D["who"]=np.where(D.ed0>=m0-.005,"already cheap",np.where(D.dask<=-.01,np.where(D.dfair>=.01,"both","offer came down"),np.where(D.dfair>=.005,"our price rose","small moves"))); D["grp"]=D.kind.map({"5m":"5m","15m":"15m","1h":"hourly/4h windows","4h":"hourly/4h windows","strikes":"hourly strikes"}).fillna("noon, daily"); D.loc[(D.coin=="btc")&D.kind.isin(["5m","15m"]),"grp"]="btc "+D.kind
print(f"{len(D)} offers {100*m0:.0f}c+ under our price")
for g0,x in D.groupby("grp"):
    print(g0)
    for w,g in x.groupby("who"): print(f"   {w:16s} {len(g):4d} | under our price {100*g.ed.mean():4.1f}c, spread {100*g.spread.median():4.1f}c | 5 s {s(g.m5,g['T'])} | 1 min {s(g.m60,g['T'])} | 5 min {s(g.m300,g['T'])} | end {s(g.end,g['T'])}")
