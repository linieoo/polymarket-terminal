"""The live bots' buys in slower markets: was the offer already there at the tape's look before (old) or had it just opened (new)? What it was worth 5 min later and at the end, without the coin's direction.  fleeting.py"""
import gzip,json,collections,numpy as np,pandas as pd,tape,lastfix,endval,warnings; warnings.filterwarnings("ignore")
from tape import kind,deltas,end_of,fee
tape.vols(); M={k:v for k,v in tape.load().items() if kind(k)[1] not in("5m","15m")}; W=endval.results(); E,_=endval.ends(M,"result",W); H={}; DL={}
for k,A in M.items(): d=deltas(A[:,0],A[:,1],A[:,2],k); H[k]=np.r_[0,np.cumsum(d[:-1]*np.diff(np.log(A[:,1])))]; DL[k]=d
R=[]
for l in gzip.open("/home/user/audit/d/live/live-slow.jsonl.gz","rt"):
    r=json.loads(l)
    if r["type"]!="fill" or r["side"]!="BUY" or r["slug"] not in M or r.get("liquidity")=="maker": continue
    k=r["slug"]; A=M[k]; t=A[:,0]; ts=r["ts"]/1000; j=np.searchsorted(t,ts-.3)-1
    if j<1 or ts-t[j]>8: continue
    y=r["asset"]==r["market_info"]["yes"]; sg=1 if y else -1; p=r["price_u"]/1e6; co,kd=kind(k); fr=fee(co,kd); ask=A[j,5] if y else 1-A[j,3]; fv=A[j,2] if y else 1-A[j,2]; age="old" if np.isfinite(ask) and ask<=p+.005 else "new"
    jj=np.searchsorted(t,ts)-1; h0=H[k][jj]+DL[k][jj]*np.log(float(r['spot'])/A[jj,1])  # the coin's price at the buy itself
    def w(h):
        i=np.searchsorted(t,ts+h)
        if i>=len(t) or t[i]-ts>h+30: return np.nan
        m=(A[i,3]+A[i,5])/2; return (m if y else 1-m)-sg*(H[k][i]-h0)-p-fr*p*(1-p)
    e=E.get(k,A[-1,2]); R.append((r["bot_id"],k,kd,end_of(k),ts,y,p,p*r["size_u"]/1e6,age,float(r["fair"])-p,w(5),w(60),w(300),(e if y else 1-e)-sg*(H[k][-1]-h0)-p-fr*p*(1-p),(e if y else 1-e)-p-fr*p*(1-p)))
D=pd.DataFrame(R,columns=["bot","slug","kind","T","ts","y","p","usd","age","edge","m5","m60","m300","end","plain"]); D["ev"]=D.slug+D.y.astype(str)+(D.ts//20).astype(int).astype(str)
def s(x,g):
    ok=x.notna(); x=x[ok]; g=g[ok]
    if len(x)<5: return "      -     "
    a=x.groupby(g).agg(["sum","size"]); return f"{100*x.mean():+5.1f}c ±{100*np.sqrt(((a['sum']-a['size']*x.mean())**2).sum())/len(x):4.1f}"
U=D[D.bot.isin(["v17","v19","v22","v25","v9","v15","v21"])].drop_duplicates("ev"); print("different buys (one a market, side and 20 s):",len(U))
for a,g in U.groupby("age"): print(f"{a}: {len(g):3d} buys, ${g.usd.sum():6.0f}, under our price {100*g.edge.mean():.1f}c | 5 s {s(g.m5,g['T'])} | 1 min {s(g.m60,g['T'])} | 5 min {s(g.m300,g['T'])} | end {s(g.end,g['T'])} | plain {s(g.plain,g['T'])}")
for (kd,a),g in U.groupby(["kind","age"]): print(f"  {kd:8s} {a}: {len(g):3d} | 5 s {s(g.m5,g['T'])} | 1 min {s(g.m60,g['T'])} | 5 min {s(g.m300,g['T'])} | end {s(g.end,g['T'])}")
