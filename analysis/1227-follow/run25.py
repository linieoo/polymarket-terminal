"""The rule with a limit on how far the price may have fallen (at most 10c under the expert's), experts and just anybody."""
import sys; sys.path.insert(0,"/home/user/lead"); sys.path.insert(0,"/home/user/ad/analysis/1227-follow")
from run21 import *
s=pd.read_pickle("/home/user/spec/r/sig.pkl"); s=s[s.won.notna()].copy(); s["cat"]=s.ev.map(e.cat); s["k"]=K(s); s["at0"]=s.ts; s["ON"]=s.n
for c in ("c_f","fee_f","ts_f","stake","pn","own"): s[c]=0.
def one_(name,f):
    out=[]
    for lab,r in (("held",f),("24 h",sold(f,hours=24)),("10c or 48 h",sold(f,hours=48,target=.1))): q=r.groupby("ev").pn.sum(); out.append(f"{lab} {100*r.pn.sum()/r.stake.sum():+5.1f}% (t {q.mean()/q.std()*len(q)**.5:+.1f})")
    print(f"  {name:34s} {len(f):6d} buys: "+", ".join(out))
for name,x,opp in (("experts",s[(s.skill>=2)&(s.n>=10)],True),("skill 1.25 to 2",s[(s.skill>=1.25)&(s.skill<2)&(s.n>=10)],True),("anybody (skill under 1)",s[s.skill<1].sample(80000,random_state=5),False)):
    f=fills(x.sort_values("ts"),30,86400,.03,20.,200.,whole=False,opp=opp); f=f[f.stake>=1]; one_(name+", any price",f); one_("   at most 10c fallen",f[f.c_f>f.c-.1]); one_("   further",f[f.c_f<=f.c-.1])
