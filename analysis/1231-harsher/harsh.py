"""The 13-day stretches of pastrisk.py again, but harsher than paper: every share dearer, orders that miss, and winners that are missed more often than losers."""
import sys, numpy as np, pandas as pd, io, contextlib
sys.path.insert(0, "/home/user/r32"); sys.argv = ["x"]
with contextlib.redirect_stdout(io.StringIO()): import pastrisk as pr
from concurrent.futures import ProcessPoolExecutor
C = ["market", "ts", "q", "T", "won", "edge"]; RULES = {"noon rule (v4b)": pr.n[C], "hourly rule (h bots)": pr.h[C]}
CASES = {"as tested": (0, 0, 0), "1c dearer, 20% missed": (.01, .2, .2), "2c dearer, 1/3 missed": (.02, 1/3, 1/3), "2c dearer, 40% of winners, 20% of losers missed": (.02, .4, .2), "3c dearer, 1/3 missed": (.03, 1/3, 1/3)}
def job(a):
    name, case, start = a; x, (dear, mw, ml) = RULES[name], CASES[case]; out, res = [], []
    for seed in range(1 if case == "as tested" else 6):
        g = np.random.default_rng(seed); y = x[g.random(len(x)) >= np.where(x.won > 0, mw, ml)].copy(); y["q"] = (y.q + dear).clip(upper=.999); res.append((y.won - y.q - .01 * y.q * (1 - y.q)).mean() * 100)
        lo, hi = int(x["T"].min()) - 1, int(x["T"].max()); out += [pr.walk(y, start, t, t + 13 * 86400) for t in range(lo, hi - 13 * 86400, 86400)]
    R = np.array(out); return name, case, start, np.mean(res), np.median(R[:, 0]), np.quantile(R[:, 0], .05), 100 * np.mean(R[:, 0] < start), 100 * np.mean(R[:, 3] < 5), 100 * np.mean(R[:, 3] < start / 2)
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex: r = list(ex.map(job, [(n, c, s) for n in RULES for c in CASES for s in (20, 50, 100)]))
    d = pd.DataFrame(r, columns="rule case start c_a_share middle low5% ends_lower% under$5% lost_half%".split()); d.to_pickle("harsh.pkl"); print(d.round(1).to_string(index=False))
