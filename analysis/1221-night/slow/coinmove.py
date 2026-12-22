"""Live buys of all v bots by how the gap came about in the 5 s before (tape): share of the ask's fall and of our own price's rise; buys in short windows too. Worth after 1 and 5 minutes without the coin's direction; plain at the end.  coinmove.py"""
import gzip,json,numpy as np,pandas as pd,tape,lastfix,endval,warnings; warnings.filterwarnings("ignore")
from tape import kind,deltas,end_of,fee
tape.vols(); M=lastfix.fix(tape.load()); W=endval.results(); E,_=endval.ends(M,"result",W); H={}; DL={}
for k,A in M.items(): d=deltas(A[:,0],A[:,1],A[:,2],k); H[k]=np.r_[0,np.cumsum(d[:-1]*np.diff(np.log(A[:,1])))]; DL[k]=d
R=[]
for l in gzip.open("/home/user/audit/d/live/live-slow.jsonl.gz","rt"):
    r=json.loads(l)
    if r["type"]!="fill" or r["side"]!="BUY" or r["slug"] not in M or r.get("liquidity")=="maker": continue
    k=r["slug"]; A=M[k]; t=A[:,0]; ts=r["ts"]/1000; j=np.searchsorted(t,ts-4)-1
    if j<1 or ts-t[j]>10: continue
    y=r["asset"]==r["market_info"]["yes"]; sg=1 if y else -1; p=r["price_u"]/1e6; co,kd=kind(k); fr=fee(co,kd); ask=A[j,5] if y else 1-A[j,3]; fv=A[j,2] if y else 1-A[j,2]
    jj=np.searchsorted(t,ts)-1; h0=H[k][jj]+DL[k][jj]*np.log(float(r['spot'])/A[jj,1])  # the coin's price at the buy itself
    def w(h):
        i=np.searchsorted(t,ts+h)
        if i>=len(t) or t[i]-ts>h+30: return np.nan
        m=(A[i,3]+A[i,5])/2; return (m if y else 1-m)-sg*(H[k][i]-h0)-p-fr*p*(1-p)
    e=E.get(k,A[-1,2])
    def q(h):
        i=np.searchsorted(t,ts+h)
        if i>=len(t) or t[i]-ts>h+30: return np.nan
        m=(A[i,3]+A[i,5])/2; return (m if y else 1-m)-p-fr*p*(1-p)
    R.append((r["bot_id"],k,co,kd,end_of(k),ts,y,p,ask-p,float(r["fair"])-fv,w(60),w(300),q(5),q(60),q(300),(e if y else 1-e)-p-fr*p*(1-p)))
D=pd.DataFrame(R,columns=["bot","slug","coin","kind","T","ts","y","p","fell","rose","m60","m300","p5","p60","p300","plain"]).dropna(subset=["fell"]); D["ev"]=D.slug+D.y.astype(str)+(D.ts//10).astype(int).astype(str); D=D.drop_duplicates("ev")
def s(x,g):
    ok=x.notna(); x=x[ok]; g=g[ok]
    if len(x)<8: return "      -      "
    q=x.groupby(g).agg(["sum","size"]); return f"{100*x.mean():+5.1f} ±{100*np.sqrt(((q['sum']-q['size']*x.mean())**2).sum())/len(x):4.1f}"
D["grp"]=D.kind.map({"5m":"5m","15m":"15m","1h":"hourly/4h windows","4h":"hourly/4h windows","strikes":"hourly strikes"}).fillna("noon, daily"); D["who"]=np.where(D.fell>=.01,np.where(D.fell>=.03,"ask fell 3c+","ask fell 1-2c"),np.where(D.rose>=.01,"only our price rose","neither"))
for g0,x in D.groupby("grp"):
    for w,g in x.groupby("who"): print(f"{g0:18s} {w:20s} {len(g):4d} | 1 min {s(g.m60,g['T'])} | 5 min {s(g.m300,g['T'])} | plain: 5 s {s(g.p5,g['T'])}, 1 min {s(g.p60,g['T'])}, 5 min {s(g.p300,g['T'])}, end {s(g.plain,g['T'])}")
