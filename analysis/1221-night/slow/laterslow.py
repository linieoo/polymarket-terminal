"""What the slow bots' fills were worth a while later, with the coin's own move taken out: middle of the book (up to 6c wide) 30 s, 5 min, 30 min after the fill less price and fee, cents a share; after a market's end its result.
laterslow.py ["1222 0433"] [far]"""
import sys, gzip, json, collections, os, numpy as np, pandas as pd
FAR = "far" in sys.argv; os.environ["TAPE"] = "live-far-books-" if FAR else "live-slow-books-"
import tape; from tape import kind, deltas, end_of
D = "/home/user/audit/d/live/"; a = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1][0].isdigit() else "1222 0433"; T0 = pd.Timestamp(f"2026-{a[:2]}-{a[2:4]} {a[5:7]}:{a[7:]}", tz="UTC").timestamp()
tape.vols(); M = tape.load(); win = {}; R = []; H = (30, 300, 1800); HD = {}
rows = [json.loads(l) for l in gzip.open(D + ("live-far.jsonl.gz" if FAR else "live-slow.jsonl.gz"), "rt") if '"fill"' in l[:80] or '"settlement"' in l[:80]]
for r in rows:
    if r["type"] == "settlement": win[r["asset"]] = bool(r["winner"])
for r in rows:
    if r["type"] != "fill" or r["ts"] / 1000 < T0 or r["slug"] not in M: continue
    k = r["slug"]; A = M[k]; t, S, f, b, _, ask, _ = A.T
    if k not in HD: d = deltas(t, S, f, k); HD[k] = np.r_[0, np.cumsum(d[:-1] * np.diff(np.log(S)))]
    hd = HD[k]; i = r["market_info"]; ts = r["ts"] / 1000; yes = r["asset"] == i["yes"]; s = 1 if r["side"] == "BUY" else -1; p, n = r["price_u"] / 1e6, r["size_u"] / 1e6; fe = float(r.get("fee") or 0) / n; j0 = min(np.searchsorted(t, ts), len(t) - 1); o = []
    if abs(t[j0] - ts) > 60: continue
    y = win.get(i["yes"], None if i.get("no") not in win else not win[i["no"]])
    if y is None and not .03 < f[-1] < .97 and t[-1] > i["end"] - 90: y = f[-1] > .5
    for h in H:
        if ts + h >= i["end"]: v, j = (np.nan if y is None else float(y)), len(t) - 1
        else:
            j = np.searchsorted(t, ts + h)
            if j >= len(t) or t[j] - ts - h > 60: o.append(np.nan); continue
            v = (b[j] + ask[j]) / 2 if ask[j] - b[j] <= .0601 else np.nan
        v = v if yes else 1 - v; o.append(100 * (s * (v - p) - fe - s * (1 if yes else -1) * (hd[j] - hd[j0])))
    R.append((r["bot_id"], *kind(k), k, i["end"], ts, s, r.get("liquidity"), p, n, 100 * (s * (r["fair"] - p) - fe) if r.get("fair") else np.nan, *o))
P = pd.DataFrame(R, columns=["bot", "coin", "kind", "slug", "T", "ts", "s", "liq", "p", "n", "said"] + [f"m{h}" for h in H]); P.to_pickle("later-far.pkl" if FAR else "later.pkl")
def wm(g, c):
    g = g.dropna(subset=[c])
    if len(g) < 8: return f"{'-':>14s}"
    m = (g.n * g[c]).sum() / g.n.sum(); e = (g.n * (g[c] - m)).groupby([g.coin, g["T"]]).sum(); return f"{m:+6.2f} (±{(e ** 2).sum() ** .5 / g.n.sum():4.2f})"
if __name__ == "__main__":
    key = lambda s: (s[0], int("".join(c for c in s[1:] if c.isdigit()) or 0), s); print(len(P), "fills to", pd.to_datetime(P.ts.max(), unit="s"))
    for (s, nm) in ((1, "BUYS"), (-1, "SALES")):
        print(nm, "bot | fills | said by our price | 30 s | 5 min | 30 min or result")
        for bot, g in sorted(P[P.s == s].groupby("bot"), key=lambda z: key(z[0])): print(f"{bot:5s}{'L' if (g.liq == 'maker').mean() > .5 else ' '} {len(g):4d} | {wm(g,'said')} | " + " | ".join(wm(g, f"m{h}") for h in H))
    B = P[(P.s == 1)].drop_duplicates(["slug", "ts", "p"]); print("all buys, one of each moment, by market:")
    for (kd, co), g in B.groupby(["kind", "coin"]): print(f"  {kd:7s} {co} {len(g):4d} | {wm(g,'said')} | " + " | ".join(wm(g, f"m{h}") for h in H))
