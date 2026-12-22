"""Slower markets: our price less LAM of our usual gap to the market's trades of the last W seconds; plain profit of the calm rule ($20, one order a side) by kind.  seqadj.py W LAM signal|late [M_BUY] [Y_TAKE]"""
import sys, pickle, numpy as np, pandas as pd, noonseq as s, adjb, warnings; warnings.filterwarnings("ignore")
W=float(sys.argv[1]); lam=float(sys.argv[2]); late=2. if sys.argv[3]=="late" else 0.; m=float(sys.argv[4])/100 if len(sys.argv)>4 else .04; yt=float(sys.argv[5])/100 if len(sys.argv)>5 else 0.; usd=float(sys.argv[6]) if len(sys.argv)>6 else 20.
o=[]
for kind,c,A,kw in pickle.load(open("seqtab.pkl","rb")):
    if lam: A=A.copy(); A["f"]=A.f-lam*np.nan_to_num(adjb.base(A,W))
    R,n,u,held=s.run(A,coins=(c,),cap=1e9,day_cap=1e9,m_bid=1,y_lim=1.,y_take=yt,usd=usd,side_cap=1.,late=late,m_buy=m,**kw); R["kind"]=kind; R["usd"]=0.; R.iloc[0,R.columns.get_loc("usd")]=u[0]; R["d"]=pd.to_datetime(R.index,unit="s").floor("D"); R.attrs={}; o.append(R)
P=pd.concat(o); full=pd.date_range("2026-09-17","2026-12-20"); D=P.groupby("d").raw.sum().reindex(full,fill_value=0.); q=P.groupby("kind").raw.sum(); nd={"hourly strikes":9}
print(f"W {W:5.0f} s, less {lam:.1f}, {'late  ' if late else 'signal'} {100*m:.0f}c sell {100*yt:+.0f}c ${usd:.0f}: ${P.usd.sum()/95:5.0f}/day in | {D.mean():+6.1f}/day sd {D.std():3.0f} up {100*(D>0).mean():3.0f}% worst {D.min():5.0f} t {D.mean()/D.std()*95**.5:4.1f} | since 18 Nov {D['2026-11-18':].mean():+6.1f} sd {D['2026-11-18':].std():3.0f} | "+" ".join(f"{k} {v/nd.get(k,95):+.1f}" for k,v in q.items()),flush=True)
