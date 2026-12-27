"""Lines of the same game the wrong way round before the start: Over 210.5 and Under 215.5 bought for less than $1 together (fees paid) within SEC seconds."""
import re, sys
import numpy as np, pandas as pd
SEC = int(sys.argv[1]) if len(sys.argv) > 1 else 60; T = pd.read_pickle("/home/user/sport/T.pkl"); T = T[T.game == 1]; M = pd.read_pickle("/home/user/sport/M.pkl"); G = pd.read_pickle("/home/user/sport/G.pkl"); print(M[M.kind.isin(["totals", "spreads"])].groupby("kind").head(4)[["name", "a", "b", "kind"]].to_string())
M["x"] = M.name.str.extract(r"([-+]?\d+\.?\d*)\)?\s*$")[0].astype(float); m = M[M.kind.isin(["totals", "spreads", "first_half_totals", "first_half_spreads", "map_handicap", "soccer_team_totals", "tennis_match_totals", "total_corners"]) & M.x.notna()].copy(); m["who"] = np.where(m.kind.str.contains("total|corner"), m.name.str.replace(r"[-+]?\d+\.?\d*\)?\s*$", "", regex=True), m.a); print(m.groupby("kind").size().to_dict())
T = T.merge(m[["ev", "mk", "x", "kind", "who", "a", "b"]], on=["ev", "mk"]); T["cost"] = T.c + T.rate * T.c * (1 - T.c); out = []
for (ev, kind, who), g in T.groupby(["ev", "kind", "who"]):
    if g.x.nunique() < 2: continue
    g = g.sort_values("ts"); first, second = g[g.side == 0], g[g.side == 1]      # totals: Over / Under; spreads: this team -x / the other
    if not len(first) or not len(second): continue
    tb = second.ts.to_numpy(); lo = np.searchsorted(tb, first.ts.to_numpy() - SEC); hi = np.searchsorted(tb, first.ts.to_numpy() + SEC, side="right"); X2, C2, S2 = second.x.to_numpy(), second.cost.to_numpy(), second.sh.to_numpy()
    for i in np.flatnonzero(hi > lo):
        r = first.iloc[i]; s = slice(lo[i], hi[i]); ok = X2[s] > r.x if "total" in kind or "corner" in kind else X2[s] < r.x      # Over the lower line and Under the higher one; a team at +5.5 and the other against its +3.5
        if ok.any():
            j = np.where(ok, C2[s], 9).argmin(); tot = r.cost + C2[s][j]
            if tot < .997: out.append((ev, kind, r.x, X2[s][j], r.ts, tot, min(r.sh, S2[s][j])))
X = pd.DataFrame(out, columns="ev kind x1 x2 ts tot sh".split()); X["usd"] = (1 - X.tot) * X.sh; U = X.assign(slot=X.ts // 600).sort_values("usd", ascending=False).drop_duplicates(["ev", "kind", "x1", "x2", "slot"]); print(len(U), "chances, profit $", round(U.usd.sum()), "on $", round((U.tot * U.sh).sum()), "in 57 days;", U.groupby("kind").usd.agg(["size", "sum"]).round().T.to_dict()); U["slug"] = U.ev.map(G.slug); print(U.head(15)[["slug", "kind", "x1", "x2", "tot", "sh", "usd"]].to_string())
