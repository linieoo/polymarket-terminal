import noonseq as s, sys
A=s.load(); E=dict(y_take=0.); show=lambda nm,**k:s.show(nm,A,**{**E,**k})
G={"size":[(f"${u} an order, side up to {n}, exposure ${4*u}",dict(usd=float(u),side_cap=float(n),cap=4.*u,day_cap=1e9)) for u in (20,50,100,250) for n in (1,2,5)],
"margins":[(f"buy {100*a:.0f}c, bid {100*b:.0f}c",dict(m_buy=a,m_bid=b,side_cap=2.)) for a,b in ((.03,.03),(.03,.05),(.04,.04),(.04,.05),(.04,.07),(.05,.05),(.06,.06),(.08,.08))],
"price":[(f"buys at {100*a:.0f}-{100*b:.0f}c",dict(m_bid=1,q0=a,q1=b)) for a,b in ((.05,.2),(.2,.4),(.4,.6),(.6,.8),(.8,.95))]+[(f"bids at {100*a:.0f}-{100*b:.0f}c",dict(m_buy=1,b0=a,b1=b)) for a,b in ((.05,.2),(.2,.4),(.4,.6),(.6,.8),(.8,.95))],
"coin":[(c,dict(coins=(c,))) for c in ("btc","eth")]+[("5-720 min",dict(lo=5.)),("15-180 min",dict(hi=180.)),("180-720 min",dict(lo=180.)),("360-720 min",dict(lo=360.)),("sell until 10 min before",dict(sell_until=10.)),("nobody sells to us first: half the sizes",dict(share=.5)),("a quarter",dict(share=.25)),("bids only filled 2 ticks through",dict(strict=.014)),("bid again after 5 min",dict(gap_bid=300.)),("buy again after 5 min",dict(gap_buy=300.)),("up to 10 buys",dict(nbuy=10))]}
for g in sys.argv[1].split(","):
    print("==",g)
    for nm,k in G[g]: show(nm,**k)
