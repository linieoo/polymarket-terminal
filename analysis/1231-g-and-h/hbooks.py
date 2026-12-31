"""The hourly Bitcoin windows on our own recorded books (h2's rows every 10 s, five levels), 21-30 Dec, with the chance the h bots use (LeadFair).
-> /home/user/r30/out/hb.pkl: one row per look: window start, minutes left, side ahead, its chance, its five offers, result; and the same for the side behind."""
import sys, glob, math, bisect, numpy as np, pandas as pd, time
sys.path.insert(0, "/home/user/polymarket-terminal/src")
from polysim.minutes import LeadFair
from polysim.leadtab import WINDOWS
class LF(LeadFair):  # only 21-29 days of minutes at hand: the 30-day volatility from what is there
    def refresh(self):
        c, n = self.cum, len(self.cum) - 1
        self.seen = (self.last_ts, tuple(math.log((c[n] - c[n - min(n, w)]) / min(n, w) + self.eps) for w in WINDOWS))
m = pd.concat([pd.read_csv(f, header=None, names="t o h l c v".split()) for f in ("/home/user/audit/d/alltrades1226/min-BTC.csv.gz", "/home/user/r30/d/min-BTC.csv.gz", "/home/user/r31/d/min-BTC.csv.gz")]).drop_duplicates("t", keep="last").sort_values("t"); C = m.set_index("t").c; O = m.set_index("t").o
F = []
for f in sorted(glob.glob("/home/user/audit/d/alltrades1226/feat-*.csv.zst") + glob.glob("/home/user/r30/d/feat-*.csv.zst") + glob.glob("/home/user/r31/d/feat-*.csv.zst")):
    for a in pd.read_csv(f, chunksize=400000):
        F.append(a[a.series == sys.argv[1] if len(sys.argv) > 1 else a.series == "1h"])
A = pd.concat(F); print(len(A), "rows"); A = A[A.k_src == "official"].sort_values("ts").drop_duplicates(["start", "ts"]).reset_index(drop=True)
A["slot"] = A.ts // 10000; A = A.drop_duplicates(["start", "slot"]); L = {"1h": 3600, "4h": 14400}[A.series.iloc[0]]
print(len(A), "looks in", A.start.nunique(), "windows", time.strftime("%d %b %H:%M", time.gmtime(A.ts.min() / 1000)), "-", time.strftime("%d %b %H:%M", time.gmtime(A.ts.max() / 1000)))
lf = LF("btc"); T, X = C.index.values.astype(int), C.values; i = 0; out = np.full((len(A), 3), np.nan); t0 = time.time()
for r, (ts, st, mean, k) in enumerate(A[["ts", "start", "mean", "k"]].values):
    now = ts / 1000; j = i
    while i < len(T) and T[i] + 62 <= now: lf.add(T[i], X[i]); i += 1
    if i > j: lf.refresh()
    if lf.seen is None or len(lf.cum) < 20000 or not (mean > 0 and k > 0 and st + L > now): continue
    c = lf.chance(now, st + L, mean, k)
    if c:
        d = lf.chance(now, st + L, mean * 1.0002, k); u = lambda c, x: c[1] if x > k else 1 - c[1]; e = lf.chance(now, st + L, mean * .9998, k)
        out[r] = *c, (u(d, mean * 1.0002) - u(e, mean * .9998)) / 4  # chance of Up per basis point
A["z"], A["win"] = out[:, 0], out[:, 1]; A["up"] = A["mean"] > A.k; A["left"] = (A.start + L - A.ts / 1000) / 60
A["o"] = A.start.map(O); A["c"] = (A.start + L - 60).map(C); A["res"] = np.where(A.c.isna(), np.nan, (A.c >= A.o).astype(float)); print("windows without a result:", A[A.res.isna()].start.nunique(), "| chance missing in", A.win.isna().mean().round(3), "of the looks", round(time.time() - t0), "s")
A["delta"] = out[:, 2]
A["fu"] = np.where(A.up, A.win, 1 - A.win)  # chance of Up
g = A.groupby('start'); A['h'] = (g.delta.shift(1) * 1e4 * np.log(A['mean'] / g['mean'].shift(1))).fillna(0).groupby(A.start).cumsum()
# the last look to the end: whatever is left between the last chance and the result is counted as Bitcoin's move too
A.to_pickle(f"/home/user/r31/out/hb-{sys.argv[1] if len(sys.argv) > 1 else '1h'}.pkl")
last = A.groupby("start").tail(1); mid = (last.b1p.fillna(0) + last.a1p.fillna(1)) / 2; print("last look against the result (should agree):", ((mid > .5) == (last.res > .5))[last.left < 1].mean().round(3), "of", (last.left < 1).sum())
