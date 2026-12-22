"""Kalshi's 15-minute windows as second opinion on Polymarket's: same window, same coin, same kind of settlement. Kalshi's price = its last trades before ours.
k15.py xrp|sol|eth [seconds back]"""
import sys,glob,io,csv; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, zstandard, warnings; warnings.filterwarnings("ignore")
from vsize import buys
coin=sys.argv[1]; back=float(sys.argv[2]) if len(sys.argv)>2 else 20.; ser={"btc":"KXBTC15M","eth":"KXETH15M","sol":"KXSOL15M","xrp":"KXXRP15M"}[coin]
def kload():
    M={}; T=[]
    for f in sorted(glob.glob(f"/home/user/audit/d/hist2/out/k-{ser}-*.csv.zst")):
        nm={}
        for r in csv.reader(io.StringIO(zstandard.ZstdDecompressor().stream_reader(open(f,"rb")).read().decode())):
            if r[0]=="m": nm[r[1]]=int(r[8])-900; M[int(r[8])-900]=(r[6]=="yes",float(r[9]))
            else: T.append((nm[r[1]],float(r[2]),float(r[3]),float(r[4]),r[5]=="yes"))
    return M,pd.DataFrame(T,columns=["start","ts","p","n","yes"]).sort_values(["start","ts"],kind="stable")
M,K=kload(); K["mid"]=np.where(K.yes,K.p-.005,K.p+.005); print(ser,len(M),"windows",len(K),"trades, contracts a window",round(np.mean([v[1] for v in M.values()]))); KG={s:(g.ts.values,g.mid.values,g.n.values,g.yes.values) for s,g in K.groupby("start")}
def kprice(start,ts,lag):
    """average of the last Kalshi trades before ts - lag: newest seconds count most"""
    out=np.full(len(ts),np.nan); age=out.copy()
    for i,(s,t) in enumerate(zip(start,ts)):
        g=KG.get(int(s)); 
        if g is None: continue
        b=np.searchsorted(g[0],t-lag); a=np.searchsorted(g[0],t-lag-back)
        if b<=a: continue
        w=np.exp(-(t-lag-g[0][a:b])/3)*np.minimum(g[2][a:b],200); out[i]=(w*g[1][a:b]).sum()/w.sum(); age[i]=t-g[0][b-1]
    return out,age
def tst(y,k): w=y.groupby(k).agg(["sum","size"]); m=y.mean(); return f"{100*m:+.1f}c (t {m/(np.sqrt(((w['sum']-w['size']*m)**2).sum())/len(y)):+.1f}, {len(y)})" if len(y)>9 else "few"
A5=pd.read_pickle(f"w15b-{coin}.pkl"); fr=.05 if coin=="btc" else .01
win=pd.Series({k:v[0] for k,v in M.items()}); A=A5[0]; w=A.drop_duplicates("market").set_index("market"); up=np.where(w.yes,w.won,1-w.won); j=w.index.isin(win.index); print("same winner on both exchanges",round((up[j]==win.reindex(w.index[j]).values).mean(),4),"of",j.sum(),"windows")
for lag,A in ((1,A5[0]),(3,A5[1])):
    J=A[A.market.isin(win.index)&(A.left>=1)&(A.q>=.06)&(A.q<=.94)].copy(); J["pk"],J["age"]=kprice(J.market.values,J.ts.values.astype(float),lag); J=J.dropna(subset=["pk"]); J["fk"]=np.where(J.yes,J.pk,1-J.pk); J["g"]=J.f-J.q; J["gk"]=J.fk-J.q; J["y"]=J.ret-.9*(J.ret-J.hret)+fr*J.q*(1-J.q); fe=fr*J.q*(1-J.q)
    print(f"-- prices {lag} s old: {len(J)} trades, {J.market.nunique()} windows, Kalshi's last trade {J.age.median():.1f} s old | gap sd: ours {100*J.g.std():.1f}c, Kalshi's {100*J.gk.std():.1f}c, ours against Kalshi's {100*(J.f-J.fk).std():.1f}c")
    for cols in (["g"],["gk"],["g","gk"]):
        X=np.c_[np.ones(len(J)),J[cols].values]; I=np.linalg.inv(X.T@X); be=I@(X.T@J.y.values); e=J.y.values-X@be; S=pd.DataFrame(X*e[:,None]).groupby(J.market.values).sum().values; V=I@(S.T@S)@I; print("   result on",", ".join(f"{n} {b:+.2f}±{s:.2f}" for n,b,s in zip(["flat","our gap" if "g" in cols else "Kalshi's gap","Kalshi's gap"],be,np.sqrt(np.diag(V)))))
    for nm,ed in (("ours",J.g-fe),("Kalshi's",J.gk-fe),("both agree",np.minimum(J.g,J.gk)-fe)):
        for m in (.02,.03,.05):
            P=buys(J.assign(edge=ed),gap=60,nmax=5,l0=1.5,l1=14.5,q0=.1,q1=.9,m=m); y=P.y-fr*P.q*(1-P.q); print(f"   {nm:10s} {100*m:.0f}c+: held {tst(y,P.market)}, raw {100*P.ret.mean():+.1f}c, price {P.q.mean():.2f}")
    F=J.copy(); F["q2"]=1-F.q+.01; F["fk2"]=1-F.fk; F["f2"]=1-F.f
    for nm,c in (("ours","f2"),("Kalshi's","fk2")):
        B=F.copy(); B["ed"]=B[c]-B.q2-fr*B.q2*(1-B.q2); B["r2"]=1-B.won-B.q2-fr*B.q2*(1-B.q2); B["y2"]=B.r2+.9*(B.ret-B.hret); B["q"]=B.q2; B["edge"]=B.ed; B["yes"]=~B.yes.astype(bool); P=buys(B,gap=60,nmax=5,l0=1.5,l1=14.5,q0=.1,q1=.9,m=.03); print(f"   against the taker (1c spread), {nm:8s} 3c+: held {tst(P.y2,P.market)}")
