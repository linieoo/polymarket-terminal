"""h9 from a small start with every win going back into the bot: gaps of 5c and more, one buy an hour, a quarter of Kelly of what it owns, never under 5 shares (the exchange's smallest order), at most $250.
Past trades of real takers 1 Sep - 20 Dec (first one of each hour), stretches of 14 and 30 days from every day; the same with dearer shares and missed orders; and h9's own 70 paper hours."""
import sys, io, contextlib, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, "/home/user/ad/analysis/1230-review")
with contextlib.redirect_stdout(io.StringIO()): from hgap import A as HA, ok
X = pd.concat([ok(L[1], l0=4, m=.05).groupby("market").head(1) for L in HA.values()]).sort_values("T"); FEE = lambda p: .01 * p * (1 - p)
CASES = {"as tested": (0, 0), "2c dearer, 1/3 missed": (.02, 1 / 3)}
def path(q, e, won, start, how, frac, least=5.0, top=250.0):
    b = start; low = b; n = 0; hi = b; fall = 0.0
    for p, g, w in zip(q, e, won):
        c = p + FEE(p); sh = least if how == "five" else max(min(frac * b * g / (1 - c), top) / c, least)
        if sh * c > b: sh = b / c  # what is left
        if sh < least - 1e-9: break  # cannot pay the smallest order any more
        b += sh * (w - c); n += 1; low = min(low, b); hi = max(hi, b); fall = max(fall, 1 - b / hi)
    return b, low, n, fall
def job(a):
    case, start, how, frac, days = a; dear, miss = CASES[case]; T = X["T"].values; out = []
    for seed in range(1 if case == "as tested" else 5):
        g = np.random.default_rng(seed); k = g.random(len(X)) >= miss; t, q, e, w = T[k], np.minimum(X.q.values[k] + dear, .995), X.edge.values[k], X.won.values[k].astype(float)
        for s in range(int(T.min()) - 1, int(T.max()) - days * 86400, 43200): i, j = np.searchsorted(t, [s, s + days * 86400]); out.append(path(q[i:j], e[i:j], w[i:j], start, how, frac))
    R = np.array(out); return dict(case=case, start=start, sizing=how if how == "five" else f"{frac:g} Kelly", days=days, bets=np.median(R[:, 2]), broke=100 * np.mean(R[:, 0] < 4.5), ends_lower=100 * np.mean(R[:, 0] < start), low5=np.quantile(R[:, 0], .05), middle=np.median(R[:, 0]), high5=np.quantile(R[:, 0], .95), half=100 * np.mean(R[:, 1] < start / 2), fall=100 * np.median(R[:, 3]))
if __name__ == "__main__":
    f = X.edge / (1 - X.q - FEE(X.q)); print(len(X), "hours,", round(len(X) / 111, 1), "a day; paid", round(X.q.mean(), 3), "won", round(X.won.mean(), 3), "| quarter Kelly is", (25 * f).quantile([.1, .5, .9]).round(1).tolist(), "% of the balance; 5 shares are", (100 * 5 * X.q / 20).quantile([.1, .5, .9]).round(0).tolist(), "% of $20")
    J = [(c, s, h, fr, d) for c in CASES for d in (14, 30) for s in (20, 50, 100) for h, fr in (("kelly", .25), ("kelly", .5), ("five", 0))]
    with ProcessPoolExecutor(4) as ex: d = pd.DataFrame(list(ex.map(job, J)))
    d.to_pickle("h9small.pkl"); print(d.round(0).to_string(index=False))
