"""Does our fair price expect too big moves? And who is right about the end, our price or the middle of the book?
Every market of the tape (books-<day>.jsonl.gz, a row every 5 s), looked at once a minute; one draw per end time.
vol.py FOLDER PATTERN [MMDDHH from] [MMDDHH to]"""
import sys, glob, gzip, json, collections, pickle, re, os
import numpy as np, pandas as pd
sys.path.insert(0, "/home/user/ad/analysis/1221-night/slow")
from tape import kind, end_of
FOLDER, PAT = sys.argv[1], sys.argv[2]
at = lambda s: pd.Timestamp(f"2026-{s[:2]}-{s[2:4]} {s[4:6]}:00", tz="UTC").timestamp()
A0 = at(sys.argv[3]) if len(sys.argv) > 3 else 0; A1 = at(sys.argv[4]) if len(sys.argv) > 4 else 9e15
won = {}
def load():
    M = collections.defaultdict(list)
    for f in sorted(glob.glob(f"{FOLDER}/{PAT}")):
        try:
            for l in gzip.open(f, "rt"):
                try: r = json.loads(l)
                except ValueError: continue
                t, sp, mk = r[:3]
                if not A0 <= t < A1: continue
                for k, (fv, b, bu, a, au) in mk.items(): M[k].append((t, sp.get(kind(k)[0]) or np.nan, fv, np.nan if b is None else b, bu or 0, np.nan if a is None else a, au or 0))
        except (EOFError, OSError) as e: print(f, e)
    return {k: np.array(sorted(v), float) for k, v in M.items() if len(v) > 12}
M = load()
WON = json.load(open("/home/user/slowcheck/results.json"))
Y = {}
for k, A in M.items():
    e = end_of(k)
    if k in WON: Y[k] = WON[k]
    elif A[-1, 0] > e - 90: Y[k] = float(np.clip(A[-1, 2], 0, 1))  # no result known: the chance of the last look (leaving close ones out would favour the leaders)
rows = []
for k, A in M.items():
    if k not in Y: continue
    co, kd = kind(k); e = end_of(k); t = A[:, 0]
    pick = np.unique(np.searchsorted(t, np.arange(t[0], e - 30, 60))); pick = pick[pick < len(t)]
    # the end price: last coin price of the tape
    for i in pick:
        t0, S, fv, b, bu, a, au = A[i]
        rows.append((k, co, kd, e, (e - t0) / 60, S, A[-1, 1], fv, b, a, bu, au, Y[k]))
D = pd.DataFrame(rows, columns="slug coin kind T left S Send f bid ask bidusd askusd y".split())
D.to_pickle(f"/home/user/slowcheck/minutes{(sys.argv[3] if len(sys.argv) > 3 else "")}.pkl")
print(len(M), "markets,", len(Y), "with a clear end;", len(D), "looks,", pd.to_datetime(min(a[0, 0] for a in M.values()), unit="s"), "to", pd.to_datetime(max(a[-1, 0] for a in M.values()), unit="s"))
def cl(x, g):
    m = x.mean(); u = pd.Series(np.asarray(x - m)).groupby(np.asarray(g)).sum(); return m, np.sqrt((u ** 2).sum()) / len(x)
D["m"] = np.where(D.ask - D.bid <= .06, (D.ask + D.bid) / 2, np.nan)
E = D[np.isfinite(D.m)].copy()
print("\nprice of the side that is behind / ahead by the MIDDLE of the book: what the middle says, what we say, how often it really won")
for kd, g in E.groupby("kind"):
    for lo, hi in ((.03, .15), (.15, .3), (.3, .5)):
        # both sides folded: the side that is behind
        h = pd.DataFrame(dict(m=np.where(g.m < .5, g.m, 1 - g.m), f=np.where(g.m < .5, g.f, 1 - g.f), y=np.where(g.m < .5, g.y, 1 - g.y), T=g["T"], s=g.slug))
        h = h[(h.m >= lo) & (h.m < hi)]
        if h["T"].nunique() < 5: continue
        a, sa = cl(h.y - h.m, h["T"]); b, sb = cl(h.y - h.f, h["T"])
        print(f"  {kd:8s} {100*lo:3.0f}-{100*hi:2.0f}c {h.s.nunique():4d} markets {h['T'].nunique():3d} ends: middle {100*h.m.mean():5.1f}c, ours {100*h.f.mean():5.1f}c, won {100*h.y.mean():5.1f}% | won less middle {100*a:+5.1f} (+-{100*sa:.1f}), won less ours {100*b:+5.1f} (+-{100*sb:.1f})")
def fit(g):
    """logistic: end ~ w1 x logit(middle) + w2 x (logit(ours) - logit(middle)); clustered errors"""
    lg = lambda p: np.log(np.clip(p, .01, .99) / (1 - np.clip(p, .01, .99)))
    X = np.c_[lg(g.m.values), lg(g.f.values) - lg(g.m.values)]; y = g.y.values; w = np.array([1., 0.])
    for _ in range(50):
        p = 1 / (1 + np.exp(-X @ w)); H = X.T @ (X * (p * (1 - p))[:, None]); d = np.linalg.solve(H, X.T @ (y - p)); w += d
        if abs(d).max() < 1e-9: break
    p = 1 / (1 + np.exp(-X @ w)); s = pd.DataFrame(X * (y - p)[:, None]).groupby(g["T"].values).sum().values; Hi = np.linalg.inv(H); V = Hi @ (s.T @ s) @ Hi
    return w, np.sqrt(np.diag(V))
print("\nwho knows the end: weight of the middle (1 = right as it is) and of our difference to it (0 = we know nothing, 1 = we are right)")
for kd, g in list(E.groupby("kind")) + [(c + " " + k, g) for (k, c), g in E.groupby(["kind", "coin"])]:
    g = g[(g.m > .03) & (g.m < .97)]
    if g["T"].nunique() < 8: continue
    try: w, s = fit(g); print(f"  {kd:12s} {g.slug.nunique():4d} markets {g['T'].nunique():3d} ends: middle {w[0]:.2f} (+-{s[0]:.2f}), ours {w[1]:+.2f} (+-{s[1]:.2f})")
    except np.linalg.LinAlgError: pass
