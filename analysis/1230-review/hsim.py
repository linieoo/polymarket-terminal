"""The h rules replayed look by look on our recorded books (hb-1h.pkl): h3b, h9 and the bet that follows the gap.  Depth: the five best offers up to the limit; every offer taken once a window."""
import numpy as np, pandas as pd, time, sys
A = pd.read_pickle(f"/home/user/r30/out/hb-{'1h'}.pkl").dropna(subset=["win"]); RATE = .01
for i in range(1, 6): A[f"d{i}p"], A[f"d{i}s"] = 1 - A[f"b{i}p"], A[f"b{i}s"]  # what the Down share costs
def kelly(win, ask): p = ask + RATE * ask * (1 - ask); return max(0., (win - p) / (1 - p))
def run(m=.02, l0=7, l1=50, stake=lambda win, ask, owns, spent: 250. if spent == 0 else 0., qmin=.5, qmax=.98, both=False, start=1000., since=None, gapmax=1., wait=0, same=False, late=None):
    """stake(win, ask, owns, spent on this side) -> dollars to add now"""
    bal, open_, rows = start, {}, []; H = A.groupby('start').h.last()
    for st, g in A.groupby("start", sort=True):
        if since and st < since: continue
        spent = {1: 0., 0: 0.}; sh = {1: 0., 0: 0.}; hp = {1: 0., 0: 0.}; first = {}; nb = {1: 0, 0: 0}; cheap = {1: None, 0: None}; taken = {}
        for r in g.itertuples():
            if not l0 <= r.left <= l1: continue
            for side in ((1, 0) if both else ((1,) if r.up else (0,))):
                if same and spent[1 - side]: continue
                win = r.fu if side else 1 - r.fu; ask = r.a1p if side else r.d1p
                if not qmin <= ask <= qmax: cheap[side] = None; continue
                fee = RATE * ask * (1 - ask); gap = win - ask - fee
                if gap < m or gap > gapmax or late and not late(r.left, gap): cheap[side] = None; continue
                cheap[side] = cheap[side] or r.left
                if cheap[side] - r.left < wait: continue
                owns = bal + sum(spent.values()); usd = stake(win, ask, owns, spent[side]); usd = min(usd, bal)
                if usd < 5 * ask: continue
                lim = win - m; got = pay = 0.
                for i in range(1, 6):
                    p, s = (getattr(r, f"a{i}p"), getattr(r, f"a{i}s")) if side else (getattr(r, f"d{i}p"), getattr(r, f"d{i}s"))
                    if not p == p or p + RATE * p * (1 - p) > lim: break
                    s = max(0., s - taken.get((side, round(p, 4)), 0.)); x = min(s, (usd - pay) / (p * (1 + RATE * (1 - p))))
                    if x <= 0: continue
                    taken[side, round(p, 4)] = taken.get((side, round(p, 4)), 0.) + x; got += x; pay += x * p * (1 + RATE * (1 - p))
                    if pay >= usd - .01: break
                if got < 1: continue
                bal -= pay; spent[side] += pay; sh[side] += got; nb[side] += 1; hp[side] -= got * (1 if side else -1) * (H[st] - r.h); first.setdefault(side, (r.left, win, ask, gap))
        won = int(g.res.iloc[0])
        for side in (1, 0):
            if sh[side]: rows.append((st, side, *first[side], spent[side], sh[side], sh[side] * (won == side) - spent[side], sh[side] * (won == side) - spent[side] + hp[side], nb[side]))
        bal += sh[won]
    return pd.DataFrame(rows, columns="start side left win ask gap usd sh pnl hpnl n".split()), bal
def kf(part, cap=250.): return lambda win, ask, owns, spent: min(cap, part * kelly(win, ask) * owns) - spent
def kf1(part, cap=250.): return lambda win, ask, owns, spent: min(cap, part * kelly(win, ask) * owns) if spent == 0 else 0.
def line(a, b, cap=250.): return lambda win, ask, owns, spent: cap * min(1, max(0, (win - ask - RATE * ask * (1 - ask) - a) / (b - a))) - spent
def say(n, R, bal):
    d = R.groupby(((R.start - 5 * 3600) // 86400).astype(int)).pnl.sum(); w = R.groupby("start").pnl.sum(); v = R.groupby("start").usd.sum(); eq = np.cumsum(w.values); fall = (np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]).max()
    print(f"{n:44} {len(w):3} windows, ${v.mean():4.0f} each, won {np.average(R.pnl > 0):.0%}, {R.pnl.sum():+7.0f} = {100 * R.pnl.sum() / R.usd.sum():+5.1f}% (t {w.mean() / w.std() * len(w) ** .5:+.1f}), without Bitcoin's move {R.hpnl.sum():+6.0f} = {100 * R.hpnl.sum() / R.usd.sum():+5.1f}% (t {(lambda q: q.mean() / q.std() * len(q) ** .5)(R.groupby('start').hpnl.sum()):+.1f}), worst fall {fall:4.0f}, {R.n.mean():.1f} buys, days {' '.join(f'{x:+.0f}' for x in d)}")
if __name__ == "__main__":
    say("h3b: $250 at once, 2c+", *run(start=1e4)); say("h3b from 40 min on", *run(l1=40, start=1e4)); say("h3b from 35 min on", *run(l1=35, start=1e4))
    say("h9: quarter Kelly at once, 5c+, 4+ min", *run(m=.05, l0=4, stake=kf1(.25)))
    for l1 in (50, 40, 35):
        for part in (.25, .5):
            for m in (.02, .03, .05): say(f"follows the gap, {part:.2f} Kelly, {100 * m:.0f}c+, from {l1} min", *run(m=m, l0=4, l1=l1, stake=kf(part)))
        say(f"line 0 at 1c .. 250 at 8c, from {l1} min", *run(l0=4, l1=l1, stake=line(.01, .08)))
