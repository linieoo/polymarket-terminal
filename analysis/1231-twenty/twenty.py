"""From $20 (or more) with the exchange's smallest order of 5 shares: what do h3b's real windows give until 14 January, sized like h3b, like h10 or always 5 shares?
twenty.py WINDOWS.pkl  (columns T, paid, win, gap, cost, fee)"""
import sys, numpy as np, pandas as pd
W = pd.read_pickle(sys.argv[1]).sort_values("T").reset_index(drop=True); N14 = int(sys.argv[2]) if len(sys.argv) > 2 else 281
p, won, gap = W.paid.values, W.win.values.astype(bool), W.gap.fillna(W.gap.median()).clip(.02, .3).values; fee = .01 * p * (1 - p)
def run(ix, start, how, frac=.25, least=5):
    """how: 'h10' quarter Kelly of what it owns, refused under 5 shares; 'h10min' the same but never less than 5 shares; 'part' a fixed part of what it owns (at least 5 shares); 'five' always 5 shares"""
    b, wv, vol, n, low, skip, top, fall = start, 0., 0., 0, start, 0, start, 0.
    for i in ix:
        c = p[i] + fee[i]; f = frac * gap[i] / (1 - p[i]) if how[:3] == "h10" else frac
        sh = 5. if how == "five" else min(f, .25) * b / c
        if sh < least:
            if how == "h10": skip += 1; continue
            sh = least
        if sh * c > b: skip += 1; continue  # cannot pay the smallest order
        b += sh * (won[i] - c); wv += sh * p[i] * (1 - p[i]); vol += sh * p[i]; n += 1; low = min(low, b); top = max(top, b); fall = max(fall, 1 - b / top)
    return b, wv, vol, n, low, skip, fall
if __name__ == "__main__":
    print(len(W), "windows", pd.to_datetime(W["T"].min() - 18000, unit="s"), "-", pd.to_datetime(W["T"].max() - 18000, unit="s"), "won", won.sum(), "paid on average", round(p.mean(), 3), "| real: bought", round(W.cost.sum()), "weighted", round((W.cost * (1 - W.paid)).sum()), "won", round(W.pnl.sum()))
    rng = np.random.default_rng(1); K = len(W); idx = np.arange(K); day = ((W["T"] - 18000) // 86400).values; D = [np.flatnonzero(day == d) for d in np.unique(day)]
    def sample():  # whole days, so that streaks stay together
        o = []
        while len(o) < N14: o += list(D[rng.integers(len(D))])
        return o[:N14]
    S = [sample() for _ in range(2000)]
    for start in (20, 50, 100, 200, 1000):
        for how, fr in (("h10", .25), ("h10min", .25), ("five", 0), ("part", .25)):
            b, wv, vol, n, low, sk, fall = run(idx, start, how, fr); R = np.array([run(s, start, how, fr) for s in S[:400 if how == "five" else 1000]])
            print(f"${start:5} {how:7}: the ten days as they were -> ${b:8.0f}, {n:3} bets, bought ${vol:7.0f}, weighted ${wv:6.0f}, lowest ${low:5.1f}, deepest fall {100 * fall:3.0f}% | until 14 Jan (whole days drawn again): middle ${np.median(R[:, 0]):6.0f}, weighted {np.quantile(R[:, 1], .05):6.0f} / {np.median(R[:, 1]):6.0f} / {np.quantile(R[:, 1], .95):7.0f}, down to under a quarter in {100 * np.mean(R[:, 4] < start / 4):3.0f}%, ends lower in {100 * np.mean(R[:, 0] < start):3.0f}%, 80k in {100 * np.mean(R[:, 1] >= 80000):.1f}%")
