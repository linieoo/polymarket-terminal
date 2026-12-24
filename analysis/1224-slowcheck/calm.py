"""How lively the coins were hour by hour against what our price expected (sum of squared minute moves), from the tape of 22-24 December."""
import sys, glob, gzip, json, collections, numpy as np, pandas as pd
from scipy.stats import norm
sys.path.insert(0, "/home/user/ad/analysis/1221-night/slow")
from tape import kind, end_of
I = json.load(open("/home/user/slowcheck/info.json")); P = collections.defaultdict(dict); E = collections.defaultdict(list)
for f in sorted(glob.glob("/home/user/audit/d/slow1224/slow-books-2026*.jsonl.gz")):
    for l in gzip.open(f, "rt"):
        try: r = json.loads(l)
        except ValueError: continue
        t, sp, mk = r[:3]; m = int(t // 60) * 60
        for c, p in sp.items():
            if p: P[c][m] = p
        if t % 60 > 6: continue
        for k, (fv, *_ ) in mk.items():
            i = I.get(k)
            if not i or not i[0] or i[1] or not .02 < fv < .98: continue
            c, kd = kind(k); x = np.log(sp[c] / i[0]) if sp.get(c) else 0; d = norm.ppf(fv); left = end_of(k) - t
            if abs(d) > .3 and np.sign(d) == np.sign(x) and 600 < left < 4000: E[c].append((m, left / 60, (x / d) ** 2))
json.dump({c: sorted(v.items()) for c, v in P.items()}, open("/home/user/slowcheck/spot1m.json", "w"))
rows = []
for c in P:
    s = pd.Series(P[c]).sort_index(); g = np.arange(s.index[0], s.index[-1] + 60, 60); s = s.reindex(g).ffill(limit=5); r2 = np.log(s).diff().values ** 2; cum = np.r_[0, np.nancumsum(r2)]; t0 = g[0]
    for m, left, v in E[c]:
        a = (m - t0) // 60 + 1; b = a + int(round(left)) - 1
        if b < len(cum) - 1: rows.append((c, m, left, v, cum[b] - cum[a]))
D = pd.DataFrame(rows, columns="c m left fc rv".split()); D["h"] = pd.to_datetime(D.m, unit="s", utc=True).dt.tz_convert("America/New_York").dt.strftime("%d %H"); D["q"] = np.log(D.rv / D.fc)
G = D.groupby(["h", "c"]).q.median().unstack(); base = {"btc": np.log(.8), "eth": np.log(.75), "sol": np.log(.75), "xrp": np.log(.75)}  # usual median of realized/forecast over an hour
Z = 100 * (np.exp((G - pd.Series(base)) / 2) - 1)
print("moves against our forecast, % in size (0 = as expected), New York time")
print(Z.round(0).fillna(0).astype(int).T.to_string())
Z["part"] = np.where(Z.index < "23 05", "until 23 Dec 5 AM", "since"); print(Z.groupby("part").mean().round(0))
