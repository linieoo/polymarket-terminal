"""Finished markets only: what each slow bot made in markets that ended between two moments (UTC, "MMDD HHMM"), plain, and with the coins' direction taken out; limit orders apart.
settled.py "1222 0400" "1222 1700" [kinds: noon,strikes,1h,4h,15m,5m,daily|all] [bots]"""
import sys, gzip, json, collections, numpy as np, pandas as pd, tape
from tape import kind, deltas
D = "/home/user/audit/d/live/"; ts0 = lambda s: pd.Timestamp(f"2026-{s[:2]}-{s[2:4]} {s[5:7]}:{s[7:]}", tz="UTC").timestamp()
a, b = ts0(sys.argv[1]), ts0(sys.argv[2]); KD = None if len(sys.argv) < 4 or sys.argv[3] == "all" else set(sys.argv[3].split(",")); ONLY = None if len(sys.argv) < 5 else set(sys.argv[4].split(","))
tape.vols(); M = tape.load(); F = collections.defaultdict(list); win = {}; INFO = {}
for fn in ("live-slow.jsonl.gz", "live-far.jsonl.gz"):
    for l in gzip.open(D + fn, "rt"):
        if '"fill"' not in l[:80] and '"settlement"' not in l[:80]: continue
        r = json.loads(l)
        if r["type"] == "settlement": win[r["asset"]] = bool(r["winner"])
        else: F[r["bot_id"], r["slug"]].append(r); INFO[r["slug"]] = r["market_info"]
W = {}
for k, i in INFO.items():
    y, n = i.get("yes"), i.get("no")
    if y in win: W[k] = win[y]
    elif n in win: W[k] = not win[n]
out = []; open_ = collections.Counter()
for (bot, k), f in F.items():
    e = INFO[k]["end"]; co, kd = kind(k)
    if not a < e <= b or (KD and kd not in KD) or (ONLY and bot not in ONLY): continue
    cash = put = 0.; q = {1: 0., 0: 0.}; mk = 0.; nb = 0
    for r in f:
        y = int(r["asset"] == r["market_info"]["yes"]); s = 1 if r["side"] == "BUY" else -1; p, n = r["price_u"] / 1e6, r["size_u"] / 1e6
        cash -= s * p * n + float(r.get("fee") or 0); q[y] += s * n; put += p * n if s > 0 else 0; nb += s > 0; mk += p * n if s > 0 and r.get("liquidity") == "maker" else 0
    y1 = W.get(k)
    if y1 is None and k in M and M[k][-1, 0] > e - 90 and not .03 < M[k][-1, 2] < .97: y1 = M[k][-1, 2] > .5  # no result row: the tape's last price says it
    if y1 is None and max(q.values()) > 1e-6: open_[k] += 1; continue  # all sold: no result needed
    raw = cash + (q[1] if y1 else q[0]); free = np.nan
    if k in M:
        A = M[k]; t, Sp, fv = A[:, 0], A[:, 1], A[:, 2]; dl = deltas(t, Sp, fv, k); step = np.r_[0, dl[:-1] * np.diff(np.log(Sp))]; pos = np.zeros(len(t))
        for r in f:
            y = 1 if r["asset"] == r["market_info"]["yes"] else -1; s = 1 if r["side"] == "BUY" else -1; pos[np.searchsorted(t, r["ts"] / 1000):] += y * s * r["size_u"] / 1e6
        free = raw - (np.r_[0, pos[:-1]] * step).sum()
    out.append((bot, co, kd, k, e, nb, put, mk, raw, free))
P = pd.DataFrame(out, columns="bot coin kind slug T buys put maker raw free".split()); P.to_pickle("settled.pkl")
def se(g, c):
    x = g.groupby(["T"])[c].sum(); return (x ** 2).sum() ** .5
if __name__ == "__main__":
    print(len(P), "bot-markets;", len(open_), "ended markets without a result yet"); key = lambda s: (s[0], int("".join(c for c in s[1:] if c.isdigit()) or 0), s)
    for bot, g in sorted(P.groupby("bot"), key=lambda z: key(z[0])):
        h = g.dropna(subset=["free"]); print(f"{bot:5s} {g.buys.sum():4d} buys in {len(g):3d} markets ${g.put.sum():6,.0f} (limit orders ${g.maker.sum():5,.0f}) | plain {g.raw.sum():+8.1f} | no direction {h.free.sum():+7.1f} = {100*h.free.sum()/max(h.put.sum(),1):+5.1f}% (±{100*se(h,'free')/max(h.put.sum(),1):.1f})" + ("" if g.kind.nunique() < 2 else "  " + ", ".join(f"{kd} {x.raw.sum():+.0f}" for kd, x in g.groupby("kind"))))
