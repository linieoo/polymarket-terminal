import noonseq as s
A=s.load(); B=dict(y_take=0.)
for nm,k in ((f"{n0}{n1}",{**B,**k0,**k1}) for n0,k0 in (("$20, side 1, ",dict(side_cap=1.)),("$20, side 2, ",dict(side_cap=2.)),("$50, side 1, ",dict(side_cap=1.,usd=50.,cap=200.,day_cap=1e9)),("old exits +2c, side 5, ",dict(y_take=.02))) for n1,k1 in (("at the signal",{}),("next trade if still good",dict(late=2.)),("next trade, any price",dict(late=2.,late_any=1)))): s.show(nm,A,**k)
