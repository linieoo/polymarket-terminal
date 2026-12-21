"""Corrected model's P(Up), z and sd for a 5m window on a 100 ms grid (what a bot would know at each moment)."""
import numpy as np, pandas as pd
Z = np.load("/home/user/audit/work/px.npz"); s0 = int(Z["s0"]); x = Z["tape"]; a0 = int(Z["a"]) // 1000; g1 = Z["g1"]; lead01 = Z["lead01"]; cl01 = Z["cl01"]
n = len(x); lx = np.log(x); cs = np.concatenate([[0], np.nancumsum(x)])
def rv(k, w):
    d = np.full(n, np.nan); d[k:] = (lx[k:] - lx[:-k]) ** 2 / k
    return pd.Series(d).rolling(w, min_periods=int(w * .3)).mean().ffill(limit=30).values
v3 = np.exp(-3.22 + .24 * np.log(rv(1, 60)) + .30 * np.log(rv(10, 300)) + .26 * np.log(rv(10, 5400)))
off = pd.read_pickle("/home/user/audit/work/off.pkl").dropna(); off["start"] = off.index.str.rsplit("-", n=1).str[1].astype(int)
O5 = off[off.index.str.contains("-5m-")].set_index("start")
def t5(z):
    th = np.arctan(z / np.sqrt(3)); return .5 + (th + np.sin(th) * np.cos(th) * (1 + 2 / 3 * np.cos(th) ** 2)) / np.pi
def fair(start, t_from=None, t_to=None, length=300, K=None):
    """-> tg (ms), p_up, z, sd, lead for t_from..t_to (seconds, default the whole window)."""
    K = O5.k[start] if K is None else K
    E = start + length; t_from = start + 1 if t_from is None else t_from; t_to = E - 2 if t_to is None else t_to
    tg = np.arange(t_from * 1000, t_to * 1000, 100, dtype=np.int64)
    j = (tg - a0 * 1000) // 100
    if j[0] < 0 or j[-1] >= len(lead01): return None
    lead = lead01[j].astype(float); sec = tg // 1000
    e = E - s0; st = e - 62; now = sec - s0
    clts = np.floor(g1[sec - a0, 1] / 1000).astype(np.int64) - s0
    done = np.clip(np.minimum(np.minimum(clts, now), e - 2) - st, 0, 60)
    A = np.where(done > 0, (cs[np.clip(st + done, 0, n)] - cs[max(st, 0)]) / np.maximum(done, 1), 0)
    m = (done * A + (60 - done) * lead) / 60
    r = E - 2 - tg / 1000; rest = 60 - done; w = np.where(r > 60, r - 40, rest ** 3 / 10800)
    v = v3[np.clip(sec - s0 - 2, 0, n - 1)]
    sd = np.sqrt(v * m * m * w + .25); z = (m - K) / sd
    return tg, t5(z), z, sd, lead
if __name__ == "__main__":
    R = pd.read_pickle("R.pkl"); s = 1797692400; o = fair(s); q = R[(R.start == s) & (R.len == 300)].set_index("left").zv
    for l in (250, 150, 80, 50, 30, 12): i = np.searchsorted(o[0], (s + 300 - l) * 1000); print(l, round(o[2][i], 3), round(q[l], 3))
