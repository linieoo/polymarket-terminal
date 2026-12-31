"""harsh.py for the h bots' rule with wide gaps only (h6, h9, h11: 5c and more)."""
import harsh as H, pandas as pd, io, contextlib, sys
from concurrent.futures import ProcessPoolExecutor
with contextlib.redirect_stdout(io.StringIO()): from hgap import A as HA, ok
w = pd.concat([ok(L[1], m=.05).groupby("market").head(1) for L in HA.values()]).sort_values("T"); w = w.assign(ts=w.ts.astype(float)); w["ts"] = w.ts.where(w.ts < 1e11, w.ts / 1000); H.RULES["hourly, gaps of 5c+ (h11, h9, h6)"] = w[H.C]
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex: r = list(ex.map(H.job, [("hourly, gaps of 5c+ (h11, h9, h6)", c, s) for c in H.CASES for s in (20, 50, 100)]))
    print(pd.DataFrame(r, columns="rule case start c_a_share middle low5% ends_lower% under$5% lost_half%".split()).round(1).to_string(index=False)); print(len(w), "buys", round(len(w) / 111, 1), "a day")
