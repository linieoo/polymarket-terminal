"""The calm rule in the 5-minute windows of ETH, SOL, XRP: takers' trades 17-21 December (all three), XRP also 27 Nov - 17 Dec; hedge at the coin's price right after the trade.  seq5.py COIN"""
import sys, glob, os; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, hist, fix15, altz, noonseq as s, warnings; warnings.filterwarnings("ignore")
c=sys.argv[1]; STEP=300; fn=f"w5-{c}.pkl"
def raw():
    D="/home/user/audit/d"; o=[]
    a=sorted(glob.glob(f"{D}/alt5/out/alt-{c}-5m-*.csv.zst"))
    if a:
        x=pd.concat([altz.z_(f) for f in a],ignore_index=True); k=x.dropna(subset=["k"]).drop_duplicates("start").set_index("start")[["k","final"]].astype(float); x=x[x.start.isin(k.index)]; w=(k.final>=k.k).astype(float); o.append(pd.DataFrame({"market":x.start,"ts":x.ts.astype(int),"yes":(x.outcome=="Up")==(x.side.str[0]=="B"),"q":np.where(x.side.str[0]=="B",x.price,1-x.price),"size":x["size"],"win":w.reindex(x.start).values}))
    x=pd.concat([altz.z_(f) for f in sorted(glob.glob(f"{D}/alts/wt-{c}-*.csv.zst"))],ignore_index=True); cl=pd.concat([altz.z_(f) for f in sorted(glob.glob(f"{D}/alts/cl-{c}-twap_60s-*.csv.zst"))]).drop_duplicates("time").set_index("time").price; st=np.unique(x.start); w=pd.Series((cl.reindex(st+STEP).values>=cl.reindex(st).values).astype(float),index=st); w[cl.reindex(st).isna().values|cl.reindex(st+STEP).isna().values]=np.nan
    if o: st0=o[0].market.max(); x=x[x.start>st0]
    # wt files: p is the price of the side that was bought when up_buy=1 (Up), else the price paid for Down
    o.append(pd.DataFrame({"market":x.start,"ts":x.ts.astype(int),"yes":x.up_buy>0,"q":x.p,"size":x["size"],"win":w.reindex(x.start).values})); return pd.concat(o,ignore_index=True).dropna()
if not os.path.exists(fn):
    G=fix15.Fix15(c,cut="2026-11-27",step=STEP,lefts=[1.5,2,3,4,4.9]); print("scales",dict(zip(G.lefts,G.sc.round(2)))); T=raw(); X=G.X; T=T[(T.market>X.s0+200)&(T.market+STEP<X.end-60)]; ix=np.unique(T.market); A=lambda t:np.mean([X(t-j) for j in range(1,61)],axis=0); M=pd.DataFrame({"win":T.groupby("market").win.first().reindex(ix).values,"T":ix+STEP-40,"lo":A(ix),"hi":np.inf},index=ix); fin=A(ix+STEP); print("winner agrees with Binance",round(((fin>=M.lo)==(M.win>0)).mean(),4),len(M),"windows"); T=T[(T.ts>=T.market+5)&(T.ts<T.market+STEP-100)].drop(columns="win").sort_values("ts",kind="stable").reset_index(drop=True); L=[hist.join(G,M[["lo","hi","T","win"]],T.copy(),l) for l in (0,1,3)]; pd.to_pickle(L,fn)
L=pd.read_pickle(fn); J=L[0].f.values-L[1].f.values; T1=pd.Timestamp("2026-12-14 15:00").timestamp(); D={}
# sanity: do the prices of the trades agree with our fair price?
z=L[1]; print(c,"trades",len(z),"$/day",round((z.q*z["size"]).sum()/((z.ts.max()-z.ts.min())/86400)),"median |q - fair|",round((z.q-z.f).abs().median(),4),"won - price",round((z.won-z.q).mean(),4))
for k,age in ((1,1),(2,3)):
    A=L[k].copy(); A["coin"]=c; A["H"]=A.ret-(A.hret+np.nan_to_num(J)); A["dyes"]=0.; A["T"]=A["T"].astype(int); A["yes"]=A.yes.astype(bool); A["o"]=L[3-k].f.values; D[age]=A.sort_values("ts",kind="stable").reset_index(drop=True)
B=dict(gap_buy=60.,q0=.15,q1=.95,y_take=-.01,side_cap=1.,nbuy=10,cap=1e9,day_cap=1e9,m_bid=1,y_lim=1.,sell_until=.5,lo=1.,hi=5.,coins=(c,))
def show(nm,age,both=False,late=0.,**k):
    A=D[age]; m=k.get("m_buy",.04); blk=(np.minimum(A.f,A.o)-A.q-.01*A.q*(1-A.q)<m).values if both else None; o=[]
    for new in (0,1):
        z=((A.ts>=T1) if new else (A.ts<T1)).values
        if z.sum()<100: o.append("-"); continue
        X=A[z].reset_index(drop=True); R,n,usd,held=s.run(X,block=None if blk is None else blk[z],late=late,**{**B,**k}); d=X.market.nunique()/288; ff=R.raw-.9*R.h; g=R.raw.groupby(R.index//86400).sum(); o.append(f"{n[0]/d:4.0f} buys ${usd[0]/d:5.0f}/day free {ff.sum()/d:+6.1f} (t {ff.mean()/ff.std()*len(ff)**.5:+.1f}) = {100*ff.sum()/max(usd[0],1):+5.1f}% raw {R.raw.sum()/d:+6.1f}, up {(g>0).sum():2d} of {len(g):2d}")
    print(f"{c} {nm:32s} | before {o[0]} | since {o[1]}",flush=True)
show("1 s old",1); show("3 s old",3); show("1 s old, next trade 2+ s later",1,late=2.); show("cheap at 1 s and 3 s",1,both=True); show("cheap at both, next trade",1,both=True,late=2.); show("both, 6c",1,both=True,m_buy=.06)
