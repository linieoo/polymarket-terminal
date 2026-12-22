import numpy as np, pandas as pd, pickle, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import ms100, f4e, f4e3
from f4e import stats, rule, F
G = pd.read_pickle("/home/user/audit/judge/G3.pkl"); G = G[G.start >= 1795219200]
res = pd.concat([pd.read_csv(f) for f in sorted(ms100.glob.glob(ms100.D + "*results*"))]).set_index("start"); W2 = {}
for s, (t, L, age, A, up) in ms100.W.items():  # official strike where the tape reaches, Binance's own else
    if s + 300 <= f4e3.S0 + len(f4e3.cl): i = s + t // 1000 - 1 - f4e3.S0; L = np.where(np.isnan(f4e3.now[i]), L, 1e4 * np.log(f4e3.now[i] / res.price_to_beat[s]))
    W2[s] = (t, L, age, A, up)
ms100.W = W2; both = set(F.start.unique())
V = {"f4e  240-280 >=5 60-90": (5, 240, 280, .6, .9), "240-285 >=3 60-90": (3, 240, 285, .6, .9), "240-285 >=4 60-90": (4, 240, 285, .6, .9), "180-280 >=5 60-97": (5, 180, 280, .6, .97), "180-280 >=7 60-97": (7, 180, 280, .6, .97), "180-280 >=5 60-90": (5, 180, 280, .6, .9), "180-280 >=7 60-90": (7, 180, 280, .6, .9),
     "210-280 >=5 60-90": (5, 210, 280, .6, .9), "210-280 >=5 60-97": (5, 210, 280, .6, .97), "240-280 >=5 40-90 (any leader)": (5, 240, 280, .4, .9)}
for n, (lead, lo, hi, a, b) in V.items():
    x = rule(G, lead, lo, hi, a, b); y = rule(F, lead, lo, hi, a, b); z = ms100.run(lead, lo, hi, 100 * a, 100 * b); q = z[~z.start.isin(both)]
    print(f"{n}\n   21 Nov-12 Dec, same second {stats(x,'ask',None)} | next {stats(x[x.nask<=b+.02],'nask',None)}\n   17-21 Dec ours, same {stats(y,'ask')} | next {stats(y[y.nask<=b+.02],'nask')}\n   15-21 Dec his 100 ms books at 200 ms: {ms100.line(z)}\n      of these not in ours: {ms100.line(q)}")
