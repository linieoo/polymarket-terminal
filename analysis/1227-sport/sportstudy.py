"""Does buying what winners of past games bought pay?   sportstudy.py DIR [ALL = also slow big questions]
Everything as in the study of the slow questions: skill = mean of three t values over games finished at that moment (own profit; $20 on each side bought; the same a few minutes later at most 3c dearer)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
D = Path(sys.argv[1]); STAKE, CAP = 20., 200.
def load(): return pd.read_pickle(D / "T.pkl"), pd.read_pickle(D / "G.pkl"), pd.read_pickle(D / "M.pkl")
def later(S, T, wait, limit, last=None, steps=60, window=None):
    """for each row of S the first buy by somebody else on the same token, `wait` seconds or more later, at most `limit` dearer: index in T sorted by token and time, -1 if none"""
    o = np.lexsort((T.ts.to_numpy(), T.tok.to_numpy())); tk, ts, c, w = T.tok.to_numpy()[o], T.ts.to_numpy()[o], T.c.to_numpy()[o], T.w.to_numpy()[o]; big = 1 << 33; key = tk.astype("int64") * big + ts
    at = np.searchsorted(key, S.tok.to_numpy().astype("int64") * big + S.ts.to_numpy() + wait); end = np.searchsorted(key, (S.tok.to_numpy().astype("int64") + 1) * big); out = np.full(len(S), -1); todo = np.arange(len(S)); sw, sc = S.w.to_numpy(), S.c.to_numpy(); stop = S.ts.to_numpy() + (window or 1 << 31)
    for _ in range(steps):
        todo = todo[at[todo] < end[todo]]; todo = todo[ts[at[todo]] <= stop[todo]]
        if not len(todo): break
        a = at[todo]; ok = (w[a] != sw[todo]) & (c[a] <= sc[todo] + limit + 1e-6) & (c[a] >= .02); out[todo[ok]] = o[a[ok]]; todo = todo[~ok]; at[todo] += 1
    return out
def gain(c, won, rate): return won - c - rate * c * (1 - c)     # a share's
def shares(c, usd=STAKE, cap=CAP): return np.minimum(usd / c, cap)
def results(T, F, wait=300, limit=.03):
    """a line per wallet and event: own, staked, later (dollars)"""
    own = (T.sh * gain(T.c, T.won, T.rate)).groupby([T.w, T.ev]).sum().rename("own"); s = F[["w", "ev"]].assign(staked=shares(F.c) * gain(F.c, F.won, F.rate)); i = later(F, T, wait, limit); g = i >= 0; x = T.iloc[i[g]]; l = pd.Series(np.nan, F.index); l[g] = shares(x.c.to_numpy()) * gain(x.c.to_numpy(), x.won.to_numpy(), x.rate.to_numpy()); s["later"] = l
    R = s.groupby(["w", "ev"]).agg(staked=("staked", "sum"), later=("later", lambda q: q.sum(min_count=1))) if len(s) < 2e5 else s.groupby(["w", "ev"])[["staked", "later"]].sum(min_count=1); return R.join(own).reset_index()
def record(R, done):
    q = R.assign(done=R.ev.map(done)).dropna(subset=["done", "own"]); q = q[q.done > 0].sort_values("done", kind="stable"); q["n"] = 1.; q["sn"] = q.staked.notna() * 1.; q["ln"] = q.later.notna() * 1.; q[["staked", "later"]] = q[["staked", "later"]].fillna(0.)
    for a in ("own", "staked", "later"): q[a + "2"] = q[a].astype(float) ** 2
    c = ["n", "own", "own2", "sn", "staked", "staked2", "ln", "later", "later2"]; C = pd.concat([q[["w", "done"]], q.groupby("w")[c].cumsum()], axis=1); t = {}
    for a, n, least in (("own", "n", 1e-6), ("staked", "sn", 1.), ("later", "ln", 1.)):
        N = C[n]; m = C[a] / N; t[a] = (m / np.sqrt((C[a + "2"] / N - m ** 2).clip(lower=least)) * np.sqrt(N)).clip(-2, 4).where(N >= 3, 0.).fillna(0.)
    C["t_own"], C["t_staked"], C["t_later"] = t["own"], t["staked"], t["later"]; C["skill"] = (t["own"] + t["staked"] + t["later"]) / 3; C["roi"] = C.staked / C.n / STAKE; return C[["w", "done", "n", "skill", "t_own", "t_staked", "t_later", "roi"]].sort_values("done", kind="stable")
def rated(F, C):
    a = F.assign(ts_=F.ts.astype("float64"), w=F.w.astype("int64")).sort_values("ts_", kind="stable"); C = C.assign(done=C.done.astype("float64"), w=C.w.astype("int64")); s = pd.merge_asof(a, C.rename(columns={"done": "known"}), left_on="ts_", right_on="known", by="w", allow_exact_matches=False); s[["n", "skill"]] = s[["n", "skill"]].fillna(0.); return s.drop(columns="ts_")
def follow(S, T, wait=30, limit=.03, usd=STAKE, window=None, one=True, against=None):
    """buys after the signals S: one a side (the first signal's first offer), never more than somebody really bought"""
    i = later(S, T, wait, limit, window=window); g = i >= 0; x = T.iloc[i[g]]; f = S[g].copy(); f["c_f"], f["ts_f"], f["sh_f"] = x.c.to_numpy(), x.ts.to_numpy(), np.minimum(x.sh.to_numpy(), shares(x.c.to_numpy(), usd, usd * 10)); f = f.sort_values("ts_f", kind="stable")
    if one: f = f.drop_duplicates("tok")
    if against is not None:      # an expert on the other side before us
        o = against.sort_values("ts").drop_duplicates("tok"); first = o.set_index("tok").ts; other = f.tok.map(OTHER).map(first); f = f[~(other < f.ts_f)]
    f["cost"] = f.sh_f * (f.c_f + f.rate * f.c_f * (1 - f.c_f)); f["pn"] = f.sh_f * f.won - f.cost; return f[f.cost >= 1]
OTHER = {}
def pair(T):
    k = T.drop_duplicates("tok")[["ev", "mk", "side", "tok"]]; m = k.merge(k.assign(side=1 - k.side), on=["ev", "mk", "side"], suffixes=("", "_o")); OTHER.update(zip(m.tok, m.tok_o))
def line(name, f, cut=None):
    if len(f) < 3: print(f"  {name:34s} {len(f)} buys"); return
    q = f.groupby("ev").pn.sum(); d = f.groupby((f.ts_f + 5 * 3600) // 86400).pn.sum(); s = f"  {name:34s} {len(f):6d} buys {f.ev.nunique():5d} games ${f.cost.mean():5.1f} at {f.c_f.mean():.2f}: {100 * f.pn.sum() / f.cost.sum():+6.2f}% = {100 * f.pn.sum() / f.sh_f.sum():+5.2f}c a share (t {q.mean() / q.std() * len(q) ** .5:+5.1f}), days up {(d > 0).sum()}/{len(d)}"
    if cut: a, b = f[f.ts_f < cut], f[f.ts_f >= cut]; s += f" | before/after {100 * a.pn.sum() / max(a.cost.sum(), 1):+6.2f}% {100 * b.pn.sum() / max(b.cost.sum(), 1):+6.2f}%"
    print(s)
def prepare():
    T, G, M = load(); T = T[T.won.notna() & T.c.between(.01, .99)]; T = T if len(sys.argv) > 2 else T[T.game == 1]; pair(T); F = T[T.c.between(.03, .95)].drop_duplicates(["tok", "w"]); R = results(T, F); C = record(R, G.done.to_dict()); S = rated(F, C); return T, G, M, F, R, C, S
if __name__ == "__main__":
    T, G, M, F, R, C, S = prepare(); S.to_pickle(D / "S.pkl"); R.to_pickle(D / "R.pkl"); C.to_pickle(D / "C.pkl"); cut = float(S.ts.quantile(.6)); print(len(F), "first buys of a side,", len(R), "results,", {k: int(((S.skill >= k) & (S.n >= 10)).sum()) for k in (1, 1.5, 2, 2.5, 3)}, "by wallets of a skill of 1, 1.5, ...")
    print("own bets of the rated wallets, held:")
    for a, b in ((-9, -1), (-1, 0), (0, 1), (1, 1.5), (1.5, 2), (2, 2.5), (2.5, 3), (3, 9)):
        x = S[(S.skill >= a) & (S.skill < b) & (S.n >= 10)].copy(); x["c_f"], x["ts_f"] = x.c, x.ts; x["sh_f"] = shares(x.c); x["cost"] = x.sh_f * (x.c + x.rate * x.c * (1 - x.c)); x["pn"] = x.sh_f * x.won - x.cost; line(f"skill {a} to {b}, own price", x, cut)
    X = S[(S.skill >= 1.5) & (S.n >= 10)]
    for lim in (.03, .02, .01, 0.):
        print(f"followed 30 s later or more, at most {100 * lim:.0f}c dearer:")
        for a, b in ((-9, -1), (-1, 0), (0, 1), (1, 1.5), (1.5, 2), (2, 2.5), (2.5, 3), (3, 9), (2, 9)): line(f"skill {a} to {b}", follow(S[(S.skill >= a) & (S.skill < b) & (S.n >= 10)], T, limit=lim, against=X), cut)
        line("anybody", follow(S.sample(min(len(S), 150000), random_state=1), T, limit=lim), cut)
