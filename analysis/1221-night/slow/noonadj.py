"""The calm noon bot (v16: buys 4c under, bids 5c under, limit sale 2c over, one $20 order a side) with LAM of the usual gap of the last W seconds taken out of our price. noonadj.py W LAM signal|late [m_buy m_bid]"""
import sys, numpy as np, noonseq as s, adjb
W=float(sys.argv[1]); lam=float(sys.argv[2]); late=2. if sys.argv[3]=="late" else 0.; mb=float(sys.argv[4]) if len(sys.argv)>4 else .04; mr=float(sys.argv[5]) if len(sys.argv)>5 else .05
A=s.load(); 
if lam: A=A.copy(); A["f"]=A.f-lam*np.nan_to_num(adjb.base(A,W))
R,n,usd,held=s.run(A,m_buy=mb,m_bid=mr,y_lim=.02,y_take=0.,side_cap=1.,nbuy=10,gap_buy=300,late=late); r=R.raw; d=len(R); f=r-.9*R.h; h=d//2
print(f"W {W:5.0f} less {lam:.1f} buys {100*mb:.0f}c bids {100*mr:.0f}c {'late  ' if late else 'signal'}: ${(usd[0]+usd[1])/d:5.0f}/day in ({n[0]/d:.0f} buys {n[1]/d:.0f} bids) | plain {r.mean():+6.1f} sd {r.std():3.0f} up {100*(r>0).mean():3.0f}% worst {r.min():5.0f} t {r.mean()/r.std()*d**.5:4.1f} | halves {r.iloc[:h].mean():+.0f} {r.iloc[h:].mean():+.0f} | free t {f.mean()/f.std()*d**.5:4.1f}",flush=True)
