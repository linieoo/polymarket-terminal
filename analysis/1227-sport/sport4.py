"""A limit order one or two cents under a winner's price, open until the game starts (no fee): filled when somebody then buys the other side for more than that leaves.   sport4.py DIR"""
import io, contextlib, sys
with contextlib.redirect_stdout(io.StringIO()): from sport3 import *
def rest(S, T, under, size=STAKE):
    s = S.sort_values("ts").drop_duplicates("tok").copy(); s["b"] = (s.c - under).round(3); s = s[s.b.between(.03, .95)]; s["other"] = s.tok.map(OTHER); s = s[s.other.notna()]; o = np.lexsort((T.ts.to_numpy(), T.tok.to_numpy())); tk, ts, c, sh = (T[k].to_numpy()[o] for k in ("tok", "ts", "c", "sh")); big = 1 << 33; key = tk.astype("int64") * big + ts
    at = np.searchsorted(key, s.other.to_numpy().astype("int64") * big + s.ts.to_numpy() + 30); end = np.searchsorted(key, (s.other.to_numpy().astype("int64") + 1) * big); out = np.full(len(s), -1); todo = np.arange(len(s)); need = 1 - s.b.to_numpy() + .0005
    for _ in range(400):
        todo = todo[at[todo] < end[todo]]
        if not len(todo): break
        ok = c[at[todo]] > need[todo]; out[todo[ok]] = at[todo[ok]]; todo = todo[~ok]; at[todo] += 1
    g = out >= 0; f = s[g].copy(); f["ts_f"] = ts[out[g]]; f["c_f"] = f.b; f["sh_f"] = np.minimum(sh[out[g]], shares(f.b.to_numpy())); f["cost"] = f.sh_f * f.b; f["pn"] = f.sh_f * (f.won - f.b); return f[f.cost >= 1], len(s)
if __name__ == "__main__":
    for name, x in (("30+ games, t 1.5+", S[(S.n >= 30) & (S.t_staked >= 1.5)]), ("30+ games, t 2+", S[(S.n >= 30) & (S.t_staked >= 2)]), ("100+ games, t 1.5+", S[(S.n >= 100) & (S.t_staked >= 1.5)]), ("skill 2+, 10+ games", S[(S.n >= 10) & (S.skill >= 2)]), ("anybody", S.sample(60000, random_state=2))):
        for u in (.01, .02, .04): f, n = rest(x, T, u); line(f"{name}, {100 * u:.0f}c under, {100 * len(f) / n:.0f}% filled", f, cut)
