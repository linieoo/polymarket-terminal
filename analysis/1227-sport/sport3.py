"""Following the winners of past games with a longer record ($20 a side counted, not their stakes).   sport3.py DIR"""
from sport2 import *
S = pd.read_pickle(D / "S.pkl"); S = S.merge(G[["sport"]], left_on="ev", right_index=True); S["left"] = (S.start - S.ts) / 3600; pair(T); cut = float(S.ts.quantile(.6))
def own(x):
    x = x.copy(); x["c_f"], x["ts_f"] = x.c, x.ts; x["sh_f"] = shares(x.c); x["cost"] = x.sh_f * (x.c + x.rate * x.c * (1 - x.c)); x["pn"] = x.sh_f * x.won - x.cost; return x
print("\nrolling record, own bets and followed (30 s later, at most 1c dearer), after fees")
for n, t in ((30, 1.5), (30, 2.), (30, 2.5), (100, 1.5), (100, 2.), (100, 2.5), (200, 2.), (200, 3.)):
    x = S[(S.n >= n) & (S.t_staked >= t)]; print(f"{n}+ games, t {t}+: {x.w.nunique()} wallets"); line("own", own(x), cut); line("followed", follow(x, T, limit=.01), cut)
for name, m in (("tennis", S.sport == "tennis"), ("soccer", S.sport == "soccer"), ("basketball", S.sport == "basketball"), ("over 12 h before", S.left > 12), ("3 to 12 h", S.left.between(3, 12)), ("last hour", S.left < 1)):
    x = S[(S.n >= 30) & (S.t_staked >= 2) & m]; print(f"{name}, 30+ games, t 2+: {x.w.nunique()} wallets"); line("own", own(x), cut); line("followed", follow(x, T, limit=.01), cut)
