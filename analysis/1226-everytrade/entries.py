"""Every chance on the recorded books: a side whose offer (after the fee) is 2c or more under our fair price, looked at again 5 minutes later at the earliest.  -> newout/entries.pkl
columns: what the share was worth after 1/5/15/30/60 minutes (middle), the same without the coin's own move (f..), at the end (end, fend), bought at once and one look later (late)."""
import sys, re, numpy as np, pandas as pd, time, multiprocessing as mp
sys.path.insert(0, "/home/user/ad/analysis/1221-night/slow"); import tape
R = pd.read_pickle("newout/slowtape.pkl"); res = pd.read_pickle("newout/res.pkl"); FEE = lambda c, k: .05 if (c, k) in (("btc", "15m"), ("btc", "5m")) else .01
def one(k):
    A = R[k]; co, kd = tape.kind(k); kd = "noon" if kd in ("daily", "1d") else kd; e = tape.end_of(k); fr = FEE(co, kd); y = res.get(k, np.nan)
    t, S, f, b, bu, a, au, h = A.T; out = []
    for yes in (1, 0):
        s = 1 if yes else -1; ask, usd, bid, fv = (a, au, b, f) if yes else (1 - b, bu / np.maximum(b, 1e-3) * (1 - b), 1 - a, 1 - f)
        fe = fr * ask * (1 - ask); ed = fv - ask - fe; mid = (ask + bid) / 2; win = y if yes else 1 - y; last = -1e9; run = 0
        for i in np.nonzero(ed >= .02)[0]:
            if t[i] < last + 300 or not .02 <= ask[i] <= .98 or usd[i] < 5 or e - t[i] < 60: continue
            last = t[i]; p = ask[i] + fe[i]; r = [k, co, kd, yes, e, t[i], (e - t[i]) / 60, ask[i], bid[i], fv[i], ed[i], usd[i]]
            for m in (1, 5, 15, 30, 60):
                j = np.searchsorted(t, t[i] + 60 * m)
                r += [np.nan, np.nan] if j >= len(t) or t[j] - t[i] > 60 * m + 45 else [100 * (mid[j] - p), 100 * (mid[j] - p - s * (h[j] - h[i]))]
            r += [100 * (win - p), 100 * (win - p - s * (h[-1] - h[i]))]
            j = i + 1; ok = j < len(t) and t[j] - t[i] < 20 and ed[j] >= .015
            r += [bool(ok), 100 * (win - ask[j] - fe[j]) if ok else np.nan]
            out.append(r)
    return out
if __name__ == "__main__":
    t0 = time.time()
    with mp.Pool(4) as p: L = [x for y in p.imap_unordered(one, list(R), chunksize=20) for x in y]
    E = pd.DataFrame(L, columns=["slug", "coin", "kind", "yes", "end", "t", "left", "ask", "bid", "fair", "edge", "usd"] + [f"{c}{m}" for m in (1, 5, 15, 30, 60) for c in "mf"] + ["endc", "fend", "stays", "latec"])
    E.to_pickle("newout/entries.pkl"); print(len(E), "chances in", E.slug.nunique(), "markets", round(time.time() - t0), "s"); print(E.groupby(["kind", "coin"]).size().unstack().to_string())
