"""The value rule of lastmin.py as a bot: first moment our chance beats ask + fee by m; at the same second's price, and at the next second's (only if still within the limit the bot would send)."""
import numpy as np, pandas as pd, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import ms100, f4e3
from lastmin import zed, t5
from f4e import stats
G, X = pd.read_pickle("Gz.pkl"), pd.read_pickle("Xz.pkl"); fee = lambda p: .05 * p * (1 - p)
for A in (G, X):
    A["val"] = A.pl - A.ask - fee(A.ask); A["nval"] = A.pl - A.nask - fee(A.nask)
def rule(A, m, lo, hi, a, b, keep=0.):
    x = A[(A.sec >= lo) & (A.sec <= hi) & (A.val >= m) & (A.ask >= a) & (A.ask <= b)].groupby("start").head(1); y = x[(x.nval >= keep * m) & (x.nask <= b + .02)]; return x, y
res = pd.concat([pd.read_csv(f) for f in sorted(ms100.glob.glob(ms100.D + "*results*"))]).set_index("start"); Z100 = {}
for s, (t, L, age, A, up) in ms100.W.items():
    sec = t // 1000; hist = s + 300 <= f4e3.S0 + len(f4e3.cl)
    if not hist: continue
    Z100[s] = zed(np.full(len(t), s), sec, np.full(len(t), res.price_to_beat[s]))
def run(m, lo, hi, a, b, lat=200, usd=20., tries=3, keep=0.):
    R = []
    for s, z in Z100.items():
        t, L, age, A, up = ms100.W[s]; ask1, ask0 = A[:, 10] / 100, 1 - A[:, 0] / 100; p1 = t5(z); v1 = p1 - ask1 - fee(ask1); v0 = 1 - p1 - ask0 - fee(ask0); side = p1 >= .5; v = np.where(side, v1, v0); ask = np.where(side, ask1, ask0)
        ok = (t >= lo * 1000) & (t <= hi * 1000) & (v >= m) & (ask >= a) & (ask <= b) & (age <= 2000); k = 0; nxt = 0
        for i in np.nonzero(ok)[0]:
            if t[i] < nxt: continue
            k += 1; nxt = t[i] + 3000; j = min(np.searchsorted(t, t[i] + lat), len(t) - 1); pr = p1[i] if side[i] else 1 - p1[i]; lim = min(b, np.floor(100 * (pr - keep * m - fee(ask[i]))) / 100); g, c = ms100.buy(A[j], int(side[i]), usd, 100 * lim)
            if g >= 5:
                p = c / g; m5 = np.searchsorted(t, t[j] + 5000); f = fee(p) * g; mid = np.nan
                if m5 < len(t): mm = (A[m5, 0] + A[m5, 10]) / 200; mid = 100 * ((mm if side[i] else 1 - mm) - p)
                R.append((s, t[i] / 1000, p, g, float(side[i] == up) * g - c - f, c, float(side[i] == up), mid)); break
            if k >= tries: break
    return pd.DataFrame(R, columns=["start", "sec", "p", "sh", "pl", "cost", "win", "m5"])
if __name__ == "__main__":
    print(len(Z100), "windows with 100 ms books and an official-scale price")
    for lo, hi in ((240, 285), (180, 285), (180, 239)):
        for a, b in ((.5, .97), (.6, .9)):
            for m in (.02, .05, .08, .12):
                o = []
                for A in (G, X): x, y = rule(A, m, lo, hi, a, b); o += [stats(x, "ask", .05), stats(y, "nask", .05)]
                r = run(m, lo, hi, a, b); print(f"{lo}-{hi}s ask {a:.2f}-{b:.2f} value>={100*m:.0f}c\n   21 Nov-12 Dec same {o[0]} | next {o[1]}\n   ours 17-20 Dec same {o[2]} | next {o[3]}\n   100 ms, 200 ms later: {ms100.line(r)}", flush=True)
