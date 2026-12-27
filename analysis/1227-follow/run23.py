"""By price: what following pays for experts and for just anybody (the test's trap)."""
import sys; sys.path.insert(0,"/home/user/lead"); sys.path.insert(0,"/home/user/ad/analysis/1227-follow")
from run21 import *
s=pd.read_pickle("/home/user/spec/r/sig.pkl"); s=s[s.won.notna()].copy(); s["cat"]=s.ev.map(e.cat); s["k"]=K(s); s["at0"]=s.ts; s["ON"]=s.n
for c in ("c_f","fee_f","ts_f","stake","pn","own"): s[c]=0.
P=[0,.1,.2,.35,.5,.65,.8,.9,.99]
def table(name,x,opp):
    f=fills(x.sort_values("ts"),30,86400,.03,20.,200.,whole=False,opp=opp); f=f[f.stake>=1]; d=sold(f,hours=48,target=.1); print(name,len(f),"buys")
    for (k,g),(k2,h) in zip(f.groupby(pd.cut(f.c_f,P),observed=True),d.groupby(pd.cut(d.c_f,P),observed=True)):
        q=g.groupby("ev").pn.sum(); z=h.groupby("ev").pn.sum(); cut=1789689600; sh=g.stake/g.c_f; print(f"   {str(k):12s} {len(g):6d}  held {100*g.pn.sum()/g.stake.sum():+6.1f}% = {100*g.pn.sum()/sh.sum():+5.1f}c a share (t {q.mean()/q.std()*len(q)**.5:+.1f}; before {100*g[g.ts<cut].pn.sum()/g[g.ts<cut].stake.sum():+6.1f}%, after {100*g[g.ts>=cut].pn.sum()/g[g.ts>=cut].stake.sum():+6.1f}%)   10c up or 48 h {100*h.pn.sum()/h.stake.sum():+6.1f}% (t {z.mean()/z.std()*len(z)**.5:+.1f})")
if __name__=="__main__":
    table("experts (2+, 10+)",s[(s.skill>=2)&(s.n>=10)],True)
    table("skill 1.25 to 2, 10+",s[(s.skill>=1.25)&(s.skill<2)&(s.n>=10)],True)
    table("anybody (skill under 1)",s[(s.skill<1)].sample(80000,random_state=5),False)
