"""What real takers got tonight in the markets of the slow bots, against what our bots got.  compare.py tonight-*.json.gz [short-*.json.gz]
Our price at a trade: the tape's fair price of the look before it, moved with Binance's price of the second before the trade."""
import sys, gzip, json, collections, bisect, numpy as np, pandas as pd, tape, tapeadj, warnings; warnings.filterwarnings("ignore")
from tape import kind, fee, deltas, end_of
from calm2 import later
day=pd.Timestamp("2026-12-22",tz="UTC").timestamp(); START={"v17":"0740","v17b":"0740","v18":"0836","v18b":"0836","v18c":"0910","v19":"0910","v19b":"0910","v20":"0910","v9":"0411","v9b":"0411","v10":"0411","v16":"0727","v8":"0411","v22":"0955","v21":"0955","v25":"1010"}
hm=lambda s: day+int(s[:2])*3600+int(s[2:])*60
def load(files):
    MK=[]; SEC={}
    for f in files:
        J=json.load(gzip.open(f,"rt")); MK+=J["markets"]
        for c,x in (J.get("sec") or {}).items(): k=np.array(sorted(map(int,x))); SEC[c]=(k,np.array([x[str(i)] for i in k]))
    return MK,SEC
def table(MK,SEC,M,lam=0.):
    N=tapeadj.adjust(M,lam) if lam else M; R=[]
    for m in MK:
        s=m["slug"]
        if s not in N or not m["trades"]: continue
        A=N[s]; t,S,f=A[:,0],A[:,1],A[:,2]; co,kd=kind(s); dl=deltas(M[s][:,0],M[s][:,1],M[s][:,2],s); fr=fee(co,kd); T=end_of(s); seen=set(); k,px=SEC[co]
        pr=json.loads(m["prices"]) if isinstance(m["prices"],str) else m["prices"]; win=float(pr[0]) if m.get("closed") and pr and set(map(float,pr))=={0.,1.} else np.nan
        for ts,out,side,p,z,w in sorted(m["trades"],key=lambda x:x[0]):
            p,z=float(p),float(z); j=np.searchsorted(t,ts,side="right")-1
            if j<0 or ts-t[j]>12: continue
            i=np.searchsorted(k,ts-1); s1=px[min(i,len(px)-1)]; yes=(out in("Yes","Up"))==(side=="BUY"); q=p if side=="BUY" else 1-p; fy=min(max(f[j]+dl[j]*np.log(s1/S[j]),.001),.999); fv=fy if yes else 1-fy; R.append((s,co,kd,T,ts,yes,q,z,fv,fr*q*(1-q),dl[j],s1,win,w,(T-ts)/60))
    return pd.DataFrame(R,columns=["slug","coin","kind","T","ts","yes","q","size","f","fee","dyes","S","win","wallet","left"]).sort_values("ts",kind="stable").reset_index(drop=True)
LIM={"5m":(1.7,4.8),"1h":(4,50),"4h":(8,180),"15m":(1.5,13),"strikes":(4,114),"noon":(15,180),"daily":(15,180),"1d":(15,180)}
def rule(A,M,m,x,late,frm,usd=20.):
    """The calm rule on the takers' trades since ``frm``: plain and direction-free profit at the last price of the tape (or the result)"""
    A=A[A.ts>=frm]; q,f,fe=A.q.values,A.f.values,A.fee.values; lo=A.kind.map(lambda k:LIM[k][0]).values; hi=A.kind.map(lambda k:LIM[k][1]).values; en=(f-q-fe>=m-1e-9)&(A.left.values>=lo)&(A.left.values<=hi)&(q>=.15)&(q<=.95); ex=(f-q-fe>=x)&(A.left.values>=1)
    if late: en&=later(A.slug.values,A.yes.values,A.ts.values,en,2.); ex&=later(A.slug.values,A.yes.values,A.ts.values,ex,2.)
    pos={}; last={}; R=collections.defaultdict(lambda:[0,0.,0.,0.])
    for i in np.nonzero(en|ex)[0]:
        r=A.iloc[i]; k=r.slug
        if ex[i]:
            p=pos.get((k,not r.yes))
            if p and p[0]>1e-6: z=min(p[0],r["size"]); c=p[1]*z/p[0]; R[k][2]+=z*(1-r.q-r.fee)-c; p[0]-=z; p[1]-=c; continue
        if en[i] and r.ts>=last.get(k,-1e12)+300:
            p=pos.setdefault((k,bool(r.yes)),[0.,0.]); z=min((usd-p[1])/r.q,r["size"])
            if z*r.q<1: continue
            p[0]+=z; p[1]+=z*(r.q+r.fee); last[k]=r.ts; R[k][0]+=1; R[k][1]+=z*r.q
    W=A.drop_duplicates("slug").set_index("slug").win
    for (k,y),p in pos.items():
        if p[0]>1e-6: v=W[k]; v=M[k][-1,2] if not np.isfinite(v) else v; R[k][2]+=p[0]*(v if y else 1-v)-p[1]
    return pd.DataFrame([(k,*v[:3]) for k,v in R.items()],columns=["slug","buys","put","raw"])
def bots():
    F=[r for r in map(json.loads,gzip.open("/home/user/audit/d/live/live-slow.jsonl.gz","rt")) if r["type"]=="fill"]; return pd.DataFrame([(r["bot_id"],r["slug"],r["ts"]/1000,r["asset"]==r["market_info"]["yes"],r["side"]=="BUY",r["price_u"]/1e6,r["size_u"]/1e6,r.get("liquidity")) for r in F],columns=["bot","slug","ts","yes","buy","p","n","liq"])
if __name__=="__main__":
    tape.vols(); M=tape.load(); MK,SEC=load(sys.argv[1:]); A=table(MK,SEC,M); B=bots(); a,b=A.ts.min(),A.ts.max(); print(len(A),"trades in",A.slug.nunique(),"markets",pd.to_datetime(a,unit="s"),"-",pd.to_datetime(b,unit="s"))
    A["edge"]=A.f-A.q-A.fee; A["usd"]=A.q*A["size"]; ok=(A.q>=.15)&(A.q<=.95)&(A.left>=A.kind.map(lambda k:LIM[k][0]))&(A.left<=A.kind.map(lambda k:LIM[k][1]))
    for kd,g in A[ok].groupby("kind"): print(f"{kd:8s} takers $ {g.usd.sum():9,.0f} | "+" | ".join(f"{int(100*lo)}c+: {(g.edge>=lo).sum():4d} buys ${g.usd[g.edge>=lo].sum():7,.0f}" for lo in (.02,.03,.04,.06)))
    buys=B[B.buy]; near=collections.defaultdict(list)
    for r in buys.itertuples(): near[r.slug,r.yes].append((r.ts,r.bot))
    G=A[ok&(A.edge>=.04)&(A.ts>=hm("0740"))&~A.kind.isin(["5m","15m"])]; G=G.assign(got=[any(-15<=t-r.ts<=6 for t,bt in near.get((r.slug,r.yes),[]) if bt in("v17","v17b","v9","v9b")) for r in G.itertuples()]); g=G.groupby(["slug","yes",(G.ts//60)]).agg(usd=("usd","sum"),got=("got","max"),n=("usd","size")); print(f"bargains of 4c+ since 07:40 (one a market, side and minute): {len(g)}, of them bought by v17 or v9 within seconds: {int(g.got.sum())} ({100*g.got.mean():.0f}%), in dollars ${g.usd[g.got].sum():,.0f} of ${g.usd.sum():,.0f}")
    for bt,lam,m,x,kinds in (("v17",0.,.04,-.01,("1h","4h","strikes","noon")),("v19",.5,.03,-.01,("1h","4h","strikes","noon")),("v22",.5,.02,-.01,("1h","4h","strikes","noon")),("v25",1.,.02,0.,("1h","4h","strikes","noon")),("v18",0.,.04,-.01,("15m",)),("v18c",1.,.04,-.01,("15m",)),("v20",1.,.04,-.01,("5m",))):
        D=table(MK,SEC,M,lam); D=D[D.kind.isin(kinds)&~((D.kind=="15m")&(D.coin=="btc"))]; f0=hm(START[bt]); o=[]
        for frm,nm in ((a,"all night"),(f0,f"since {START[bt]}")):
            for l in (0,1): R=rule(D,M,m,x,l,frm); o.append(f"{nm} {'late ' if l else 'first'} {R.buys.sum():3.0f} buys ${R.put.sum():5.0f} {R.raw.sum():+6.1f}")
        L=B[(B.bot==bt)&(B.ts>=f0)&(B.ts<=b)&B.slug.isin(D.slug.unique())]; pl=0.; W={m_["slug"]:m_ for m_ in MK}
        cash=(L.p*L.n*np.where(L.buy,-1,1)).sum(); left=L.assign(s=L.n*np.where(L.buy,1,-1)).groupby(["slug","yes"]).s.sum()
        for (k,y),n in left.items():
            if n>1e-6: v=D[D.slug==k].win.iloc[0]; v=M[k][-1,2] if not np.isfinite(v) else v; pl+=n*(v if y else 1-v)
        print(f"{bt:5s} on real trades: "+" | ".join(o)+f" || the live bot: {L.buy.sum():3d} buys ${(L.p*L.n)[L.buy].sum():5.0f} {cash+pl:+6.1f}",flush=True)
