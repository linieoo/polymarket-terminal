"""Skill of every buyer at the moment of its buy, from the bots' own record rows: OUT/sig.pkl, one row per wallet's first buy ($20+) of a side.   expskill.py DIR OUT"""
import sys; sys.path.insert(0, "/home/user/polymarket-terminal/src")
from pathlib import Path
import numpy as np, pandas as pd
D, O = Path(sys.argv[1]), Path(sys.argv[2]); DAY = 86400.
def marks(C):
    """the module's mark(), for whole columns"""
    out = 0.
    for a, n, least in (("own", "n", 1e-6), ("staked", "sn", 1.), ("later", "ln", 1.)):
        N = C[n]; m = C[a] / N; t = m / np.sqrt((C[a + "2"] / N - m ** 2).clip(lower=least)) * np.sqrt(N); out = out + t.clip(-2, 4).where(N >= 3, 0.).fillna(0.)
    return out / 3
def signals(T, EV, R):
    q = R.assign(w=R.w.astype("int32"), done=R.ev.map(EV.done)).dropna(subset=["done"]).sort_values("done", kind="stable"); q["n"] = 1.; q["sn"] = q.staked.notna() * 1.; q["ln"] = q.later.notna() * 1.; q[["staked", "later"]] = q[["staked", "later"]].fillna(0.)
    for a in ("own", "staked", "later"): q[a + "2"] = q[a] ** 2
    c = ["n", "own", "own2", "sn", "staked", "staked2", "ln", "later", "later2"]; C = pd.concat([q[["w", "done"]], q.groupby("w")[c].cumsum()], axis=1); C["skill"] = marks(C); C = C[["w", "done", "n", "skill"]].sort_values("done")
    s = T[(T.bought == 1) & (T.usd >= 20) & T.c.between(.03, .95)].sort_values("ts", kind="stable").drop_duplicates(["ev", "mk", "side", "w"]); s = s.assign(ts=s.ts.astype("float64"), w=s.w.astype("int32")); s = pd.merge_asof(s, C, left_on="ts", right_on="done", by="w", allow_exact_matches=False); s["n"] = s.n.fillna(0); s["skill"] = s.skill.fillna(0.); return s.drop(columns="done"), C
if __name__ == "__main__":
    T = pd.read_pickle(D / "trades.pkl"); T = T[(T.usd > .01) & T.c.between(.001, .999)]; EV = pd.read_pickle(D / "events.pkl").set_index("ev"); R = pd.read_pickle(O / "rows.pkl"); s, C = signals(T, EV, R); s.to_pickle(O / "sig.pkl"); print(len(s), "first buys;", {k: int(((s.skill >= k) & (s.n >= 10)).sum()) for k in (1.25, 1.5, 2., 2.5)}, "wallets", {k: s[(s.skill >= k) & (s.n >= 10)].w.nunique() for k in (1.25, 1.5, 2., 2.5)})
    from polysim.experts import Record; names = [int(x, 16) for x in (D / "wallets.txt").read_text().split("\n")]; last = C.drop_duplicates("w", keep="last"); x = Record(O / "record.db").experts(1.25, 10); y = {names[w]: (round(k, 3), int(n)) for w, k, n in zip(last.w, last.skill, last.n) if k >= 1.25 and n >= 10}; print("the same as the bots' record at the end:", len(x), len(y), "different", sum(abs(x.get(k, (9, 0))[0] - v[0]) > .002 for k, v in y.items()))
