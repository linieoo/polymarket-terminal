"""Every single buy (top-ups too) of the h bots, without Bitcoin's move from the look before / after that buy."""
import pandas as pd, numpy as np
A = pd.read_pickle("/home/user/r31/out/hb-1h.pkl").dropna(subset=["win"]).sort_values(["start", "ts"]); G = {s: g for s, g in A.groupby("start")}
P = pd.read_pickle("/home/user/r31/out/all.pkl"); P = P[P.bot.str.match(r"^h(3b|6|9|10|11)$")][["bot", "asset", "T", "yes", "win", "open"]]
B = pd.concat([pd.read_pickle(f"{d}/buys.pkl") for d in ("/home/user/et/newout", "/home/user/r30/out", "/home/user/r31/out")]); B = B[B.bot.str.match(r"^h(3b|6|9|10|11)$")].drop_duplicates(["bot", "tid", "ts", "px", "sh"]).merge(P, on=["bot", "asset"]); out = []
for r in B.itertuples():
    g = G.get(int(r.T))
    if g is None: continue
    t = g.ts.values; i = np.searchsorted(t, r.ts)
    if i == 0 or i >= len(g) or t[i] - r.ts > 15000 or r.ts - t[i - 1] > 15000: continue
    a, b = g.iloc[i - 1], g.iloc[i]; sg = 1 if r.yes else -1; e = g.iloc[-1].h; raw = r.sh * (bool(r.win) - r.px) - r.fee; f = lambda q: q.fu if r.yes else 1 - q.fu
    out.append((r.bot, int(r.T), r.ts, r.px * r.sh, r.sh, raw, raw - r.sh * sg * (e - a.h), raw - r.sh * sg * (e - b.h), f(a) - r.px, (r.T + 3600 - r.ts / 1000) / 60))
D = pd.DataFrame(out, columns="bot T ts cost sh raw hb ha gap left".split()); D.to_pickle("/home/user/r31/out/perfill.pkl"); S = 1798628400
for n, a, b in (("since the new bots (30 Dec 7 AM NY)", S + 3600, 9e9), ("since h3b's peak (28 Dec 11 PM NY)", 1798520400, 9e9), ("before the peak", 0, 1798520400), ("all", 0, 9e9)):
    print("--", n)
    for bot in ("h3b", "h10", "h11", "h9", "h6"):
        x = D[(D.bot == bot) & (D["T"] >= a) & (D["T"] < b)]; w = x.groupby("T")[["cost", "raw", "hb", "ha"]].sum()
        if len(w) > 2: tt = lambda c: w[c].sum() / np.sqrt((w[c] ** 2).sum()); print(f"  {bot:4} {len(w):3} windows ${w.cost.sum():6.0f}: result {w.raw.sum():+6.0f} ({100 * w.raw.sum() / w.cost.sum():+.1f}%) | without Bitcoin's move {w.hb.sum():+6.0f} ({100 * w.hb.sum() / w.cost.sum():+.1f}%, t {tt('hb'):+.1f}), strict {w.ha.sum():+6.0f} ({100 * w.ha.sum() / w.cost.sum():+.1f}%, t {tt('ha'):+.1f}) | money-weighted gap {100 * (x.gap * x.cost).sum() / x.cost.sum():.1f}c")
