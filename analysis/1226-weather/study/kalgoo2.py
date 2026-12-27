"""more of kalgoo.py: how much weight for Google's news, the fresh rule with it, sides, hours, weeks"""
import sys; sys.argv=["x","same"]
from kalgoo import *
import pickle, os
def usual(half=120):
    fn=f"kg_usual_{half}.npy"
    if os.path.exists(fn): return np.load(fn)
    out=np.full(g.shape,np.nan); t=X.t.values; ev=X.ev.values; st=np.flatnonzero(np.r_[True,ev[1:]!=ev[:-1]]); en=np.r_[st[1:],len(ev)]
    for x,y in zip(st,en):
        m=np.zeros(11); w=0.
        for i in range(x,y):
            if i>x: f_=.5**((t[i]-t[i-1])/60/half); m,w=m*f_+g[i-1]*(1-f_),w*f_+(1-f_)
            if w>0 and t[i]-t[x]>=1800: out[i]=m/w
    np.save(fn,out); return out
U=usual(); fr=lambda s,G,c=0.:1/(1+np.exp(-(lo(q)+s*(g-U)+c*U+G*news)))
def two(nm,F,ok,e0): B=bets(F,ok,e0); print(f"{nm:34s} | old: {line(B[~B.rec])} | new: {line(B[B.rec])}"); return B
notdawn=(h<5)|(h>=9)
if __name__=="__main__":
    for G in (0,.1,.2,.35,.5,.7): two(f"level .5, Google {G}, 4c",f(.5,G),wide,.04)
    for G in (0,.2,.35,.5): two(f"fresh 1.0, Google {G}, 4c, not 5-9 h",fr(.5,G),wide&notdawn,.04)
    for G in (0,.2,.35,.5): two(f"fresh 1.0, Google {G}, 7c, not 5-9 h",fr(.5,G),wide&notdawn,.07)
    B=two("both 4c",f(.5,.35),wide,.04); K=two("Kalshi alone 4c",f(.5,0.),wide,.04)
    for s in ("Yes","No"): print(f"   {s}: both old {line(B[~B.rec&(B.side==s)])} new {line(B[B.rec&(B.side==s)])}\n        alone old {line(K[~K.rec&(K.side==s)])} new {line(K[K.rec&(K.side==s)])}")
    for h0,h1 in ((-14,-6),(-6,0),(0,5),(5,9),(9,13)): print(f"   hours {h0}..{h1}: both old {line(B[~B.rec&(B.h>=h0)&(B.h<h1)])} new {line(B[B.rec&(B.h>=h0)&(B.h<h1)])}")
    wk=lambda x:x.groupby(pd.to_datetime(x.d).dt.to_period("W")).u.sum().round().astype(int).tolist(); print("   weeks both ",wk(B)); print("   weeks alone",wk(K))
