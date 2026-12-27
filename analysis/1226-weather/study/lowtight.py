"""lows on real offers, only events whose book is tight (sum of all offers), our plain mix against the learned one.  DAYFILE=... lowtight.py kind"""
import io,contextlib,sys,os
with contextlib.redirect_stdout(io.StringIO()): exec(open("lowmoney.py").read().split('if __name__')[0])
sa=a.sum(1); st_=D.st.values; print(os.environ.get("DAYFILE","day.pkl"),"sum of offers: quantiles",np.quantile(sa,[.1,.25,.5,.75,.9]).round(2)); T=pd.Series(sa).groupby(st_).median().sort_values(); print("tightest:",T.head(12).round(2).to_dict())
keep=P.copy()
for nm,g in (("offers < 1.35",sa<1.35),("1.35-1.8",(sa>=1.35)&(sa<1.8)),("1.8-3",(sa>=1.8)&(sa<3)),("3+",sa>=3)):
    for k in ("ours alone","apart","bid+ask/4+ours"):
        p=np.where(g[:,None],keep[k],np.nan); s=f"{nm:14s} {k:15s}"
        for h0,h1 in ((-36,-24),(-24,-12),(-12,0),(0,9)):
            L=bets(p,.05,h0,h1); s+=f" | {h0}..{h1}: "+(f"{len(L)} bets" if len(L)<8 else f"{len(L):3d} bets paid {L.c.mean():.2f} said {L.p.mean():.2f} won {L.won.mean():.2f} {100*L.e.mean():+5.1f}c (se {100*L.e.std()/len(L)**.5:.1f})")
        print(s)
