"""Lock bots on P1 features: first moment with z >= zmin, ask in range, 20-120 s left; v1 vs v2 z."""
import pandas as pd, numpy as np
H = pd.read_pickle("H1.pkl")
H["z1"] = (H["mean"] - H.k) / H.sd
H["z2"] = (H.mean2 - H.k) / H.sd2
H["d2"] = (H.mean2 - H.k).abs()
def lock(zcol, zmin, lo=.90, hi=.99, smin=20, smax=120, dmin=0, first=True):
    z = H[zcol].values
    up = z > 0
    ask = np.where(up, H.up_ask_px, H.down_ask_px)
    ok = (np.abs(z) >= zmin) & (ask >= lo) & (ask <= hi) & (H.secs_left >= smin) & (H.secs_left <= smax) & (H.d2 >= dmin) & ((H.mean2 - H.k > 0) == up)
    x = H[ok].assign(up=up[ok], ask=ask[ok]).sort_values("ts").drop_duplicates("start")
    if len(x) < 5: return f"n {len(x)}"
    won = (x.winner == "Up") == x.up
    r = won / x.ask - 1 - .05 * (1 - x.ask)
    return f"n {len(x):3d} lost {int((~won).sum()):2d} ask {x.ask.mean():.4f} ret {r.mean():+.4f} t {r.mean() / (max(r.std(), 1e-9) / len(r) ** .5):+.2f} secs {x.secs_left.mean():.0f}"
for zc in ("z1", "z2"):
    for zm in (1.5, 2, 2.5, 3, 3.5, 4, 5):
        print(zc, zm, "| .90-.99", lock(zc, zm), "| .80-.95", lock(zc, zm, .8, .95), "| .95-.99", lock(zc, zm, .95, .99))
print("smax 200")
for zc in ("z1", "z2"):
    for zm in (1.5, 2, 2.5, 3):
        print(zc, zm, "| .90-.99", lock(zc, zm, smax=240), "| .80-.95", lock(zc, zm, .8, .95, smax=240), "| .7-.9", lock(zc, zm, .7, .9, smax=240))
