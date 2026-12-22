import noonsim as n, sys
for u in (20.,50.,100.,250.):
    P=n.slopes(n.trades(usd=u)); n.show(f"${u:.0f} an order, limit ${4*u:.0f}/1%",n.sim(P,4*u))
