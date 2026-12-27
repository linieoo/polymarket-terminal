"""How far may the price have fallen since the expert's buy? Experts and just anybody, by the difference to the price they paid."""
import sys; sys.path.insert(0,"/home/user/lead"); sys.path.insert(0,"/home/user/ad/analysis/1227-follow")
from run21 import *
s=pd.read_pickle("/home/user/spec/r/sig.pkl"); s=s[s.won.notna()].copy(); s["cat"]=s.ev.map(e.cat); s["k"]=K(s); s["at0"]=s.ts; s["ON"]=s.n
for c in ("c_f","fee_f","ts_f","stake","pn","own"): s[c]=0.
P=[-1,-.2,-.1,-.05,-.02,.0001,.031]
def table(name,x,opp):
    f=fills(x.sort_values("ts"),30,86400,.03,20.,200.,whole=False,opp=opp); f=f[f.stake>=1].copy(); f["gap"]=f.c_f-f.c; f["part"]=f.c_f/f.c; d=sold(f,hours=48,target=.1); print(name,len(f),"buys")
    for col,cuts in (("gap",P),("part",[0,.5,.7,.85,.95,1.0001,3])):
        for (k,g),(k2,h) in zip(f.groupby(pd.cut(f[col],cuts),observed=True),d.groupby(pd.cut(d[col],cuts),observed=True)):
            q=g.groupby("ev").pn.sum(); z=h.groupby("ev").pn.sum(); sh=g.stake/g.c_f; print(f"   {col:4s} {str(k):16s} {len(g):6d} they {g.c.mean():.2f} we {g.c_f.mean():.2f}, {((g.ts_f-g.ts)/3600).median():4.1f} h later: held {100*g.pn.sum()/g.stake.sum():+6.1f}% = {100*g.pn.sum()/sh.sum():+5.1f}c (t {q.mean()/q.std()*len(q)**.5:+.1f})   10c up or 48 h {100*h.pn.sum()/h.stake.sum():+6.1f}% (t {z.mean()/z.std()*len(z)**.5:+.1f})")
if __name__=="__main__":
    table("experts (2+, 10+)",s[(s.skill>=2)&(s.n>=10)],True)
    table("skill 1.25 to 2, 10+",s[(s.skill>=1.25)&(s.skill<2)&(s.n>=10)],True)
    table("anybody (skill under 1)",s[(s.skill<1)].sample(80000,random_state=5),False)
