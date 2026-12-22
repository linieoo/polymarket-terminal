import noonseq as s, sys
A=s.load(); show=lambda nm,**k:s.show(nm,A,**k)
B=dict(); G={"exits":[(f"limit +{100*a:.0f}c, bid from {100*b:+.0f}c" if a<1 and b<1 else (f"only bid from {100*b:+.0f}c" if a>=1 and b<1 else (f"only limit +{100*a:.0f}c" if a<1 else "held to the end")),dict(y_lim=a,y_take=b)) for a,b in ((.02,.02),(.01,.01),(0.,0.),(.02,0.),(.03,0.),(.04,.0),(.03,.03),(.05,.05),(1,0.),(1,.02),(.02,1),(1,1))],
"caps":[(f"a side up to {n:.0f} orders",dict(side_cap=n)) for n in (1,2,3,5,10)]+[(f"exposure ${c}",dict(cap=c)) for c in (20,40,80,160,1e9)],
"margins":[(f"buy {100*a:.0f}c, bid {100*b:.0f}c",dict(m_buy=a,m_bid=b)) for a,b in ((.03,.04),(.04,.04),(.04,.05),(.04,.06),(.05,.05),(.05,.07),(.06,.06),(.08,.08),(1,.05),(.04,1),(1,.04),(1,.07),(.06,1))],
"time":[(f"{a}-{b} min before noon",dict(lo=a,hi=b)) for a,b in ((5,720),(15,180),(60,720),(180,720),(15,360),(360,720))]}
for g in sys.argv[1].split(","):
    print("==",g)
    for nm,k in G[g]: show(nm,**k)
