"""The bots on slow questions (tweets, Kalshi, temperatures, small questions, experts): result by event, what is still open.  python tcut.py SVC [first ts]"""
import sys, numpy as np, pandas as pd
N = pd.read_pickle("/home/user/r30/out/pos.pkl"); svc = sys.argv[1]; since = float(sys.argv[2]) if len(sys.argv) > 2 else 0; X = N[(N.svc == svc) & (N.t0 / 1000 >= since)].copy(); print(X.shape, X.kind.value_counts().to_dict() if "kind" in X else "")
X["ev"] = X.event.fillna(X.slug); 
def st(g): s = g.cost.sum(); return pd.Series(dict(n=len(g), ends=g.ev.nunique(), stake=round(s), pnl=round(g.pnl.sum()), pct=round(100 * g.pnl.sum() / s, 1) if s else 0, won=f"{(g.pnl > 0).mean():.0%}"))
c = X[~X.open]; o = X[X.open]
T = c.groupby("bot").apply(st, include_groups=False).join(o.groupby("bot").agg(open=("cost", "size"), open_cost=("cost", "sum")).round(0)); ev = c.groupby(["bot", "ev"]).pnl.sum(); T["t"] = (ev.groupby("bot").sum() / np.sqrt((ev ** 2).groupby("bot").sum())).round(1); print(T.sort_values("pnl", ascending=False).to_string())
e = c.pivot_table(index="ev", columns="bot", values="pnl", aggfunc="sum").round(0); e["all"] = e.sum(axis=1); e["end"] = c.groupby("ev").tend.max(); e = e.sort_values("end"); e["end"] = pd.to_datetime(e.end - 5 * 3600e3, unit="ms").dt.strftime("%d %H:%M"); pd.set_option("display.width", 260); pd.set_option("display.max_colwidth", 55); print((e if len(e) < 45 else pd.concat([e.sort_values("all").head(12), e.sort_values("all").tail(12)])).fillna("").to_string()[:9000])
