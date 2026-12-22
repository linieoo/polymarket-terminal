"""Unconditional test of the either-side rule in Bitcoin's 15-minute windows (17-21 Dec): our own recording of the real books once a second, so every cheap offer counts, also those no fast trader wanted.  u15.py [fee]"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, fix15, warnings; warnings.filterwarnings("ignore")
fee=float(sys.argv[1]) if len(sys.argv)>1 else .05
F=pd.read_pickle("/home/user/audit/work/Fall.pkl"); F=F[F.series=="15m"].sort_values("ts").drop_duplicates(["start","ts"]); G=fix15.Fix15("btc",cut="2026-12-10"); X=G.X
F=F.dropna(subset=["a1p","b1p"]); F=F[(F.a1p-F.b1p<=.05)&(F.a1p>F.b1p)&(F.book_age_ms<3000)]; F["t"]=(F.ts//1000).astype(int); F=F[(F.t<X.end-1000)]
A=lambda t:np.mean([X(t-j) for j in range(1,61)],axis=0); st=np.sort(F.start.unique()); st=st[st+900<X.end-60]; F=F[F.start.isin(st)]; K=pd.Series(A(st),st); W=pd.Series(A(st+900)>=K.values,st); F["K"]=F.start.map(K); F["win"]=F.start.map(W); T=F.start.values+860
F["S"]=X(F.t.values-1); F["f"]=G.up(F.t.values,T,F.K.values,F.S.values); F["left"]=(T-F.t)/60
e=1e-4; F["delta"]=(G.up(F.t.values,T,F.K.values,F.S.values*(1+e))-G.up(F.t.values,T,F.K.values,F.S.values*(1-e)))/(2*e)
print("windows",F.start.nunique(),"rows",len(F),"our price minus mid, sd",round((F.f-(F.a1p+F.b1p)/2).std(),4))
fe=lambda p:fee*p*(1-p); R=[]
for s,g in F.groupby("start"):
    t=g.t.values; f=g.f.values; a=g.a1p.values; b=g.b1p.values; S=g.S.values; d=g.delta.values; left=g.left.values; win=bool(g.win.iloc[0])
    for yes in (1,0):
        ask=a if yes else 1-b; bid=b if yes else 1-a; fv=f if yes else 1-f; dl=d if yes else -d; ed=fv-ask-fe(ask); ok=(ed>=.03); run=np.zeros(len(t),int)
        for i in range(len(t)): run[i]=(run[i-1]+1 if i and ok[i-1] and t[i]-t[i-1]<=3 else 1) if ok[i] else 0
        R.append((s,yes,t,ask,bid,fv,dl,ed,run,left,S,win))
def trades(m,wait,late,q0=.2,q1=.9,gap=60,nmax=5):
    out=[]
    for s,yes,t,ask,bid,fv,dl,ed,run,left,S,win in R:
        last=-1e9; n=0
        for i in np.nonzero((ed>=m)&(run>wait)&(ask>=q0)&(ask<=q1)&(left>=1.5)&(left<=14.5))[0]:
            if n>=nmax or t[i]<last+gap: continue
            j=i+late
            if j>=len(t) or t[j]-t[i]>3 or fv[i]-ask[j]-fe(ask[j])<m: 
                if late: out.append((s,yes,t[i],np.nan,*[np.nan]*9)); last=t[i]-gap+2
                continue
            last=t[i]; n+=1; p=ask[j]+fe(ask[j]); k=np.searchsorted(t,t[j]+np.array([1,5,30,300])); k=np.minimum(k,len(t)-1); mid=(ask+bid)/2; h=lambda q:float((dl[j:q]*np.diff(np.log(S[j:q+1]))).sum()); x=np.nonzero((np.arange(len(t))>j)&(bid-fe(bid)>=fv)&(t>=t[j]+1))[0]; x=x[x+1<len(t)]
            if len(x): z=x[0]+1; pnl=bid[z]-fe(bid[z])-p; hd=h(z)
            else: pnl=float(win==bool(yes))-p; hd=h(len(t)-1)
            out.append((s,yes,t[i],ask[j],*(mid[k]-p),*(fv[k]-p),pnl,hd,float(win==bool(yes))-p))
    return pd.DataFrame(out,columns=["s","yes","t","ask","m1","m5","m30","m300","f1","f5","f30","f300","pnl","hd","held"])
def c(x,s):
    ok=x.notna(); x=x[ok]; s=s[ok]; w=x.groupby(s).agg(["sum","size"]); m=x.mean(); return f"{100*m:+.1f}c ({m/(np.sqrt(((w['sum']-w['size']*m)**2).sum())/len(x)):+.1f})"
for m in (.04,.06):
    for wait,late in ((0,0),(0,1),(1,0),(1,1),(3,1),(5,1),(10,1)):
        P=trades(m,wait,late); q=P.dropna(subset=["ask"]); y=q.pnl/q.ask
        if len(q)<20: continue
        b=np.polyfit(q.hd,q.pnl,1)[0]; print(f"{100*m:.0f}c, cheap for {wait}+ s, order {late} s later: {len(q)} buys, still there {len(q)/len(P):.0%} | book middle after 1/5/30/300 s minus paid {c(q.m1,q.s)} {c(q.m5,q.s)} {c(q.m30,q.s)} {c(q.m300,q.s)} | our price {c(q.f1,q.s)} {c(q.f30,q.s)} | sold at fair {c(q.pnl,q.s)} direction-free {c(q.pnl-b*q.hd,q.s)} held {c(q.held,q.s)} | fav {c((q.pnl-b*q.hd)[q.ask>=.5],q.s[q.ask>=.5])} dog {c((q.pnl-b*q.hd)[q.ask<.5],q.s[q.ask<.5])}",flush=True)
