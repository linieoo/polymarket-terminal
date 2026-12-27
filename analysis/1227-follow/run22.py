import sys; sys.path.insert(0,"/home/user/lead")
import run14 as R14
from run17 import *
s=pd.read_pickle("/home/user/spec/r/sig.pkl"); s=s[s.won.notna()].copy(); s["cat"]=s.ev.map(e.cat); s["k"]=K(s); s["at0"]=s.ts; s["ON"]=s.n
for c in ("c_f","fee_f","ts_f","stake","pn","own"): s[c]=0.
for sk,n in ((1.25,5),(1.25,10),(1.5,10),(1.75,10),(2.,10),(2.,5),(2.,20),(2.25,10),(2.5,10),(3.,10)):
    S1=s[(s.skill>=sk)&(s.n>=n)]; f=fills(S1,30,86400,whole=False); one(f"skill>={sk} n>={n} ({S1.w.nunique()})",f)
S1=s[(s.skill>=2)&(s.n>=10)]; f=fills(S1,30,86400,whole=False); f=f[f.stake>=1]
for h in (24,48): one2(f"sold after {h} h",sold(f,h))
one2("10c up or 48 h",sold(f,48,.1)); one2("10c up",sold(f,9999,.1))
